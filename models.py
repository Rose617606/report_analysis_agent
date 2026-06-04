"""Pydantic 数据模型 — 贯穿全流程的数据结构。"""
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


# ═══════════════════════════════════════════
# 枚举
# ═══════════════════════════════════════════

class AccountType(str, Enum):
    REVENUE = "revenue"
    COST = "cost"                       # 营业成本
    SELLING_EXPENSE = "selling_expense" # 销售费用
    ADMIN_EXPENSE = "admin_expense"     # 管理费用
    FINANCE_EXPENSE = "finance_expense" # 财务费用
    OTHER_INCOME = "other_income"
    OTHER_EXPENSE = "other_expense"
    TAX = "tax"
    PREPAID = "prepaid"                 # 预收款
    SUMMARY = "summary"                 # 小计行（跳过）


class ControllabilityTier(int, Enum):
    TIGHT = 1       # 严控：管理层直接可控
    SEMI = 2        # 半可控：跟业务量挂钩
    LOOSE = 3       # 刚需：固定或外部决定


class MatchMethod(str, Enum):
    EXACT = "exact"
    FUZZY = "fuzzy"
    MANUAL = "manual"
    LLM = "llm"


class MetricStatus(str, Enum):
    NORMAL = "normal"
    WARNING = "warning"
    CRITICAL = "critical"
    INFO = "info"


class AppStep(str, Enum):
    UPLOAD = "upload"
    PREVIEW = "preview"
    MAPPING = "mapping"
    MAPPING_CONFIRM = "mapping_confirm"
    CALCULATING = "calculating"
    REPORT = "report"
    CHAT = "chat"


# ═══════════════════════════════════════════
# 数据解析层
# ═══════════════════════════════════════════

class RawAccountRow(BaseModel):
    """Excel 中的一行原始科目数据。"""
    row_index: int
    category: str = ""                  # 一级分类（"主营业务成本" / "销售费用" / …）
    sub_name: str = ""                  # 二级科目名（"人员工资" / "广告费" / …）
    values: dict[str, float | None]     # 列名 → 数值（含 None 表示无数据）


class ColumnMapping(BaseModel):
    """Excel 各列的语义识别结果。"""
    actual_col: str = ""                # 当期实际数列名
    budget_col: str = ""                # 预算列名
    prior_month_col: str = ""           # 上月/环比列名
    prior_year_col: str = ""            # 同期/同比列名
    ytd_col: str = ""                   # 累计列名
    prior_ytd_col: str = ""             # 同期累计列名
    detected_period: str = ""           # 识别出的分析期间（"2024年1月"）
    unrecognized_cols: list[str] = []   # 未能识别的列


# ═══════════════════════════════════════════
# 科目映射层
# ═══════════════════════════════════════════

class AccountMapping(BaseModel):
    """一条映射规则：标准科目 → 管理科目。"""
    standard_category: str              # 标准财务科目大类
    standard_sub_name: str              # 标准财务科目名称
    management_code: str                # 管理科目编码（"ADVERTISING", "SALARY_MEDICAL"…）
    management_name: str                # 管理科目中文名
    account_type: AccountType
    controllability_tier: ControllabilityTier = ControllabilityTier.SEMI


class MappedAccount(BaseModel):
    """一个已完成映射的科目。"""
    raw: RawAccountRow
    mapping: AccountMapping | None = None   # None = 未识别
    match_method: MatchMethod = MatchMethod.EXACT
    user_override: bool = False


class MappingResult(BaseModel):
    """映射结果汇总。"""
    mapped: list[MappedAccount]
    unrecognized: list[MappedAccount]
    total_accounts: int
    recognized_count: int


# ═══════════════════════════════════════════
# 指标计算层
# ═══════════════════════════════════════════

class MetricItem(BaseModel):
    """单个指标。"""
    key: str
    label: str                          # 显示名
    value: float | None = None          # 指标值
    unit: str = ""                      # "%" / "万元" / "倍"
    reference_range: str = ""           # "40%~50%"
    status: MetricStatus = MetricStatus.INFO
    detail: str = ""                    # 补充说明
    prior_value: float | None = None    # 同期值（用于计算变动）
    budget_value: float | None = None   # 预算值


