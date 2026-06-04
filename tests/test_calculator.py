"""Tests for calculator.py — metric calculation, status judgment, budget variance."""
import pytest
from models import (
    RawAccountRow, MappedAccount, AccountMapping, ColumnMapping,
    AccountType, ControllabilityTier, MatchMethod, MetricStatus,
    MappingResult, CalculatedMetrics,
)
from calculator import calculate, _sum_group, _sum_type, _pct, _judge_range, _judge_threshold


# ═══════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════

@pytest.fixture
def col_map():
    return ColumnMapping(
        actual_col="actual",
        budget_col="budget",
        prior_year_col="prior_year",
        detected_period="2024年1月",
    )


def _make_account(name, code, acct_type, tier, actual, budget=None, prior_year=None):
    """快捷构造 MappedAccount。"""
    values = {"actual": actual}
    if budget is not None:
        values["budget"] = budget
    if prior_year is not None:
        values["prior_year"] = prior_year
    mapping = AccountMapping(
        standard_category="test",
        standard_sub_name=name,
        management_code=code,
        management_name=name,
        account_type=acct_type,
        controllability_tier=tier,
    )
    raw = RawAccountRow(row_index=0, sub_name=name, values=values)
    return MappedAccount(raw=raw, mapping=mapping, match_method=MatchMethod.EXACT)


def _make_result(accounts):
    return MappingResult(
        mapped=accounts,
        unrecognized=[],
        total_accounts=len(accounts),
        recognized_count=len(accounts),
    )


# ═══════════════════════════════════════
# Core Metrics
# ═══════════════════════════════════════

class TestCoreMetrics:
    def test_revenue_and_cost(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, 500),
            _make_account("成本", "COST", AccountType.COST,
                          ControllabilityTier.SEMI, 280),
        ]
        m = calculate(_make_result(accounts), col_map)
        assert m.revenue.value == 500.0
        assert m.cost_of_goods.value == 280.0
        assert m.gross_profit.value == 220.0
        assert m.gross_margin.value == 44.0

    def test_net_profit(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, 500),
            _make_account("成本", "COST", AccountType.COST,
                          ControllabilityTier.SEMI, 200),
            _make_account("销售费", "ADVERTISING", AccountType.SELLING_EXPENSE,
                          ControllabilityTier.TIGHT, 50),
            _make_account("管理费", "SALARY_ADMIN", AccountType.ADMIN_EXPENSE,
                          ControllabilityTier.SEMI, 30),
            _make_account("财务费", "FINANCE_INTEREST", AccountType.FINANCE_EXPENSE,
                          ControllabilityTier.LOOSE, 5),
        ]
        m = calculate(_make_result(accounts), col_map)
        # Net = 500 - 200 - 50 - 30 - 5 = 215
        assert m.net_profit.value == 215.0
        assert m.net_margin.value == 43.0


# ═══════════════════════════════════════
# Advertising / Salary / Material
# ═══════════════════════════════════════

class TestExpenseBreakdown:
    def test_advertising_aggregated(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, 500),
            _make_account("广告费", "ADVERTISING", AccountType.SELLING_EXPENSE,
                          ControllabilityTier.TIGHT, 35),
            _make_account("推广费", "ADVERTISING", AccountType.SELLING_EXPENSE,
                          ControllabilityTier.TIGHT, 20),
        ]
        m = calculate(_make_result(accounts), col_map)
        assert m.advertising.value == 55.0
        assert m.advertising_ratio.value == 11.0
        assert m.advertising_ratio.status == MetricStatus.NORMAL

    def test_salary_breakdown(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, 500),
            _make_account("医护", "SALARY_MEDICAL", AccountType.COST,
                          ControllabilityTier.SEMI, 50),
            _make_account("销售", "SALARY_SALES", AccountType.SELLING_EXPENSE,
                          ControllabilityTier.SEMI, 60),
            _make_account("提成", "SALARY_SALES_COMMISSION", AccountType.SELLING_EXPENSE,
                          ControllabilityTier.SEMI, 25),
            _make_account("管理", "SALARY_ADMIN", AccountType.ADMIN_EXPENSE,
                          ControllabilityTier.SEMI, 40),
        ]
        m = calculate(_make_result(accounts), col_map)
        assert m.salary_medical.value == 50.0
        assert m.salary_sales.value == 85.0  # 60+25
        assert m.salary_admin.value == 40.0
        assert m.total_salary.value == 175.0
        assert m.salary_ratio.value == 35.0

    def test_material_cost(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, 500),
            _make_account("耗材", "CONSUMABLES", AccountType.COST,
                          ControllabilityTier.SEMI, 30),
        ]
        m = calculate(_make_result(accounts), col_map)
        assert m.material_cost.value == 30.0


# ═══════════════════════════════════════
# YoY
# ═══════════════════════════════════════

