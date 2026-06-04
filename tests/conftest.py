"""pytest fixtures — mock data shared across all test modules."""
import tempfile
import os
import pandas as pd
import pytest

MOCK_DATA = {
    "科目名称": [
        "营业收入", "营业成本", "广告费", "销售人员薪酬", "销售提成",
        "管理人员薪酬", "租金", "折旧费", "利息费用", "预收款项",
        "业务宣传费", "医护人员薪酬", "耗材",
    ],
    "本期实际金额(万元)": [
        500.0, 280.0, 35.0, 60.0, 25.0,
        40.0, 15.0, 8.0, 3.0, 120.0,
        20.0, 50.0, 30.0,
    ],
    "预算金额(万元)": [
        480.0, 270.0, 30.0, 55.0, 22.0,
        38.0, 15.0, 8.0, 3.0, 0.0,
        18.0, 48.0, 28.0,
    ],
    "同期金额(万元)": [
        450.0, 260.0, 28.0, 55.0, 20.0,
        38.0, 15.0, 8.0, 2.5, 100.0,
        15.0, 45.0, 25.0,
    ],
}

# Simple profitable mock data
MOCK_DATA_PROFITABLE = {
    "科目名称": [
        "营业收入", "营业成本", "广告费", "销售人员薪酬",
        "管理人员薪酬", "租金", "利息费用", "预收款项",
    ],
    "本期实际金额(万元)": [
        500.0, 250.0, 30.0, 55.0,
        35.0, 12.0, 2.0, 150.0,
    ],
    "预算金额(万元)": [
        480.0, 240.0, 28.0, 50.0,
        35.0, 12.0, 2.0, 0.0,
    ],
    "同期金额(万元)": [
        450.0, 240.0, 25.0, 50.0,
        33.0, 12.0, 1.8, 130.0,
    ],
}


@pytest.fixture
def mock_excel():
    """Create a temporary Excel file with mock data and return path."""
    df = pd.DataFrame(MOCK_DATA)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
    df.to_excel(tmp.name, index=False)
    tmp.close()
    yield tmp.name
    try:
        os.unlink(tmp.name)
    except PermissionError:
        pass


@pytest.fixture
def mock_excel_profitable():
    """Create a temporary Excel file with profitable mock data."""
    df = pd.DataFrame(MOCK_DATA_PROFITABLE)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
    df.to_excel(tmp.name, index=False)
    tmp.close()
    yield tmp.name
    try:
        os.unlink(tmp.name)
    except PermissionError:
        pass


@pytest.fixture
def mock_csv():
    """Create a temporary CSV file with mock data."""
    df = pd.DataFrame(MOCK_DATA)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
    df.to_csv(tmp.name, index=False, encoding="utf-8")
    tmp.close()
    yield tmp.name
    try:
        os.unlink(tmp.name)
    except PermissionError:
        pass
