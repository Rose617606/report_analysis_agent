"""指标计算 — 纯代码计算所有财务指标，LLM 不参与任何算术。

输入：MappingResult + ColumnMapping
输出：CalculatedMetrics（所有字段填充完毕）
"""
from collections import defaultdict
from config import settings
from models import (
    MappedAccount, AccountMapping, MappingResult, ColumnMapping,
    AccountType, ControllabilityTier, MetricStatus, MetricItem,
    CalculatedMetrics, MatchMethod,
)


# ═══════════════════════════════════════════
# 公开 API
# ═══════════════════════════════════════════

def calculate(mapping_result: MappingResult, col_map: ColumnMapping) -> CalculatedMetrics:
    """从映射结果计算全部指标。"""
    result = CalculatedMetrics(period_label=col_map.detected_period)

    accounts = mapping_result.mapped
    rev = _total(accounts, "REVENUE")

    # ═══════════════════════════════════════
    # 核心指标
    # ═══════════════════════════════════════
    revenue_val = rev.get("actual", 0) or 0
    cost_val = _sum_type(accounts, AccountType.COST, "actual")
    gross_profit = revenue_val - cost_val
    gross_margin = gross_profit / revenue_val if revenue_val else None
    net_profit_val = _calc_net_profit(accounts)
    net_margin = net_profit_val / revenue_val if revenue_val else None

    result.revenue.value = revenue_val
    result.cost_of_goods.value = cost_val
    result.gross_profit.value = gross_profit
    result.gross_margin.value = _pct(gross_margin)
    result.net_profit.value = net_profit_val
    result.net_margin.value = _pct(net_margin)

    # 状态判定
    result.gross_margin.status = _judge_range(
        gross_margin, *settings.BENCHMARK_GROSS_MARGIN,
        warn_below=settings.BENCHMARK_GROSS_MARGIN_WARN,
    )
    result.gross_margin.reference_range = f"{settings.BENCHMARK_GROSS_MARGIN[0]*100:.0f}%~{settings.BENCHMARK_GROSS_MARGIN[1]*100:.0f}% 行业参考"

    # ═══════════════════════════════════════
    # 费用大类
    # ═══════════════════════════════════════
    selling_val = _sum_type(accounts, AccountType.SELLING_EXPENSE, "actual")
    admin_val = _sum_type(accounts, AccountType.ADMIN_EXPENSE, "actual")
    finance_val = _sum_type(accounts, AccountType.FINANCE_EXPENSE, "actual")
    total_cost_val = cost_val + selling_val + admin_val + finance_val

    result.selling_expense.value = selling_val
    result.admin_expense.value = admin_val
    result.finance_expense.value = finance_val
    result.total_cost.value = total_cost_val

    selling_ratio = selling_val / revenue_val if revenue_val else None
    admin_ratio = admin_val / revenue_val if revenue_val else None
    result.selling_ratio.value = _pct(selling_ratio)
    result.admin_ratio.value = _pct(admin_ratio)

    # ═══════════════════════════════════════
    # 三大核心成本
    # ═══════════════════════════════════════
    ad_val = _sum_group(accounts, "ADVERTISING", "actual")
    ad_ratio = ad_val / revenue_val if revenue_val else None

    result.advertising.value = ad_val
    result.advertising_ratio.value = _pct(ad_ratio)
    result.advertising_ratio.reference_range = (
        f"行业 {settings.BENCHMARK_AD_RATIO[0]*100:.0f}%~{settings.BENCHMARK_AD_RATIO[1]*100:.0f}%"
    )
    result.advertising_ratio.status = _judge_threshold(
        ad_ratio,
        warn_above=settings.BENCHMARK_AD_RATIO_WARN,
        critical_above=settings.BENCHMARK_AD_RATIO_CRITICAL,
    )

    # 薪酬总额 = 医护 + 销售 + 管理
    salary_medical = _sum_group(accounts, "SALARY_MEDICAL", "actual")
    salary_sales = _sum_group(accounts, "SALARY_SALES", "actual") + _sum_group(accounts, "SALARY_SALES_COMMISSION", "actual")
    salary_admin = _sum_group(accounts, "SALARY_ADMIN", "actual")
    total_salary_val = salary_medical + salary_sales + salary_admin
    salary_ratio = total_salary_val / revenue_val if revenue_val else None

    result.total_salary.value = total_salary_val
    result.salary_ratio.value = _pct(salary_ratio)
    result.salary_ratio.reference_range = (
        f"行业 {settings.BENCHMARK_SALARY_RATIO[0]*100:.0f}%~{settings.BENCHMARK_SALARY_RATIO[1]*100:.0f}%"
    )
    result.salary_ratio.status = _judge_threshold(
        salary_ratio, warn_above=settings.BENCHMARK_SALARY_RATIO_WARN,
    )

    result.salary_medical.value = salary_medical
    result.salary_sales.value = salary_sales
    result.salary_admin.value = salary_admin
    result.salary_medical_ratio.value = _pct(salary_medical / revenue_val if revenue_val else None)
    result.salary_sales_ratio.value = _pct(salary_sales / revenue_val if revenue_val else None)
    result.salary_admin_ratio.value = _pct(salary_admin / revenue_val if revenue_val else None)

    # 物料
    material_val = _sum_group(accounts, "MATERIAL_COST", "actual") + _sum_group(accounts, "CONSUMABLES", "actual")
    material_ratio = material_val / revenue_val if revenue_val else None
    result.material_cost.value = material_val
    result.material_ratio.value = _pct(material_ratio)

    # ═══════════════════════════════════════
    # 预收款
    # ═══════════════════════════════════════
    prepaid_val = _sum_group(accounts, "PREPAID", "actual")
    prepaid_ratio = prepaid_val / (revenue_val or 1)  # 预收款/收入 倍数
    result.prepaid_balance.value = prepaid_val
    result.prepaid_ratio.value = round(prepaid_ratio, 2)
    result.prepaid_ratio.unit = "倍"
    result.prepaid_ratio.reference_range = (
        f"行业 {settings.BENCHMARK_PREPAID_RATIO[0]*100:.0f}%~{settings.BENCHMARK_PREPAID_RATIO[1]*100:.0f}%"
    )
    result.prepaid_ratio.status = _judge_threshold(
        prepaid_ratio, warn_below=settings.BENCHMARK_PREPAID_RATIO_WARN,
    )

    # ═══════════════════════════════════════
    # 同比（需 prior_year 列）
    # ═══════════════════════════════════════
    if col_map.prior_year_col:
        revenue_prior = rev.get("prior_year", 0) or 0
        cost_prior = _sum_type(accounts, AccountType.COST, "prior_year")
        net_prior = revenue_prior - cost_prior - _sum_type(accounts, AccountType.SELLING_EXPENSE, "prior_year") - _sum_type(accounts, AccountType.ADMIN_EXPENSE, "prior_year") - _sum_type(accounts, AccountType.FINANCE_EXPENSE, "prior_year")

        revenue_yoy = (revenue_val - revenue_prior) / revenue_prior if revenue_prior else None
        gross_margin_prior = (revenue_prior - cost_prior) / revenue_prior if revenue_prior else None
        net_profit_yoy = (net_profit_val - net_prior) / abs(net_prior) if net_prior else None

        result.revenue_yoy.value = _pct(revenue_yoy)
        result.gross_margin_change.value = (
            round((gross_margin - gross_margin_prior) * 100, 1)
            if gross_margin is not None and gross_margin_prior is not None else None
        )
        result.gross_margin_change.unit = "pp"

        # 毛利率变动状态
        if result.gross_margin_change.value is not None:
            abs_chg = abs(result.gross_margin_change.value)
            if abs_chg >= settings.WATERFALL_CRITICAL_PPT:
                result.gross_margin_change.status = MetricStatus.CRITICAL
            elif abs_chg >= settings.WATERFALL_WARN_PPT:
                result.gross_margin_change.status = MetricStatus.WARNING

        result.net_profit_yoy.value = _pct(net_profit_yoy)
        result.revenue.prior_value = revenue_prior
        result.net_profit.prior_value = net_prior

    # ═══════════════════════════════════════
    # 盈亏平衡
    # ═══════════════════════════════════════
    fixed_cost = _estimate_fixed_cost(accounts)
    breakeven = fixed_cost / gross_margin if gross_margin and gross_margin > 0 else None
    safety_margin = (revenue_val - breakeven) / revenue_val if breakeven and revenue_val else None

    result.fixed_cost_est.value = round(fixed_cost, 2) if fixed_cost else None
    result.breakeven_revenue.value = round(breakeven, 2) if breakeven else None
    result.safety_margin.value = _pct(safety_margin)
    result.safety_margin.status = _judge_threshold(
        safety_margin,
        warn_below=settings.SAFETY_MARGIN_WARN,
        critical_below=settings.SAFETY_MARGIN_CRITICAL,
    )

    # ═══════════════════════════════════════
    # 广告边际产出
    # ═══════════════════════════════════════
    ad_prior = _sum_group(accounts, "ADVERTISING", "prior_year") if col_map.prior_year_col else None
    if ad_prior and ad_val and ad_prior > 0 and revenue_prior > 0:
        marginal_revenue = revenue_val - revenue_prior
        marginal_ad = ad_val - ad_prior
        if marginal_ad > 0:
            result.ad_marginal_output.value = round(marginal_revenue / marginal_ad, 2)
        result.ad_marginal_output.unit = "倍"

    # ═══════════════════════════════════════
    # 预算差异
    # ═══════════════════════════════════════
    if col_map.budget_col:
        budget_revenue_val = (rev.get("budget") or 0)
        result.budget_revenue_rate.value = _pct(revenue_val / budget_revenue_val if budget_revenue_val else None)
        result.revenue.budget_value = budget_revenue_val

        # 净利润预算达成率
        budget_net = _calc_budget_net_profit(accounts)
        if budget_net:
            result.budget_profit_rate.value = _pct(net_profit_val / budget_net if budget_net else None)

        # TOP 超支/节约
        variances = _compute_budget_variances(accounts, revenue_val)
        result.budget_variance_top_over = _top_variances(variances, "over")
        result.budget_variance_top_under = _top_variances(variances, "under")

    # ═══════════════════════════════════════
    # 科室毛利（如数据存在）
    # ═══════════════════════════════════════
    result.department_margins = _calc_department_margins(accounts)

    return result