class CalculatedMetrics(BaseModel):
    """代码计算出的全部指标，LLM 读取此结构生成报告。"""
    period_label: str = ""

    # ── 核心 ──
    revenue: MetricItem = MetricItem(key="revenue", label="营业收入", unit="万元")
    cost_of_goods: MetricItem = MetricItem(key="cost_of_goods", label="营业成本", unit="万元")
    gross_profit: MetricItem = MetricItem(key="gross_profit", label="毛利", unit="万元")
    gross_margin: MetricItem = MetricItem(key="gross_margin", label="毛利率", unit="%")
    net_profit: MetricItem = MetricItem(key="net_profit", label="净利润", unit="万元")
    net_margin: MetricItem = MetricItem(key="net_margin", label="净利润率", unit="%")

    # ── 费用大类 ──
    selling_expense: MetricItem = MetricItem(key="selling_expense", label="销售费用", unit="万元")
    admin_expense: MetricItem = MetricItem(key="admin_expense", label="管理费用", unit="万元")
    finance_expense: MetricItem = MetricItem(key="finance_expense", label="财务费用", unit="万元")
    total_cost: MetricItem = MetricItem(key="total_cost", label="总成本费用", unit="万元")

    selling_ratio: MetricItem = MetricItem(key="selling_ratio", label="销售费用率", unit="%")
    admin_ratio: MetricItem = MetricItem(key="admin_ratio", label="管理费用率", unit="%")

    # ── 三大核心成本 ──
    advertising: MetricItem = MetricItem(key="advertising", label="广告费", unit="万元")
    advertising_ratio: MetricItem = MetricItem(key="advertising_ratio", label="广告费占收入比", unit="%")
    total_salary: MetricItem = MetricItem(key="total_salary", label="薪酬总额", unit="万元")
    salary_ratio: MetricItem = MetricItem(key="salary_ratio", label="薪酬占收入比", unit="%")
    material_cost: MetricItem = MetricItem(key="material_cost", label="物料耗材", unit="万元")
    material_ratio: MetricItem = MetricItem(key="material_ratio", label="物料占收入比", unit="%")

    # ── 薪酬三分线 ──
    salary_medical: MetricItem = MetricItem(key="salary_medical", label="医护薪酬", unit="万元")
    salary_sales: MetricItem = MetricItem(key="salary_sales", label="销售薪酬", unit="万元")
    salary_admin: MetricItem = MetricItem(key="salary_admin", label="管理薪酬", unit="万元")
    salary_medical_ratio: MetricItem = MetricItem(key="salary_medical_ratio", label="医护薪酬占收入", unit="%")
    salary_sales_ratio: MetricItem = MetricItem(key="salary_sales_ratio", label="销售薪酬占收入", unit="%")
    salary_admin_ratio: MetricItem = MetricItem(key="salary_admin_ratio", label="管理薪酬占收入", unit="%")

    # ── 预收款 ──
    prepaid_balance: MetricItem = MetricItem(key="prepaid_balance", label="预收款余额", unit="万元")
    prepaid_ratio: MetricItem = MetricItem(key="prepaid_ratio", label="预收款/月收入", unit="倍")

    # ── 同比 ──
    revenue_yoy: MetricItem = MetricItem(key="revenue_yoy", label="收入同比", unit="%")
    gross_margin_change: MetricItem = MetricItem(key="gross_margin_change", label="毛利率变动", unit="pp")
    net_profit_yoy: MetricItem = MetricItem(key="net_profit_yoy", label="净利润同比", unit="%")

    # ── 盈亏平衡 ──
    fixed_cost_est: MetricItem = MetricItem(key="fixed_cost_est", label="估算固定成本", unit="万元")
    breakeven_revenue: MetricItem = MetricItem(key="breakeven_revenue", label="保本收入", unit="万元")
    safety_margin: MetricItem = MetricItem(key="safety_margin", label="安全边际", unit="%")

    # ── 效率 ──
    ad_marginal_output: MetricItem = MetricItem(key="ad_marginal_output", label="广告边际产出", unit="倍")

    # ── 预算差异 ──
    budget_revenue_rate: MetricItem = MetricItem(key="budget_revenue_rate", label="收入预算达成率", unit="%")
    budget_profit_rate: MetricItem = MetricItem(key="budget_profit_rate", label="利润预算达成率", unit="%")
    budget_variance_top_over: list[dict] = []   # 超支 TOP 3
    budget_variance_top_under: list[dict] = []  # 节约 TOP 3

    # ── 科室毛利 ──
    department_margins: list[dict] = []

    # ── 扁平化访问 ──
    def to_flat_dict(self) -> dict[str, dict]:
        """将所有指标展平为 {key: {label, value, unit, status, ...}}，便于 LLM prompt 注入。"""
        result = {}
        for field_name, field_info in self.model_fields.items():
            if field_name in ("period_label", "budget_variance_top_over",
                              "budget_variance_top_under", "department_margins"):
                continue
            val = getattr(self, field_name)
            if isinstance(val, MetricItem):
                result[field_name] = val.model_dump()
        return result


# ═══════════════════════════════════════════
# 报告层
# ═══════════════════════════════════════════

class ReportModule(BaseModel):
    """报告中的一个模块。"""
    module_number: int
    title: str
    summary: str = ""                       # 一句话摘要
    narrative_markdown: str = ""            # LLM 生成的正文
    tables: dict[str, list[dict]] = {}      # {表名: [{列: 值}]}


class AnalysisReport(BaseModel):
    """完整分析报告。"""
    metrics: CalculatedMetrics
    modules: list[ReportModule] = []
    generated_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    disclaimers: list[str] = []


# ═══════════════════════════════════════════
# 对话层
# ═══════════════════════════════════════════

class ChatMessage(BaseModel):
    role: str  # "user" | "assistant" | "system"
    content: str
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
