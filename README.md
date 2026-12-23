> **English Summary** *(Full Chinese documentation below)*
>
> **Financial Report Analysis AI Agent** — Management accounting & KPI analyzer built with **Python, Streamlit, OpenAI SDK, pandas, openpyxl, and Pydantic**, engineered around one rule: **100% deterministic code for math, LLMs strictly for reasoning and narrative.**
>
> - **Zero LLM Math Errors:** Python computes account mapping, gross margin, YoY growth, and break-even metrics deterministically via Pydantic contracts.
> - **HITL + 6-Module Executive Report:** Human confirmation locks unmapped accounts before generating an executive BP report with industry benchmarks, multi-turn Q&A, and one-click Excel export.
> - *Localization:* Built on Chinese management accounting statements; the deterministic-KPI + LLM-attribution pattern translates directly to US/EU P&L and SMB/SaaS reporting.

---

# 报告分析 Agent — 医美行业管理会计分析

**上传标准财务报表，代码做科目映射和指标计算，LLM 生成财务 BP 分析报告，支持对话追问。**

---

## 快速开始

```bash
# 1. 安装依赖
pip install pydantic-settings pandas openpyxl openai streamlit

# 2. 配置 API Key（兼容 OpenAI / DeepSeek 等）
cp .env.example .env
# 编辑 .env，填入 OPENAI_API_KEY 和 OPENAI_BASE_URL（用 DeepSeek 无需改代码）

# 3. 启动应用
streamlit run app.py

# 4. 浏览器打开 http://localhost:8501
#    上传 data/财务报表_模拟单院_202406.xlsx 走完整流程
```

**Demo 数据**：`data/财务报表_模拟单院_202406.xlsx` — 模拟单体医美医院 2024年6月 标准财务报表，含利润表主体 + 4 张附表（营业成本/销售费用/管理费用/财务费用明细），35 行科目，基于华韩/朗姿/瑞丽三家上市公司行业均值等比推算。

---

## 整体架构

```
标准财务报表（财政部统一科目，可验证）
      │
      ▼
[代码] 科目映射（财务科目编码 → 管理科目编码，预置对照表）
      │
      ▼
[人工] 确认环节（展示映射结果，处理未识别科目，用户修正后确认）
      │
      ▼
[代码] 指标计算（毛利率、费用率、YoY、盈亏平衡…，零计算错误）
      │
      ▼
[LLM]  分析报告生成（行业知识 + 基准对标 + 归因解读 + 行动建议）
      │
      ▼
[LLM]  对话追问（按模块深入、what-if 推演、阈值调整）
```

### 分工原则

| 层 | 谁做 | 为什么 |
|----|------|--------|
| 科目映射 | 代码为主，LLM 兜底 | 映射是确定性的，可穷举；LLM 只处理边界科目 |
| 人工确认 | 人 | 数据准确是分析的前提，映射结果必须拍板 |
| 指标计算 | 代码 | 算术不需要 LLM，代码 100% 正确 |
| 报告生成 | LLM | 归因、对标、建议——需要行业理解和语义表达 |
| 对话追问 | LLM | 多轮交互，理解用户意图 |

**核心原则：指标计算 100% 用代码，不用 LLM 做算术。**

LLM 会算错 2+3，但不会理解错"广告费增速超过收入增速意味着什么"。所以：代码算毛利率、费用率、YoY、盈亏平衡点——精确到小数点；LLM 只做归因、对标、建议——发挥语义理解优势。两层之间用 pydantic 定义的数据结构对接，互不越界。

---

## 项目亮点

### 1. 三层各司其职，不是黑箱

常见 AI 项目把一切扔给 LLM——解析、计算、分析全黑箱，结果不可控。

本项目的设计：**代码科目映射（精确）→ 人工确认（可靠）→ 代码计算指标（零错误）→ LLM 生成报告（有深度）**。每一层都有明确的输入输出和校验点，出错能定位到具体环节。

### 2. 报告为主 + 对话为辅

```
老板场景：上传 → 确认科目映射 → 拿报告 → 走人
业务负责人场景：看报告 → 追问"广告费为什么超预算" → 深度归因
```

一次生成覆盖 6 大模块的分析报告，同时保留任意追问入口。

### 3. 行业知识注入 Prompt，不堆 RAG

| 方案 | 准确性 | 延迟 | 维护成本 | 适用场景 |
|------|--------|------|---------|---------|
| Prompt 注入 | 100% | 零 | 改文本 | 知识量小、规则明确 |
| RAG | 80~95% | 有检索延迟 | 向量库+文档 | 知识量大、频繁更新 |