class TestYoY:
    def test_revenue_yoy(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, actual=500, prior_year=450),
        ]
        m = calculate(_make_result(accounts), col_map)
        assert m.revenue_yoy.value == pytest.approx(11.1, abs=0.1)

    def test_gross_margin_change(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, actual=500, prior_year=450),
            _make_account("成本", "COST", AccountType.COST,
                          ControllabilityTier.SEMI, actual=280, prior_year=240),
        ]
        m = calculate(_make_result(accounts), col_map)
        # Current GM = (500-280)/500 = 44%
        # Prior GM = (450-240)/450 = 46.7%
        # Change = -2.7pp — 超过 2pp 应标黄
        assert m.gross_margin_change.value is not None
        assert abs(m.gross_margin_change.value) > 2.0

    def test_no_prior_year_col_skips_yoy(self):
        col_no_prior = ColumnMapping(actual_col="actual", budget_col="budget")
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, actual=500),
        ]
        m = calculate(_make_result(accounts), col_no_prior)
        assert m.revenue_yoy.value is None


# ═══════════════════════════════════════
# Prepaid / Safety Margin
# ═══════════════════════════════════════

class TestPrepaid:
    def test_prepaid_balance_and_ratio(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, 500),
            _make_account("预收", "PREPAID", AccountType.PREPAID,
                          ControllabilityTier.SEMI, 120),
        ]
        m = calculate(_make_result(accounts), col_map)
        assert m.prepaid_balance.value == 120.0
        assert m.prepaid_ratio.value == pytest.approx(0.24, abs=0.01)


class TestSafetyMargin:
    def test_safety_margin_calculated(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, 500),
            _make_account("成本", "COST", AccountType.COST,
                          ControllabilityTier.SEMI, 250),
            _make_account("固定租金", "ADMIN_RENT", AccountType.ADMIN_EXPENSE,
                          ControllabilityTier.LOOSE, 80),
        ]
        m = calculate(_make_result(accounts), col_map)
        # GM = 50%, FixedCost ≈ 80 (LOOSE rent) + 250*0.4 (SEMI cost) = 180
        # Breakeven = 180/0.5 = 360, Safety = (500-360)/500 ≈ 28%
        assert m.safety_margin.value is not None
        assert m.fixed_cost_est.value is not None
        assert m.breakeven_revenue.value is not None


# ═══════════════════════════════════════
# Budget Variance
# ═══════════════════════════════════════

class TestBudgetVariance:
    def test_budget_revenue_rate(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, actual=500, budget=480),
        ]
        m = calculate(_make_result(accounts), col_map)
        assert m.budget_revenue_rate.value == pytest.approx(104.2, abs=0.1)

    def test_budget_over_top3(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, actual=500, budget=480),
            _make_account("广告", "ADVERTISING", AccountType.SELLING_EXPENSE,
                          ControllabilityTier.TIGHT, actual=40, budget=30),
            _make_account("招待费", "SELLING_ENTERTAINMENT", AccountType.SELLING_EXPENSE,
                          ControllabilityTier.TIGHT, actual=15, budget=10),
        ]
        m = calculate(_make_result(accounts), col_map)
        assert len(m.budget_variance_top_over) >= 1

    def test_no_budget_col_skips(self):
        col_no_budget = ColumnMapping(actual_col="actual", prior_year_col="prior_year")
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, actual=500),
        ]
        m = calculate(_make_result(accounts), col_no_budget)
        assert m.budget_revenue_rate.value is None
        assert m.budget_variance_top_over == []


# ═══════════════════════════════════════
# Status Judgment
# ═══════════════════════════════════════

class TestStatusJudgment:
    def test_normal_status(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, 500),
            _make_account("成本", "COST", AccountType.COST,
                          ControllabilityTier.SEMI, 280),
        ]
        m = calculate(_make_result(accounts), col_map)
        assert m.gross_margin.status == MetricStatus.NORMAL  # 44% in 40-50% range

    def test_ad_warning(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, 500),
            _make_account("广告", "ADVERTISING", AccountType.SELLING_EXPENSE,
                          ControllabilityTier.TIGHT, 80),  # 16%
        ]
        m = calculate(_make_result(accounts), col_map)
        assert m.advertising_ratio.status == MetricStatus.WARNING

    def test_ad_critical(self, col_map):
        accounts = [
            _make_account("收入", "REVENUE", AccountType.REVENUE,
                          ControllabilityTier.SEMI, 500),
            _make_account("广告", "ADVERTISING", AccountType.SELLING_EXPENSE,
                          ControllabilityTier.TIGHT, 100),  # 20%
        ]
        m = calculate(_make_result(accounts), col_map)
        assert m.advertising_ratio.status == MetricStatus.CRITICAL


# ═══════════════════════════════════════
# Utilities
# ═══════════════════════════════════════

class TestPct:
    def test_pct_converts_decimal(self):
        assert _pct(0.44) == 44.0

    def test_pct_none(self):
        assert _pct(None) is None


class TestJudgeRange:
    def test_normal(self):
        assert _judge_range(0.44, 0.40, 0.50) == MetricStatus.NORMAL

    def test_warning_below(self):
        assert _judge_range(0.30, 0.40, 0.50, warn_below=0.36) == MetricStatus.WARNING

    def test_critical_below(self):
        assert _judge_range(0.20, 0.40, 0.50, critical_below=0.30) == MetricStatus.CRITICAL

    def test_none_is_info(self):
        assert _judge_range(None, 0.40, 0.50) == MetricStatus.INFO