# ═══════════════════════════════════════════
# 聚合工具
# ═══════════════════════════════════════════

def _total(accounts: list[MappedAccount], mgmt_code: str) -> dict[str, float]:
    """获取某个管理编码的所有数值列。"""
    for ma in accounts:
        if ma.mapping and ma.mapping.management_code == mgmt_code:
            return {k: (v or 0) for k, v in ma.raw.values.items()}
    return {}


def _sum_group(accounts: list[MappedAccount], mgmt_code: str, role_key: str) -> float:
    """对管理编码匹配的科目求和。role_key = 'actual'|'budget'|'prior_year'|…"""
    total = 0.0
    for ma in accounts:
        if ma.mapping and ma.mapping.management_code == mgmt_code:
            v = ma.raw.values.get(role_key)
            if v is not None:
                total += v
    return total


def _sum_type(accounts: list[MappedAccount], acct_type: AccountType, role_key: str) -> float:
    """对特定 AccountType 的所有科目求和。"""
    total = 0.0
    for ma in accounts:
        if ma.mapping and ma.mapping.account_type == acct_type:
            v = ma.raw.values.get(role_key)
            if v is not None:
                total += v
    return total


def _calc_net_profit(accounts: list[MappedAccount]) -> float:
    """净利润 = 全部收入 - 全部成本费用"""
    income = 0.0
    expenses = 0.0
    for ma in accounts:
        if ma.mapping is None:
            continue
        at = ma.mapping.account_type
        val = _first_actual(ma.raw.values)
        if at in (AccountType.REVENUE, AccountType.OTHER_INCOME):
            income += val or 0
        elif at in (AccountType.COST, AccountType.SELLING_EXPENSE,
                     AccountType.ADMIN_EXPENSE, AccountType.FINANCE_EXPENSE,
                     AccountType.TAX, AccountType.OTHER_EXPENSE):
            expenses += val or 0
    return income - expenses


