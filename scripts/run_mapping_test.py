"""双轨验证脚本 — 读取测试 Excel，跑映射+计算，输出比对清单。"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')
import pandas as pd
from pathlib import Path
from parser import _detect_header_row, _apply_header, _detect_columns, _parse_rows
from mapping import map_accounts, get_unrecognized_suggestions
from calculator import calculate
from models import MappingResult, ColumnMapping

def parse_sheet(df: pd.DataFrame, sheet_name: str):
    """仿照 parse_file，但接受已读 DataFrame。"""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    header_idx = _detect_header_row(df)
    df = _apply_header(df, header_idx)
    col_map = _detect_columns(df)
    rows = _parse_rows(df, col_map)
    return rows, col_map

# === 读取并逐个 sheet 解析 ===
path = 'E:/report-analysis-agent/data/test_华韩2024_parsable.xlsx'
xl = pd.read_excel(path, sheet_name=None, header=None, dtype=str)

all_rows = []
for sheet_name, df in xl.items():
    rows, col_map = parse_sheet(df, sheet_name)
    print(f'[{sheet_name}] parsed {len(rows)} rows, actual_col={col_map.actual_col}, prior_col={col_map.prior_year_col}')
    all_rows.extend(rows)

print(f'\n=== 合计 {len(all_rows)} 行 ===\n')

# === 映射 ===
result = map_accounts(all_rows)

print(f'已识别: {result.recognized_count} / {result.total_accounts}')
print(f'未识别: {len(result.unrecognized)}\n')

# ===== 详细映射结果 =====
print('=' * 90)
print(f'{"匹配方式":8s} {"原始科目":22s} {"原始大类":12s} {"管理编码":22s} {"管理名称":20s} {"金额(本期)":>16s}')
print('=' * 90)

for ma in result.mapped:
    m = ma.mapping
    name = ma.raw.sub_name.strip()
    cat = ma.raw.category
    actual = ma.raw.values.get('actual') or 0
    print(f'{ma.match_method.value:8s} {name:22s} {cat:12s} {m.management_code:22s} {m.management_name:20s} {actual:>16,.2f}')

print()
print('=' * 90)
print('未识别科目:')
print('=' * 90)

for ma in result.unrecognized:
    name = ma.raw.sub_name.strip()
    cat = ma.raw.category
    vals = {k: round(v, 2) for k, v in ma.raw.values.items() if v is not None and v != 0}
    print(f'  {name:22s} ({cat:12s}) values={vals}')

# ===== LLM 建议（可选） =====
print()
print('=' * 90)
print('未识别科目的 Top-3 相似匹配 (供手动确认参考):')
print('=' * 90)
suggestions = get_unrecognized_suggestions(result.unrecognized)
for sug in suggestions:
    print(f'  {sug["raw_name"]:22s} 候选:')
    for m in sug['top_matches'][:3]:
        print(f'    -> {m["management_code"]:22s} {m["management_name"]} (score={m["score"]:.2f})')
