"""Tests for mapping.py — account code mapping and synonym matching."""
from models import (
    RawAccountRow, MappedAccount, AccountMapping, MappingResult,
    AccountType, ControllabilityTier, MatchMethod,
)
from mapping import (
    map_accounts, map_single_account, get_unrecognized_suggestions,
    build_index, STANDARD_TO_MANAGEMENT_MAP,
)
import pytest


class TestExactMatch:
    def test_known_revenue_mapped(self):
        row = RawAccountRow(row_index=0, sub_name="营业收入",
                            values={"actual": 500.0})
        ma = map_single_account(row)
        assert ma.mapping is not None
        assert ma.mapping.management_code == "REVENUE"
        assert ma.match_method == MatchMethod.EXACT

    def test_known_advertising_mapped(self):
        row = RawAccountRow(row_index=1, sub_name="广告费",
                            values={"actual": 35.0})
        ma = map_single_account(row)
        assert ma.mapping is not None
        assert ma.mapping.management_code == "ADVERTISING"

    def test_known_salary_sales_mapped(self):
        row = RawAccountRow(row_index=2, sub_name="销售人员薪酬",
                            values={"actual": 60.0})
        ma = map_single_account(row)
        assert ma.mapping is not None
        assert ma.mapping.management_code == "SALARY_SALES"

    def test_known_prepaid_mapped(self):
        for name in ["预收款项", "合同负债"]:
            row = RawAccountRow(row_index=3, sub_name=name,
                                values={"actual": 100.0})
            ma = map_single_account(row)
            assert ma.mapping is not None, f"{name} should be mapped"
            assert ma.mapping.management_code == "PREPAID"


class TestSynonymMatch:
    def test_promotion_synonym_maps_to_advertising(self):
        row = RawAccountRow(row_index=0, sub_name="业务宣传费",
                            values={"actual": 20.0})
        ma = map_single_account(row)
        assert ma.mapping is not None
        assert ma.mapping.management_code == "ADVERTISING"

    def test_platform_fee_mapped(self):
        row = RawAccountRow(row_index=1, sub_name="平台服务费",
                            values={"actual": 5.0})
        ma = map_single_account(row)
        assert ma.mapping is not None
        assert ma.mapping.management_code == "PLATFORM_FEE"

    @pytest.mark.parametrize("name,expected_code", [
        ("广告费", "ADVERTISING"),
        ("业务宣传费", "ADVERTISING"),
        ("推广费", "ADVERTISING"),
        ("网络推广费", "ADVERTISING"),
    ])
    def test_advertising_variants(self, name, expected_code):
        row = RawAccountRow(row_index=0, sub_name=name,
                            values={"actual": 10.0})
        ma = map_single_account(row)
        assert ma.mapping is not None, f"{name} not mapped"
        assert ma.mapping.management_code == expected_code


class TestUnknownMapping:
    def test_unknown_account_is_none(self):
        row = RawAccountRow(row_index=0, sub_name="神秘未知科目XYZ",
                            values={"actual": 99.0})
        ma = map_single_account(row)
        assert ma.mapping is None
        assert ma.match_method == MatchMethod.MANUAL

    def test_unrecognized_suggestions_generated(self):
        row = RawAccountRow(row_index=0, sub_name="神秘未知科目XYZ",
                            values={"actual": 99.0})
        ma = map_single_account(row)
        assert ma.mapping is None
        suggestions = get_unrecognized_suggestions(
            [MappedAccount(raw=row, mapping=None, match_method=MatchMethod.MANUAL)]
        )
        assert len(suggestions) == 1
        assert suggestions[0]["raw_name"] == "神秘未知科目XYZ"


class TestMapAccounts:
    def test_all_known_mapped(self):
        rows = [
            RawAccountRow(row_index=0, sub_name=n, values={"actual": 10.0})
            for n in ["营业收入", "广告费", "管理人员薪酬", "租金", "利息费用"]
        ]
        result = map_accounts(rows)
        assert result.recognized_count == 5
        assert len(result.unrecognized) == 0

    def test_partial_known(self):
        rows = [
            RawAccountRow(row_index=0, sub_name=n, values={"actual": 10.0})
            for n in ["营业收入", "广告费", "神秘科目ABC", "未知XYZ"]
        ]
        result = map_accounts(rows)
        assert result.recognized_count == 2
        assert len(result.unrecognized) == 2


class TestControllabilityTier:
    def test_advertising_is_tight(self):
        row = RawAccountRow(row_index=0, sub_name="广告费",
                            values={"actual": 10.0})
        ma = map_single_account(row)
        assert ma.mapping.controllability_tier == ControllabilityTier.TIGHT

    def test_rent_is_loose(self):
        row = RawAccountRow(row_index=0, sub_name="租金",
                            values={"actual": 10.0})
        ma = map_single_account(row)
        assert ma.mapping.controllability_tier == ControllabilityTier.LOOSE

    def test_salary_is_semi(self):
        row = RawAccountRow(row_index=0, sub_name="销售人员薪酬",
                            values={"actual": 10.0})
        ma = map_single_account(row)
        assert ma.mapping.controllability_tier == ControllabilityTier.SEMI


class TestBuildIndex:
    def test_index_has_expected_entries(self):
        idx = build_index()
        assert len(idx) >= 30
        assert "营业收入" in idx
        assert "广告费" in idx
        assert "预收款项" in idx


class TestUserOverride:
    def test_manual_override_mapping(self):
        row = RawAccountRow(row_index=0, sub_name="神秘科目X",
                            values={"actual": 99.0})
        user_mapping = AccountMapping(
            standard_category="管理费用",
            standard_sub_name="神秘科目X",
            management_code="ADMIN_OFFICE",
            management_name="办公费",
            account_type=AccountType.ADMIN_EXPENSE,
        )
        ma = map_single_account(row, user_mapping=user_mapping)
        assert ma.mapping is not None
        assert ma.mapping.management_code == "ADMIN_OFFICE"
        assert ma.user_override is True
        assert ma.match_method == MatchMethod.MANUAL