def _calc_budget_net_profit(accounts: list[MappedAccount]) -> float | None:
    """用预算列数据计算预算净利润。"""
    income = 0.0
    expenses = 0.0
    has_budget = False
    for ma in accounts:
        if ma.mapping is None:
            continue
        at = ma.mapping.account_type
        val = _first_budget(ma.raw.values)
        if val is not None:
            has_budget = True
        if at in (AccountType.REVENUE, AccountType.OTHER_INCOME):
            income += val or 0
        elif at in (AccountType.COST, AccountType.SELLING_EXPENSE,
                     AccountType.ADMIN_EXPENSE, AccountType.FINANCE_EXPENSE,
                     AccountType.TAX, AccountType.OTHER_EXPENSE):
            expenses += val or 0
    return income - expenses if has_budget else None


def _first_actual(values: dict[str, float | None]) -> float:
    """取 actual 标准化 key 的值。"""
    return values.get("actual") or 0


def _first_budget(values: dict[str, float | None]) -> float | None:
    """取 budget 标准化 key 的值。"""
    return values.get("budget")


# ═══════════════════════════════════════════
# 盈亏平衡（简易模型）
# ═══════════════════════════════════════════

def _estimate_fixed_cost(accounts: list[MappedAccount]) -> float:
    """估算固定成本：LOOSE 科目（刚需）+ TIGHT 科目中非提成部分。只计入成本/费用类科目。"""
    fixed = 0.0
    for ma in accounts:
        if ma.mapping is None:
            continue
        at = ma.mapping.account_type
        if at in (AccountType.REVENUE, AccountType.OTHER_INCOME, AccountType.PREPAID):
            continue
        tier = ma.mapping.controllability_tier
        val = _first_actual(ma.raw.values) or 0
        if tier == ControllabilityTier.LOOSE:
            fixed += val
        elif tier == ControllabilityTier.SEMI:
            fixed += val * 0.4
    return fixed


