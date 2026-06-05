"""Streamlit 主界面 — 医美行业管理会计分析 Agent。"""
import streamlit as st
import pandas as pd
from pathlib import Path
import tempfile
import json

from config import settings
from models import (
    RawAccountRow, ColumnMapping, MappedAccount, AccountMapping,
    MappingResult, CalculatedMetrics, AnalysisReport, ReportModule,
    ChatMessage, AppStep, MatchMethod, MetricStatus, AccountType,
    ControllabilityTier,
)
from parser import parse_file, get_preview, get_summary
from mapping import map_accounts, map_single_account, get_unrecognized_suggestions, STANDARD_TO_MANAGEMENT_MAP
from calculator import calculate
from llm_client import get_llm_client

# ═══════════════════════════════════════════
# 页面配置
# ═══════════════════════════════════════════

st.set_page_config(
    page_title="医美经营分析 Agent",
    page_icon="💉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ═══════════════════════════════════════════
# Session State 初始化
# ═══════════════════════════════════════════

DEFAULTS = {
    "step": AppStep.UPLOAD,
    "raw_df": None,
    "parsed_rows": [],
    "col_map": None,
    "mapping_result": None,
    "confirmed_mappings": [],
    "metrics": None,
    "report": None,
    "chat_history": [],
    "uploaded_filename": "",
}

for key, val in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = val


# ═══════════════════════════════════════════
# 工具函数
# ═══════════════════════════════════════════

def reset_state():
    """重置所有状态回到上传步骤。"""
    for key, val in DEFAULTS.items():
        st.session_state[key] = val


def status_emoji(status: MetricStatus) -> str:
    """状态 → emoji。"""
    return {
        MetricStatus.NORMAL: "🟢",
        MetricStatus.WARNING: "🟡",
        MetricStatus.CRITICAL: "🔴",
        MetricStatus.INFO: "ℹ️",
    }.get(status, "")


# ═══════════════════════════════════════════
# 侧边栏
# ═══════════════════════════════════════════

with st.sidebar:
    st.title("💉 医美经营分析")
    st.caption("上传标准财务报表，自动生成财务 BP 分析报告")

    # 步骤指示器
    step_labels = {
        AppStep.UPLOAD: "① 上传报表",
        AppStep.PREVIEW: "② 数据预览",
        AppStep.MAPPING: "③ 科目映射",
        AppStep.MAPPING_CONFIRM: "④ 确认映射",
        AppStep.CALCULATING: "⑤ 指标计算",
        AppStep.REPORT: "⑥ 分析报告",
        AppStep.CHAT: "💬 对话追问",
    }
    current = st.session_state.step
    for step, label in step_labels.items():
        if step == current:
            st.markdown(f"**{label}** ←")
        elif step in (AppStep.CHAT,):
            pass  # chat is always available after report
        else:
            st.caption(label)

    st.divider()
    st.caption(f"模型: {settings.OPENAI_MODEL}")
    if st.session_state.uploaded_filename:
        st.caption(f"文件: {st.session_state.uploaded_filename}")

    if st.button("🔄 重新开始"):
        reset_state()
        st.rerun()


# ═══════════════════════════════════════════
# Step 1: 上传
# ═══════════════════════════════════════════

st.header("📤 上传财务报表")

st.markdown("""
支持 **标准财务报表** Excel/CSV 格式。包含以下列即可：
- **科目名称**列（如"营业收入"、"广告费"、"人员工资"…）
- **本期实际数**列
- 可选：预算数、同期数、累计数、上月数
""")

uploaded = st.file_uploader(
    "选择文件",
    type=["xlsx", "xls", "csv"],
    help=f"支持 {', '.join(settings.ALLOWED_EXTENSIONS)}，最大 {settings.MAX_UPLOAD_SIZE_MB}MB",
)

if uploaded is not None:
    # 检查大小
    if uploaded.size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        st.error(f"文件大小超过 {settings.MAX_UPLOAD_SIZE_MB}MB 限制")
    else:
        # 保存到临时文件
        suffix = Path(uploaded.name).suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(uploaded.read())
            tmp_path = tmp.name

        try:
            with st.spinner("解析中…"):
                rows, col_map, raw_df = parse_file(tmp_path)
                st.session_state.parsed_rows = rows
                st.session_state.col_map = col_map
                st.session_state.raw_df = raw_df
                st.session_state.uploaded_filename = uploaded.name
                st.session_state.step = AppStep.PREVIEW
            st.rerun()
        except Exception as e:
            st.error(f"解析失败: {e}")
        finally:
            Path(tmp_path).unlink(missing_ok=True)


# ═══════════════════════════════════════════
# Step 2: 数据预览
# ═══════════════════════════════════════════

if st.session_state.step in (AppStep.PREVIEW, AppStep.MAPPING,
                               AppStep.MAPPING_CONFIRM, AppStep.CALCULATING,
                               AppStep.REPORT, AppStep.CHAT):

    st.header("📊 数据预览")

    rows = st.session_state.parsed_rows
    col_map = st.session_state.col_map
    if col_map is None:
        st.error("列映射为空，请重新上传")
        st.stop()

    # 列映射信息
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("科目行数", len(rows))
    c2.metric("期间", col_map.detected_period or "未识别")
    c3.metric("含预算列", "✅" if col_map.budget_col else "❌")
    c4.metric("含同期列", "✅" if col_map.prior_year_col else "❌")

    with st.expander("列识别详情"):
        d = {
            "实际数列": col_map.actual_col or "未识别",
            "预算列": col_map.budget_col or "无",
            "同期列": col_map.prior_year_col or "无",
            "上月列": col_map.prior_month_col or "无",
            "累计列": col_map.ytd_col or "无",
            "未识别列": col_map.unrecognized_cols or "无",
        }
        st.json(d)

    # 原始数据预览
    if st.session_state.raw_df is not None:
        with st.expander("原始数据前 20 行"):
            preview = get_preview(st.session_state.raw_df, n=20)
            st.dataframe(preview, use_container_width=True)

    # 操作按钮
    c1, c2 = st.columns(2)
    with c1:
        if st.button("← 重新上传", use_container_width=True):
            st.session_state.step = AppStep.UPLOAD
            st.rerun()
    with c2:
        if st.button("执行科目映射 →", type="primary", use_container_width=True):
            with st.spinner("映射中…"):
                result = map_accounts(rows)
                st.session_state.mapping_result = result
                st.session_state.confirmed_mappings = list(result.mapped)
                st.session_state.step = AppStep.MAPPING
            st.rerun()


# ═══════════════════════════════════════════
# Step 3 & 4: 科目映射 + 人工确认
# ═══════════════════════════════════════════

if st.session_state.step in (AppStep.MAPPING, AppStep.MAPPING_CONFIRM,
                               AppStep.CALCULATING, AppStep.REPORT, AppStep.CHAT):

    st.header("🔗 科目映射")

    result = st.session_state.mapping_result
    if result is None:
        st.error("映射结果为空")
        st.stop()

    # 统计
    c1, c2, c3 = st.columns(3)
    c1.metric("总科目", result.total_accounts)
    c2.metric("已识别", result.recognized_count)
    c3.metric("待处理", len(result.unrecognized))

    # 已识别列表
    with st.expander(f"已识别科目 ({result.recognized_count})", expanded=result.recognized_count < 20):
        mapped_data = []
        for ma in result.mapped:
            m = ma.mapping
            mapped_data.append({
                "原始科目": ma.raw.sub_name,
                "大类": ma.raw.category,
                "管理编码": m.management_code if m else "—",
                "管理名称": m.management_name if m else "—",
                "匹配方式": ma.match_method.value,
                "可控性": m.controllability_tier.name if m else "—",
            })
        st.dataframe(mapped_data, use_container_width=True, height=min(400, 35 * len(mapped_data) + 38))

    # 未识别科目 — 人工处理
    if result.unrecognized:
        st.subheader("⚠️ 未识别科目 — 请手动指定")

        suggestions = get_unrecognized_suggestions(result.unrecognized)

        # zip 并行迭代 + 稳定唯一 key（科目名），避免索引错位
        for sug, raw_info in zip(suggestions, list(result.unrecognized)):
            uid = sug["raw_name"]
            with st.expander(f"❓ {sug['raw_name']}（大类: {sug['category']}）"):
                c1, c2 = st.columns([2, 1])
                with c1:
                    st.caption("数值:")
                    st.json({k: v for k, v in sug.get("values", {}).items() if v is not None})
                with c2:
                    st.caption("LLM 建议（点击后可用）:")
                    if st.button(f"🤖 获取 AI 建议", key=f"suggest_{uid}"):
                        with st.spinner("LLM 分析中…"):
                            llm = get_llm_client()
                            llm_result = llm.suggest_mapping([sug])
                            if llm_result:
                                st.session_state[f"llm_suggest_{uid}"] = llm_result[0]
                            else:
                                st.warning("LLM 未能给出建议")

                # 已有 LLM 建议时显示
                llm_sug = st.session_state.get(f"llm_suggest_{uid}")
                if llm_sug:
                    st.info(
                        f"LLM 建议: **{llm_sug.get('suggested_name', '')}** "
                        f"({llm_sug.get('suggested_code', '')}) "
                        f"[置信度: {llm_sug.get('confidence', '?')}] "
                        f"理由: {llm_sug.get('reason', '')}"
                    )
                    if st.button("✅ 采纳", key=f"accept_{uid}"):
                        # 创建采纳的映射
                        am = AccountMapping(
                            standard_category=sug["category"],
                            standard_sub_name=sug["raw_name"],
                            management_code=llm_sug.get("suggested_code", ""),
                            management_name=llm_sug.get("suggested_name", ""),
                            account_type=AccountType(llm_sug.get("account_type", "selling_expense")),
                            controllability_tier=ControllabilityTier(llm_sug.get("controllability_tier", 2)),
                        )
                        ma = MappedAccount(
                            raw=raw_info.raw,
                            mapping=am,
                            match_method=MatchMethod.LLM,
                            user_override=True,
                        )
                        st.session_state.confirmed_mappings.append(ma)
                        # 从未识别中移除
                        result.unrecognized.remove(raw_info)
                        result.recognized_count += 1
                        st.rerun()

                # 手动选择
                st.caption("手动选择管理科目:")
                codes = sorted(set(m.management_code for m in STANDARD_TO_MANAGEMENT_MAP))
                selected = st.selectbox(
                    "选择管理编码",
                    ["跳过"] + codes,
                    key=f"manual_select_{uid}",
                )
                if selected != "跳过" and st.button("✅ 手动确认", key=f"manual_confirm_{uid}"):
                    ref = next(
                        (m for m in STANDARD_TO_MANAGEMENT_MAP
                         if m.management_code == selected),
                        None,
                    )
                    if ref:
                        am = AccountMapping(
                            standard_category=sug["category"],
                            standard_sub_name=sug["raw_name"],
                            management_code=ref.management_code,
                            management_name=ref.management_name,
                            account_type=ref.account_type,
                            controllability_tier=ref.controllability_tier,
                        )
                        ma = MappedAccount(
                            raw=raw_info.raw,
                            mapping=am,
                            match_method=MatchMethod.MANUAL,
                            user_override=True,
                        )
                        st.session_state.confirmed_mappings.append(ma)
                        result.unrecognized.remove(raw_info)
                        result.recognized_count += 1
                        st.rerun()

    # 操作按钮
    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("← 返回预览", use_container_width=True):
            st.session_state.step = AppStep.PREVIEW
            st.rerun()
    with c2:
        remaining = len(result.unrecognized)
        label = f"确认并计算指标 →（{remaining} 项未处理）" if remaining else "确认并计算指标 →"
        if st.button(label, type="primary", use_container_width=True):
            # 重构 MappingResult，包含用户确认的映射
            final_result = MappingResult(
                mapped=st.session_state.confirmed_mappings,
                unrecognized=result.unrecognized,
                total_accounts=result.total_accounts,
                recognized_count=len(st.session_state.confirmed_mappings),
            )
            st.session_state.mapping_result = final_result
            st.session_state.step = AppStep.MAPPING_CONFIRM

            # 计算指标
            with st.spinner("计算指标中…"):
                metrics = calculate(final_result, col_map)
                st.session_state.metrics = metrics
                st.session_state.step = AppStep.CALCULATING
            st.rerun()


# ═══════════════════════════════════════════
# Step 5: 指标计算预览 + LLM 报告生成
# ═══════════════════════════════════════════

if st.session_state.step in (AppStep.CALCULATING, AppStep.REPORT, AppStep.CHAT) and st.session_state.metrics:

    st.header("📐 指标计算结果")

    metrics: CalculatedMetrics = st.session_state.metrics

    # 核心指标卡片
    st.subheader("核心指标")
    cols = st.columns(4)
    with cols[0]:
        st.metric(
            "营业收入",
            f"{metrics.revenue.value:,.0f} 万" if metrics.revenue.value else "—",
            f"{metrics.revenue_yoy.value:+.1f}%" if metrics.revenue_yoy.value is not None else None,
        )
    with cols[1]:
        st.metric(
            "毛利率",
            f"{metrics.gross_margin.value:.1f}%" if metrics.gross_margin.value is not None else "—",
            f"{metrics.gross_margin_change.value:+.0f}pp" if metrics.gross_margin_change.value is not None else None,
        )
    with cols[2]:
        st.metric(
            "净利率",
            f"{metrics.net_margin.value:.1f}%" if metrics.net_margin.value is not None else "—",
        )
    with cols[3]:
        st.metric(
            "预收款",
            f"{metrics.prepaid_balance.value:,.0f} 万" if metrics.prepaid_balance.value else "—",
        )

    cols = st.columns(4)
    with cols[0]:
        emoji = status_emoji(metrics.advertising_ratio.status)
        st.metric(
            f"{emoji} 广告费占比",
            f"{metrics.advertising_ratio.value:.1f}%" if metrics.advertising_ratio.value is not None else "—",
        )
    with cols[1]:
        emoji = status_emoji(metrics.salary_ratio.status)
        st.metric(
            f"{emoji} 薪酬占比",
            f"{metrics.salary_ratio.value:.1f}%" if metrics.salary_ratio.value is not None else "—",
        )
    with cols[2]:
        emoji = status_emoji(metrics.safety_margin.status)
        st.metric(
            f"{emoji} 安全边际",
            f"{metrics.safety_margin.value:.1f}%" if metrics.safety_margin.value is not None else "—",
        )
    with cols[3]:
        st.metric(
            "广告边际产出",
            f"{metrics.ad_marginal_output.value:.1f}倍" if metrics.ad_marginal_output.value is not None else "—",
        )

    # 全部指标展平
    with st.expander("📋 全部指标明细"):
        flat = metrics.to_flat_dict()
        flat_data = []
        for key, item in flat.items():
            flat_data.append({
                "指标编码": key,
                "指标名": item.get("label", ""),
                "值": item.get("value"),
                "单位": item.get("unit", ""),
                "状态": item.get("status", ""),
                "参考区间": item.get("reference_range", ""),
            })
        st.dataframe(flat_data, use_container_width=True)

    # 生成报告按钮
    if st.session_state.step == AppStep.CALCULATING:
        if st.button("🤖 生成 LLM 分析报告", type="primary", use_container_width=True):
            if not settings.OPENAI_API_KEY:
                st.error("请设置 OPENAI_API_KEY 环境变量或 .env 文件")
            else:
                with st.spinner("LLM 生成报告中，预计 20~60 秒…"):
                    try:
                        llm = get_llm_client()
                        report = llm.generate_report(metrics)
                        st.session_state.report = report
                        st.session_state.step = AppStep.REPORT
                        st.rerun()
                    except Exception as e:
                        st.error(f"报告生成失败: {e}")


# ═══════════════════════════════════════════
# Step 6: 报告展示
# ═══════════════════════════════════════════

if st.session_state.step in (AppStep.REPORT, AppStep.CHAT) and st.session_state.report:

    report: AnalysisReport = st.session_state.report

    st.header("📑 财务 BP 分析报告")

    st.caption(f"生成时间: {report.generated_at[:19]}")

    # 逐模块渲染
    for mod in report.modules:
        with st.expander(
            f"模块{mod.module_number}: {mod.title}",
            expanded=(mod.module_number == 1),
        ):
            # 摘要
            if mod.summary:
                st.markdown(f"> {mod.summary}")

            # 正文
            if mod.narrative_markdown:
                st.markdown(mod.narrative_markdown)

            # 表格
            if mod.tables:
                for table_name, table_data in mod.tables.items():
                    st.subheader(table_name)
                    if isinstance(table_data, list) and table_data:
                        st.dataframe(table_data, use_container_width=True)

    # 免责声明
    if report.disclaimers:
        with st.expander("📌 免责声明"):
            for d in report.disclaimers:
                st.caption(f"- {d}")

    # 进入对话
    if st.button("💬 追问分析 →", type="primary", use_container_width=True):
        st.session_state.step = AppStep.CHAT
        st.rerun()


# ═══════════════════════════════════════════
# Step 7: 对话追问
# ═══════════════════════════════════════════

if st.session_state.step == AppStep.CHAT:
    st.header("💬 对话追问")

    st.info("可以追问：深度归因、what-if 推演、阈值调整、科室分析、同行对比…")

    # 历史消息
    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg.role):
                st.markdown(msg.content)

    # 输入框
    user_input = st.chat_input("输入你的问题…")

    if user_input:
        # 添加用户消息
        st.session_state.chat_history.append(
            ChatMessage(role="user", content=user_input)
        )

        if not settings.OPENAI_API_KEY:
            st.error("请设置 OPENAI_API_KEY")
        else:
            with st.spinner("思考中…"):
                try:
                    llm = get_llm_client()
                    reply = llm.chat(
                        st.session_state.chat_history,
                        report=st.session_state.report,
                    )
                    st.session_state.chat_history.append(
                        ChatMessage(role="assistant", content=reply)
                    )
                except Exception as e:
                    st.session_state.chat_history.append(
                        ChatMessage(role="assistant", content=f"**错误**: {e}")
                    )

        st.rerun()

    # 快捷提问
    st.divider()
    st.caption("快捷提问:")
    quick_questions = [
        "广告费为什么超预算？",
        "毛利率下降的主要驱动因素是什么？",
        "如果广告费削减 20%，利润会如何变化？",
        "预收款消耗速度是否健康？",
        "哪个科室的毛利率最高？",
        "薪酬增速和收入增速同步吗？",
    ]
    c = st.container()
    cols = c.columns(3)
    for i, q in enumerate(quick_questions):
        if cols[i % 3].button(q, key=f"quick_{i}", use_container_width=True):
            st.session_state.chat_history.append(
                ChatMessage(role="user", content=q)
            )
            if settings.OPENAI_API_KEY:
                with st.spinner("思考中…"):
                    try:
                        llm = get_llm_client()
                        reply = llm.chat(
                            st.session_state.chat_history,
                            report=st.session_state.report,
                        )
                        st.session_state.chat_history.append(
                            ChatMessage(role="assistant", content=reply)
                        )
                    except Exception as e:
                        st.session_state.chat_history.append(
                            ChatMessage(role="assistant", content=f"**错误**: {e}")
                        )
            st.rerun()


# ═══════════════════════════════════════════
# 页脚
# ═══════════════════════════════════════════

st.divider()
st.caption("💉 医美经营分析 Agent | Demo v0.1 | 数据仅供演示，不构成财务建议")