医美经营分析的行业知识量极小（成本结构、归因规则、几项基准指标），Prompt 足以装下。**选 Prompt 不选 RAG，不是因为不会做，而是分析过知识量后发现 RAG 是过度设计。**

### 4. 数据驱动的阈值体系

报告中的红黄绿灯标注基于真实行业数据：

- 从**三家医美上市公司（华韩、朗姿、瑞丽）2022-2024 年报**提取波动区间
- 按科目可控性分**三档**（严控/半可控/刚需），不同科目不同阈值
- 阈值方向区分（超支从严，节约可宽）
- 「或」逻辑：大科目小偏差 + 小科目大偏差 都不会漏
- **用户可在对话中调整阈值**

### 5. 医美行业专有分析逻辑

- **预收款 → 划扣 → 确认收入**：科目映射自动识别充值消耗关系
- **广告费是命门**：占收入 15~20%，单列专项分析 + 行业基准对比
- **收入按渠道 × 预收/划扣**：不同渠道充值 vs 消费比例分开看
- **薪酬区分固定 vs 提成**：提成增速与收入增速挂钩，判断人效
- **科室盈利矩阵**：整形科、皮肤科、牙科毛利率天然不同，分开对标

### 6. 财务 BP 视角，不是财务会计

不做"资产负债表平不平"、"科目余额对不对"——那是会计软件的事。

做经营分析：利润瀑布、盈亏平衡、预算差异、广告 ROI、薪酬效率、预收款消耗率。

**价值**：会计告诉老板"赚了多少"，BP 告诉老板"哪里可以多赚、哪里在漏"。

### 7. Demo 阶段的技术克制

| 不做的 | 原因 |
|--------|------|
| RAG 向量检索 | 知识量太小，Prompt 足够 |
| LangChain 等 AI 框架 | OpenAI SDK 原生覆盖本项目场景，无需额外抽象层 |
| 精确成本性态建模 | Demo 不需要，LLM 按科目性质推断即可 |
| 前端看板 | 先跑通逻辑，报告本身就是交付物 |
| 多租户/权限 | Demo 阶段不是问题 |

---

## 报告结构（6 模块）

1. **经营速览** — 核心数字 + 预收款余额 + 一句话定性
2. **利润瀑布** — 收入 → 净利润，每一步吃掉了什么
3. **成本深度拆解** — 广告费 / 薪资 / 物料三项专项分析
4. **预算执行盘点** — 超支 TOP 3 + 节约 TOP 3 + 达成率
5. **效率 & 风险指标** — 盈亏平衡 / 收入来源 / 广告 ROI / 薪酬效率 / 科室矩阵
6. **本期行动建议** — 异常触发制，数据事实 + 可能原因 + 可验证方向

---

## 行业基准数据

基于三家医美上市公司年报提取：

| 指标 | 参考区间 | 预警阈值 | 数据来源 |
|------|---------|---------|---------|
| 毛利率 | 40~50% | < 36% | 华韩/瑞丽/朗姿 |
| 广告费占收入 | 6~13% | > 15% | 华韩/瑞丽 |
| 薪酬占收入 | 31~36% | > 38% | 华韩/瑞丽 |
| 预收款/收入 | 20~40% | < 15% | 华韩/瑞丽 |

完整年报数据见 `data/financial-reports/markdown/`，行业基准阈值配置见 `config.py`，Demo 模拟数据见 `data/财务报表_模拟单院_202406.xlsx`。

---

## 技术栈

| 层 | 选型 | 理由 |
|----|------|------|
| UI | Streamlit | 纯 Python，原生 Chat + Markdown |
| LLM 调用 | OpenAI SDK | 原生覆盖本项目场景，不引入 LangChain |
| 数据处理 | pandas + openpyxl | Excel/CSV 读写 |
| 数据模型 | pydantic | 中间结构 Schema 约束 |
| 配置管理 | pydantic-settings | 类型安全，环境变量加载 |
| 报告渲染 | Markdown + st.dataframe | 正文 MD，表格用交互式组件 |
| 报告导出 | openpyxl | 下载 Excel 报告 |

---

## 参考数据源

- 华韩股份 (430335) 2022-2024 年报 — 纯医美，科目最细
- 朗姿股份 (002612) 2022-2024 年报 — 医美板块毛利率/规模参考
- 瑞丽医美 (02135) 2023-2025 年报 — 人效/耗材成本结构参考