# ═══════════════════════════════════════════
# 预算差异
# ═══════════════════════════════════════════

def _compute_budget_variances(accounts: list[MappedAccount], revenue_val: float
                              ) -> list[dict]:
    """计算每个科目的预算偏差，返回带标注的列表。"""
    results = []
    for ma in accounts:
        if ma.mapping is None:
            continue
        actual_val = _first_actual(ma.raw.values)
        budget_val = _first_budget(ma.raw.values)
        if actual_val == 0 and (budget_val is None or budget_val == 0):
            continue
        if budget_val is None or budget_val == 0:
            continue

        deviation = actual_val - budget_val
        deviation_pct = deviation / abs(budget_val) if budget_val != 0 else None

        # 取可空性分档
        tier = ma.mapping.controllability_tier
        thresholds = {
            ControllabilityTier.TIGHT: settings.THRESHOLD_TIGHT,
            ControllabilityTier.SEMI: settings.THRESHOLD_SEMI,
            ControllabilityTier.LOOSE: settings.THRESHOLD_LOOSE,
        }
        yellow_pct, red_pct = thresholds.get(tier, settings.THRESHOLD_SEMI)

        # 方向：超支从严
        if deviation > 0:
            yellow = yellow_pct
            red = red_pct
        else:
            # 节约放宽 5pp
            yellow = yellow_pct + 0.05
            red = red_pct + 0.05

        # 兜底：小科目最多标黄
        is_minor = (abs(actual_val) < revenue_val * settings.MINOR_ACCOUNT_THRESHOLD
                    if revenue_val else False)

        # 或逻辑：百分比 OR 绝对值
        abs_threshold_red = revenue_val * 0.02 if revenue_val else float("inf")

        status = MetricStatus.NORMAL
        if deviation_pct is not None:
            abs_dev = abs(deviation_pct)
            if abs_dev >= (yellow if deviation > 0 else yellow):
                status = MetricStatus.WARNING
            if abs_dev >= (red if deviation > 0 else red) or (abs(deviation) >= abs_threshold_red):
                status = MetricStatus.CRITICAL
            if is_minor and status == MetricStatus.CRITICAL:
                status = MetricStatus.WARNING

        results.append({
            "management_code": ma.mapping.management_code,
            "management_name": ma.mapping.management_name,
            "actual": round(actual_val, 2),
            "budget": round(budget_val, 2),
            "deviation": round(deviation, 2),
            "deviation_pct": round(deviation_pct * 100, 1) if deviation_pct is not None else None,
            "tier": tier.name,
            "status": status.value,
            "is_minor": is_minor,
        })

    return results


