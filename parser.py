"""Excel/CSV 解析器 — 将上传文件转换为结构化的 RawAccountRow 和 ColumnMapping。"""
import pandas as pd
from pathlib import Path
from models import RawAccountRow, ColumnMapping


# ── 表头检测关键词 ──
HEADER_KEYWORDS = [
    "项目", "科目", "行次", "项 目", "科 目",
    "account", "item", "description",
]

# ── 列语义关键词 ──
COLUMN_KEYWORDS = {
    "actual": [
        "实际", "本期", "当月", "本月", "实际数", "本期金额", "实际发生额",
        "actual", "current",
    ],
    "budget": [
        "预算", "全年预算", "月度预算", "预算数", "预算金额",
        "budget", "plan",
    ],
    "prior_month": [
        "上月", "环比", "上月数", "上月金额",
        "prior month", "last month",
    ],
    "prior_year": [
        "同期", "上年", "去年同期", "同比", "上年同期", "上年数", "上年金额",
        "prior year", "last year", "yoy",
    ],
    "ytd": [
        "累计", "本年累计", "累计数", "累计金额",
        "ytd", "year to date", "cumulative",
    ],
    "prior_ytd": [
        "同期累计", "上年累计", "上年同期累计",
        "prior ytd", "prior cumulative",
    ],
}

# ── 小计/合计/空行标记 ──
SKIP_KEYWORDS = [
    "小计", "合计", "总计", "其中：", "其中:",
    "一、", "二、", "三、", "四、", "五、", "六、", "七、", "八、", "九、",
    "subtotal", "total", "sum",
]

# ── 科目名称清理映射 ──
NAME_CLEANUP = str.maketrans({
    "　": " ",   # 全角空格 → 半角
    "\t": " ",
    "\xa0": " ",  # 非断行空格
})


# ═══════════════════════════════════════════
# 公开 API
# ═══════════════════════════════════════════

def parse_file(file_path: str | Path) -> tuple[list[RawAccountRow], ColumnMapping, pd.DataFrame]:
    """解析上传的 Excel/CSV 文件。

    Returns:
        rows: 解析后的科目行列表
        col_map: 列语义映射
        raw_df: 原始 DataFrame（供预览用）
    """
    file_path = Path(file_path)

    if file_path.suffix.lower() in (".xlsx", ".xls"):
        df = _read_excel(file_path)
    else:
        df = _read_csv(file_path)

    # 清理列名
    df.columns = [str(c).strip() for c in df.columns]

    # 检测表头行 → 设列名 + 截断
    header_idx = _detect_header_row(df)
    df = _apply_header(df, header_idx)

    # 识别列语义
    col_map = _detect_columns(df)

    # 解析科目行
    rows = _parse_rows(df, col_map)

    return rows, col_map, df


# ═══════════════════════════════════════════
# 内部实现
# ═══════════════════════════════════════════

def _read_excel(path: Path) -> pd.DataFrame:
    """读取 Excel，处理 merged cells 和多个 sheet。"""
    xl = pd.ExcelFile(path)
    # 选第一个非空 sheet
    sheet = xl.sheet_names[0]
    for s in xl.sheet_names:
        df_test = xl.parse(s, header=None)
        if not df_test.empty:
            sheet = s
            break
    return xl.parse(sheet, header=None, dtype=str)


