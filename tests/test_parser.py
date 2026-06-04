"""Tests for parser.py — Excel/CSV parsing and column detection."""
import pandas as pd
from parser import parse_file, get_preview, get_summary
from models import RawAccountRow, ColumnMapping


class TestParseFile:
    def test_parse_excel_returns_rows(self, mock_excel):
        rows, col_map, raw_df = parse_file(mock_excel)
        assert len(rows) == 13
        assert isinstance(col_map, ColumnMapping)
        assert raw_df is not None

    def test_parse_csv_returns_rows(self, mock_csv):
        rows, col_map, raw_df = parse_file(mock_csv)
        assert len(rows) == 13

    def test_values_have_standardized_keys(self, mock_excel):
        rows, _, _ = parse_file(mock_excel)
        for r in rows:
            assert all(k in ("actual", "budget", "prior_year") for k in r.values.keys())

    def test_actual_values_are_floats(self, mock_excel):
        rows, _, _ = parse_file(mock_excel)
        rev_row = next(r for r in rows if r.sub_name == "营业收入")
        assert rev_row.values["actual"] == 500.0
        assert rev_row.values["budget"] == 480.0

    def test_column_mapping_detection(self, mock_excel):
        _, col_map, _ = parse_file(mock_excel)
        assert col_map.actual_col != ""
        assert col_map.budget_col != ""
        assert col_map.prior_year_col != ""

    def test_skips_subtotal_rows(self):
        """小计/合计行应被跳过。"""
        data = {
            "科目名称": ["营业收入", "小计", "营业成本"],
            "本期金额": [500, 800, 280],
        }
        import tempfile, os
        df = pd.DataFrame(data)
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
        df.to_excel(tmp.name, index=False)
        tmp.close()
        try:
            rows, _, _ = parse_file(tmp.name)
            names = [r.sub_name for r in rows]
            assert "小计" not in names, f"小计 should be skipped, got {names}"
            assert len(rows) == 2
        finally:
            try:
                os.unlink(tmp.name)
            except PermissionError:
                pass

    def test_get_preview(self, mock_excel):
        _, _, df = parse_file(mock_excel)
        preview = get_preview(df, n=5)
        assert isinstance(preview, list)
        assert len(preview) <= 5

    def test_get_summary(self, mock_excel):
        rows, col_map, _ = parse_file(mock_excel)
        summary = get_summary(rows, col_map)
        assert summary["total_rows"] == 13
        assert summary["has_budget"] is True
        assert summary["has_prior_year"] is True


class TestCategoryInheritance:
    """分类行继承逻辑。"""
    def test_category_passed_to_sub_rows(self):
        data = {
            "科目名称": ["销售费用", "广告费", "差旅费"],
            "本期金额": [None, 35, 8],
        }
        import tempfile, os
        df = pd.DataFrame(data)
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
        df.to_excel(tmp.name, index=False)
        tmp.close()
        try:
            rows, _, _ = parse_file(tmp.name)
            # 第一行"销售费用"可能被识别为分类行（数值列为空）
            # 后续行的 category 应继承
            non_cat = [r for r in rows if r.sub_name != "销售费用"]
            assert len(non_cat) >= 1
            for r in non_cat:
                assert r.category != "", f"{r.sub_name} should have category"
        finally:
            try:
                os.unlink(tmp.name)
            except PermissionError:
                pass