def _top_variances(variances: list[dict], direction: str) -> list[dict]:
    """取超支/节约 TOP 3。"""
    if direction == "over":
        filtered = [v for v in variances if v["deviation"] > 0]
    else:
        filtered = [v for v in variances if v["deviation"] < 0]

    sorted_list = sorted(filtered, key=lambda v: abs(v["deviation"]), reverse=True)
    return sorted_list[:3]


# ═══════════════════════════════════════════
# 科室毛利（占位—需用户提供科室维度数据）
# ═══════════════════════════════════════════

def _calc_department_margins(accounts: list[MappedAccount]) -> list[dict]:
    """尝试从科目名中提取科室维度（如科目名中包含"整形科/皮肤科/牙科"）。"""
    dept_keywords = {
        "整形科": ["整形", "外科"],
        "皮肤科": ["皮肤", "光电", "激光"],
        "牙科": ["牙科", "口腔", "齿科", "正畸"],
        "注射科": ["注射", "微整", "微整形", "填充"],
        "中医科": ["中医", "中药"],
    }

    dept_data: dict[str, dict[str, float]] = defaultdict(lambda: {"revenue": 0, "cost": 0})

    for ma in accounts:
        if ma.mapping is None:
            continue
        name = ma.raw.sub_name + ma.raw.category
        matched_dept = None
        for dept, keywords in dept_keywords.items():
            if any(kw in name for kw in keywords):
                matched_dept = dept
                break

        if not matched_dept:
            continue

        d = dept_data[matched_dept]
        at = ma.mapping.account_type
        val = _first_actual(ma.raw.values) or 0
        if at == AccountType.REVENUE:
            d["revenue"] += val
        elif at == AccountType.COST:
            d["cost"] += val

    result = []
    for dept, data in dept_data.items():
        rev = data["revenue"]
        cost = data["cost"]
        margin = (rev - cost) / rev if rev else None
        result.append({
            "department": dept,
            "revenue": round(rev, 2),
            "cost": round(cost, 2),
            "gross_margin": round(margin * 100, 1) if margin is not None else None,
        })

    return sorted(result, key=lambda x: x["revenue"], reverse=True)


# ═══════════════════════════════════════════
# 判定工具
# ═══════════════════════════════════════════

def _pct(val: float | None) -> float | None:
    """小数 → 百分比数值（0.35 → 35.0）。"""
    if val is None:
        return None
    return round(val * 100, 1)


def _judge_range(val: float | None, low: float, high: float,
                 warn_below: float | None = None,
                 critical_below: float | None = None,
                 warn_above: float | None = None,
                 critical_above: float | None = None) -> MetricStatus:
    """判断指标值相对于参考区间的状态。"""
    if val is None:
        return MetricStatus.INFO
    if critical_below is not None and val <= critical_below:
        return MetricStatus.CRITICAL
    if critical_above is not None and val >= critical_above:
        return MetricStatus.CRITICAL
    if warn_below is not None and val <= warn_below:
        return MetricStatus.WARNING
    if warn_above is not None and val >= warn_above:
        return MetricStatus.WARNING
    if low <= val <= high:
        return MetricStatus.NORMAL
    return MetricStatus.INFO


def _judge_threshold(val: float | None,
                     warn_below: float | None = None,
                     critical_below: float | None = None,
                     warn_above: float | None = None,
                     critical_above: float | None = None) -> MetricStatus:
    """单侧阈值判定（不含正常区间）。"""
    if val is None:
        return MetricStatus.INFO
    if critical_below is not None and val <= critical_below:
        return MetricStatus.CRITICAL
    if critical_above is not None and val >= critical_above:
        return MetricStatus.CRITICAL
    if warn_below is not None and val <= warn_below:
        return MetricStatus.WARNING
    if warn_above is not None and val >= warn_above:
        return MetricStatus.WARNING
    return MetricStatus.NORMAL