def _read_csv(path: Path) -> pd.DataFrame:
    """读取 CSV，尝试常见编码。"""
    for enc in ["utf-8", "gbk", "gb2312", "gb18030", "latin-1"]:
        try:
            return pd.read_csv(path, header=None, dtype=str, encoding=enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    raise ValueError(f"无法识别 CSV 编码: {path}")


def _detect_header_row(df: pd.DataFrame) -> int:
    """找到包含列名关键字的行作为表头。"""
    for idx in range(min(20, len(df))):
        # 去除空格后拼接（处理"项  目"等带空格表头）
        row_text = "".join(str(v).replace(" ", "") for v in df.iloc[idx] if pd.notna(v))
        if any(kw in row_text for kw in HEADER_KEYWORDS):
            return idx

    # 兜底：第一列首行非空即为表头
    for idx in range(min(5, len(df))):
        if pd.notna(df.iloc[idx, 0]) and str(df.iloc[idx, 0]).strip():
            return idx

    return 0


def _apply_header(df: pd.DataFrame, header_idx: int) -> pd.DataFrame:
    """将表头行设为首行，删除其以上的行。"""
    if header_idx > 0:
        df = df.iloc[header_idx:].reset_index(drop=True)
    # 第一行作为列名
    col_names = [str(v).strip() if pd.notna(v) else f"col_{i}"
                 for i, v in enumerate(df.iloc[0])]
    df = df.iloc[1:].reset_index(drop=True)
    df.columns = col_names

    # 解决 merged cells 导致的 Unnamed 列：递进继承
    new_cols = list(col_names)
    for i in range(1, len(new_cols)):
        if new_cols[i].startswith("Unnamed") or new_cols[i].startswith("col_"):
            new_cols[i] = new_cols[i - 1]
    df.columns = new_cols
    return df


# 角色优先级：累计类 > 同期类 > 预算 > 当月实际（字段名含多个关键词时选更具体的）
_ROLE_PRIORITY = ["prior_ytd", "ytd", "prior_year", "prior_month", "budget", "actual"]


def _detect_columns(df: pd.DataFrame) -> ColumnMapping:
    """从列名中识别各列的语义角色，按优先级避免贪婪误判。"""
    result = ColumnMapping()
    all_cols = [str(c).strip() for c in df.columns]

    for col in all_cols:
        col_lower = col.lower()
        # 收集所有匹配的角色
        matches = []
        for role, keywords in COLUMN_KEYWORDS.items():
            if any(kw in col for kw in keywords) or any(kw in col_lower for kw in keywords):
                matches.append(role)
        if matches:
            # 按优先级选最具体的（排最前的胜出）
            best = min(matches, key=lambda r: _ROLE_PRIORITY.index(r) if r in _ROLE_PRIORITY else 99)
            setattr(result, f"{best}_col", col)

    # 检测期间
    for col in all_cols:
        if any(kw in col for kw in ["年", "月", "period", "month"]):
            result.detected_period = col.strip()
            break

    # 未识别的列
    recognized = {getattr(result, f"{k}_col") for k in COLUMN_KEYWORDS}
    recognized.add(result.detected_period)
    result.unrecognized_cols = [c for c in all_cols if c not in recognized
                                and not c.startswith("col_")]

    return result


def _parse_rows(df: pd.DataFrame, col_map: ColumnMapping) -> list[RawAccountRow]:
    """将 DataFrame 逐行解析为 RawAccountRow 列表。"""
    rows: list[RawAccountRow] = []
    current_category = ""

    # 找到科目名所在的列（第一列非数字列）
    name_col = _find_name_column(df, col_map)

    for idx in range(len(df)):
        row = df.iloc[idx]
        name = str(row.iloc[name_col]).strip() if pd.notna(row.iloc[name_col]) else ""

        # 跳过空行
        if not name:
            continue

        # 去空格版本用于关键词匹配（处理"合  计""项  目"等）
        name_compact = name.replace(" ", "").replace("　", "")

        # 跳过合计/小计
        if any(kw in name_compact for kw in SKIP_KEYWORDS):
            continue

        # 跳过纯表头重复行
        if name_compact in ("项目", "科目"):
            continue

        # 判断是否为一级分类（名称相对短，且后续行归属于它）
        # 分类行特征：名为大类名，各数值列为空
        if _is_category_row(row, col_map):
            current_category = name
            continue

        # 提取数值 — 用标准化 key（actual/budget/prior_year…）
        values: dict[str, float | None] = {}
        num_cols = _get_numeric_columns_with_roles(df, col_map)
        for col_name, role_key in num_cols:
            val = row[col_name]
            values[role_key] = _clean_numeric(val)

        rows.append(RawAccountRow(
            row_index=idx,
            category=current_category,
            sub_name=name,
            values=values,
        ))

    return rows


def _find_name_column(df: pd.DataFrame, col_map: ColumnMapping) -> int:
    """返回科目名称列的位置索引（避免合并单元格导致的列名重复问题）。"""
    col_names = [str(c) for c in df.columns]
    # 优先选第一列
    if not any(kw in col_names[0].lower() for kw in
               ["实际", "预算", "actual", "budget", "金额", "amount", "本期"]):
        return 0
    # 如果第一列是数值列，找下一个非数值列
    for i, col in enumerate(col_names):
        if not any(kw in col.lower() for kw in ["实际", "预算", "actual", "budget", "金额", "amount"]):
            return i
    return 0


def _get_numeric_columns_with_roles(df: pd.DataFrame, col_map: ColumnMapping) -> list[tuple[str, str]]:
    """返回 (列名, 标准化角色key) 列表。

    标准化 key: actual / budget / prior_year / prior_month / ytd / prior_ytd
    """
    result = []
    for role in ("actual", "budget", "prior_year", "prior_month", "ytd", "prior_ytd"):
        col = getattr(col_map, f"{role}_col", "")
        if col and col in df.columns:
            result.append((col, role))
    # 如果都没识别出来，取除第一列外的所有列，标记为 actual
    if not result:
        for c in df.columns[1:]:
            if not str(c).startswith("col_"):
                result.append((str(c), "actual"))
    return result


def _is_category_row(row: pd.Series, col_map: ColumnMapping) -> bool:
    """判断该行是否为分类标题行（如"一、营业收入"）。"""
    # 分类行的数值列多为空
    num_cols = {getattr(col_map, f"{r}_col", "") for r in COLUMN_KEYWORDS}
    num_cols = {c for c in num_cols if c and c in row.index}
    if not num_cols:
        return False
    # 如果 80% 以上数值列为空 → 分类行
    null_count = sum(1 for c in num_cols if pd.isna(row[c]) or str(row[c]).strip() in ("", "-"))
    return null_count / len(num_cols) >= 0.8


def _clean_numeric(val) -> float | None:
    """将各种脏数据转换为 float 或 None。

    处理规则：
    - 百分比 "35%" → 0.35
    - 货币 "¥1,234.56" → 1234.56
    - 万元 "12.8万" / "12.8万元" → 128000（乘以 10,000）
    - 亿元 "1.5亿" / "1.5亿元" → 150000000（乘以 100,000,000）
    """
    if pd.isna(val):
        return None
    s = str(val).strip()
    s = s.replace(",", "").replace("，", "").replace(" ", "")
    # 特殊值
    if s in ("", "-", "--", "—", "#DIV/0!", "#VALUE!", "#N/A", "#REF!", "N/A", "null", "NULL"):
        return None

    # 检测量级后缀
    magnitude = 1.0
    if "亿" in s:
        magnitude = 100_000_000
        s = s.replace("亿", "")
    elif "万" in s:
        magnitude = 10_000
        s = s.replace("万", "")

    # 百分比 → 小数
    if s.endswith("%"):
        try:
            return float(s[:-1]) / 100
        except ValueError:
            return None
    # 清理货币符号
    for ch in ("¥", "$", "€", "元", " "):
        s = s.replace(ch, "")
    # 纯数字
    try:
        return float(s) * magnitude
    except ValueError:
        return None


# ═══════════════════════════════════════════
# 预览工具
# ═══════════════════════════════════════════

def get_preview(df: pd.DataFrame, n: int = 20) -> list[dict]:
    """取前 N 行转为 dict 列表，供 Streamlit 预览展示。"""
    preview_df = df.head(n).fillna("")
    return preview_df.to_dict(orient="records")


def get_summary(rows: list[RawAccountRow], col_map: ColumnMapping) -> dict:
    """生成解析摘要信息。"""
    return {
        "total_rows": len(rows),
        "has_budget": bool(col_map.budget_col),
        "has_prior_year": bool(col_map.prior_year_col),
        "detected_period": col_map.detected_period or "未识别",
        "categories": list(set(r.category for r in rows if r.category)),
        "sample": rows[:5],
    }
