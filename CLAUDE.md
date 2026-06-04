# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Status

医美行业管理会计分析 Agent — 已实现核心 Pipeline（8 文件）。Demo 可运行 `streamlit run app.py`。

## Commands

```bash
# 安装依赖
pip install pydantic-settings pandas openpyxl openai streamlit

# 启动应用
streamlit run app.py

# 验证所有模块导入
python -c "from config import settings; from models import CalculatedMetrics; from parser import parse_file; from mapping import map_accounts; from calculator import calculate; from llm_client import get_llm_client; print('All OK')"

# 设置 API Key
export OPENAI_API_KEY=sk-xxx     # Linux/Mac
set OPENAI_API_KEY=sk-xxx        # Windows cmd
$env:OPENAI_API_KEY="sk-xxx"     # Windows PowerShell
```

## Architecture

```
app.py          → Streamlit UI（8步流程：上传→预览→映射→确认→计算→报告→对话）
config.py       → pydantic-settings 集中配置（LLM、基准值、阈值）
models.py       → pydantic 数据模型（AccountType/MappedAccount/CalculatedMetrics/AnalysisReport…）
parser.py       → Excel/CSV 解析（RawAccountRow、ColumnMapping、数值清洗）
mapping.py      → 财务科目→管理科目映射（精确→模糊→未识别，30+预置对照表+同义词）
calculator.py   → 代码层指标计算（毛利率/费用率/YoY/预算差异/盈亏平衡/安全边际/效率指标）
llm_client.py   → OpenAI SDK 封装（报告生成、对话追问、映射建议）
prompts/        → LLM 提示词（report_generation/chat/mapping_suggest）
data/           → 参考数据（3家上市公司9份年报 Markdown）
```

### Data Flow

```
Excel/CSV 上传 → parser.py（list[RawAccountRow] + ColumnMapping）
  → mapping.py（→ MappedAccount，pre-defined 对照表 + 同义词匹配）
  → 人工确认（Streamlit UI，LLM 建议/手动选择处理未识别科目）
  → calculator.py（→ CalculatedMetrics，纯代码计算 ~35 个指标）
  → llm_client.py（→ AnalysisReport，LLM 生成 6 模块 Markdown + 表格）
  → Streamlit：st.markdown（正文）+ st.dataframe（表格）+ Chat 追问
```

### Key Design Decisions

1. **代码 vs LLM 分工**：指标计算 100% 代码（算术不需要 AI），LLM 只做语义层（归因/对标/建议）
2. **科目映射 → 代码为主**：预置对照表（STANDARD_TO_MANAGEMENT_MAP）覆盖常见科目，LLM 只兜底边界 case
3. **输入 → 标准财务报表**：财政部统一科目，避免 LLM 解析非标科目名的幻觉
4. **报告输出 → JSON**：LLM 返回 {modules: [{narrative_markdown, tables}]}，前端分别渲染
5. **无 AI 框架**：用 OpenAI SDK 原生调用，不引入 LangChain（过度设计）
6. **行业知识 → Prompt 注入**：知识量小（3 家公司基准 + 行业特征），不用 RAG

### Prompts Directory

- `prompts/report_generation.md` — 报告生成，含行业基准、归因规则、6 模块 JSON 格式
- `prompts/chat.md` — 对话追问，含能力范围和回答原则
- `prompts/mapping_suggest.md` — LLM 映射建议，含完整管理编码体系
