"""LLM 客户端 — OpenAI SDK 封装，负责报告生成、对话追问、科目映射建议。"""
import json
import logging
from pathlib import Path
from openai import OpenAI

logger = logging.getLogger(__name__)
from config import settings
from models import CalculatedMetrics, AnalysisReport, ReportModule, ChatMessage


class LLMClient:
    """封装 OpenAI SDK 调用，管理 prompt 加载和响应解析。"""

    def __init__(self):
        self.client = OpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL or None,
        )
        self.model = settings.OPENAI_MODEL
        self.temperature = settings.LLM_TEMPERATURE
        self.max_tokens = settings.LLM_MAX_TOKENS
        self._prompts_dir = Path(settings.PROMPTS_DIR)

    # ═══════════════════════════════════════
    # 报告生成
    # ═══════════════════════════════════════

    def generate_report(self, metrics: CalculatedMetrics) -> AnalysisReport:
        """生成 6 模块分析报告。LLM 返回 JSON，解析为 AnalysisReport。"""
        system_prompt = self._load_prompt("report_generation.md")
        user_prompt = self._build_report_user_prompt(metrics)

        response = self._call(system_prompt, user_prompt)
        parsed = self._parse_json_response(response)

        modules = []
        if isinstance(parsed, dict) and "modules" in parsed:
            for m in parsed["modules"]:
                modules.append(ReportModule(
                    module_number=m.get("module_number", 0),
                    title=m.get("title", ""),
                    summary=m.get("summary", ""),
                    narrative_markdown=m.get("narrative_markdown", ""),
                    tables=m.get("tables", {}),
                ))
        elif isinstance(parsed, list):
            for m in parsed:
                modules.append(ReportModule(
                    module_number=m.get("module_number", 0),
                    title=m.get("title", ""),
                    summary=m.get("summary", ""),
                    narrative_markdown=m.get("narrative_markdown", ""),
                    tables=m.get("tables", {}),
                ))

        return AnalysisReport(
            metrics=metrics,
            modules=modules,
            disclaimers=[
                "本报告由 AI 生成，仅供经营参考，不构成财务或投资建议。",
                "行业基准基于三家医美上市公司（华韩、朗姿、瑞丽）2022-2024 年报数据。",
            ],
        )

    # ═══════════════════════════════════════
    # 对话追问
    # ═══════════════════════════════════════

    def chat(self, messages: list[ChatMessage], report: AnalysisReport | None = None
             ) -> str:
        """多轮对话，带报告上下文。"""
        system_prompt = self._load_prompt("chat.md")
        api_messages = [{"role": "system", "content": system_prompt}]

        # 注入报告上下文
        if report:
            ctx = self._build_report_context(report)
            api_messages.append({"role": "system", "content": ctx})

        for msg in messages:
            api_messages.append({"role": msg.role, "content": msg.content})

        return self._call_raw(api_messages)

    # ═══════════════════════════════════════
    # 科目映射建议（LLM 兜底）
    # ═══════════════════════════════════════

    def suggest_mapping(self, unrecognized: list[dict]) -> list[dict]:
        """为未识别科目建议管理科目映射。"""
        if not unrecognized:
            return []

        system_prompt = self._load_prompt("mapping_suggest.md")
        items_text = "\n".join(
            f"- 大类: {u['raw_name']} / 科目: {u.get('category', '')} / 金额: {u.get('values', {})}"
            for u in unrecognized
        )
        user_prompt = (
            f"以下科目未被代码识别，请为每个科目建议管理科目映射。\n\n{items_text}"
        )

        response = self._call(system_prompt, user_prompt)
        parsed = self._parse_json_response(response)
        if isinstance(parsed, list):
            return parsed
        return []

    # ═══════════════════════════════════════
    # 内部工具
    # ═══════════════════════════════════════

    def _load_prompt(self, filename: str) -> str:
        """加载 prompt 模板文件。"""
        path = self._prompts_dir / filename
        if path.exists():
            return path.read_text(encoding="utf-8")
        # 兜底：返回基础指令
        return self._fallback_prompt(filename)

    def _call(self, system_prompt: str, user_prompt: str) -> str:
        """单次 LLM 调用，返回文本。"""
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )
        return response.choices[0].message.content or ""

    def _call_raw(self, messages: list[dict]) -> str:
        """直接传 messages 数组调用 LLM。"""
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            messages=messages,
        )
        return response.choices[0].message.content or ""

    @staticmethod
    def _parse_json_response(text: str) -> dict | list:
        """从 LLM 返回的文本中提取 JSON。"""
        text = text.strip()
        # 移除 markdown code fence
        if text.startswith("```"):
            lines = text.split("\n")
            text = "\n".join(lines[1:]) if len(lines) > 1 else text
            if text.endswith("```"):
                text = text[:-3].strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # 尝试提取 {...} 或 [...]
            for brace in ["{", "["]:
                start = text.find(brace)
                if start >= 0:
                    end = text.rfind("}" if brace == "{" else "]")
                    if end > start:
                        try:
                            return json.loads(text[start:end + 1])
                        except json.JSONDecodeError:
                            pass
            logger.error("LLM response not valid JSON (first 500 chars): %s", text[:500])
            raise ValueError("LLM 返回内容无法解析为 JSON，报告生成失败")

    def _build_report_user_prompt(self, metrics: CalculatedMetrics) -> str:
        """构建报告生成的 user prompt。"""
        flat = metrics.to_flat_dict()
        metrics_json = json.dumps(flat, ensure_ascii=False, indent=2)

        # 科室毛利
        dept_json = json.dumps(metrics.department_margins, ensure_ascii=False, indent=2)

        # 预算 TOP
        budget_over = json.dumps(metrics.budget_variance_top_over, ensure_ascii=False, indent=2)
        budget_under = json.dumps(metrics.budget_variance_top_under, ensure_ascii=False, indent=2)

        return f"""请基于以下指标数据生成 6 模块财务 BP 分析报告。

分析期间：{metrics.period_label}

## 指标数据
```json
{metrics_json}
```

## 科室毛利
```json
{dept_json}
```

## 预算超支 TOP 3
```json
{budget_over}
```

## 预算节约 TOP 3
```json
{budget_under}
```

要求：
1. 返回 JSON，格式为 {{"modules": [{{"module_number": 1, "title": "...", "summary": "一句话摘要", "narrative_markdown": "正文（markdown）", "tables": {{"表名": [{{"列": "值"}}]}} }}]}}
2. 6 个模块：经营速览、利润瀑布、成本深度拆解、预算执行盘点、效率&风险指标、本期行动建议
3. 正文使用 markdown，表格用结构化数据放在 tables 字段
4. 归因分析基于行业知识，标注指标状态（normal/warning/critical）
5. 行动建议必须是数据事实 + 可能原因 + 可验证方向"""

    def _build_report_context(self, report: AnalysisReport) -> str:
        """将报告核心指标注入对话上下文。"""
        m = report.metrics
        lines = [
            "## 当前报告核心指标",
            f"- 期间: {m.period_label}",
            f"- 营业收入: {m.revenue.value} 万元",
            f"- 毛利率: {m.gross_margin.value}%",
            f"- 净利率: {m.net_margin.value}%",
            f"- 广告费占比: {m.advertising_ratio.value}%",
            f"- 薪酬占比: {m.salary_ratio.value}%",
            f"- 预收款余额: {m.prepaid_balance.value} 万元",
        ]
        if m.safety_margin.value is not None:
            lines.append(f"- 安全边际: {m.safety_margin.value}%")
        return "\n".join(lines)

    @staticmethod
    def _fallback_prompt(filename: str) -> str:
        """prompt 文件缺失时的兜底指令。"""
        if "report" in filename:
            return """你是一位资深医美行业财务 BP（Business Partner），擅长经营分析和数据归因。
请基于提供的指标数据，生成一份结构化分析报告。输出 JSON 格式。"""
        if "chat" in filename:
            return "你是医美行业财务 BP 分析助手，基于报告数据回答经营分析问题。"
        if "mapping" in filename:
            return "你是财务科目分类专家，请为未识别科目建议管理会计科目映射。输出 JSON 数组格式。"
        return "你是专业财务分析助手。"


# ═══════════════════════════════════════
# 全局单例
# ═══════════════════════════════════════

_llm_client: LLMClient | None = None


def get_llm_client() -> LLMClient:
    """获取全局 LLM 客户端单例。"""
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client
