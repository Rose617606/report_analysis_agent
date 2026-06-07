"""验证模拟数据的映射完整度。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8')

from parser import parse_file
from mapping import map_accounts, get_unrecognized_suggestions
from calculator import calculate

path = 'E:/report-analysis-agent/data/财务报表_模拟单院_202406.xlsx'
rows, col_map, raw_df = parse_file(path)

print('=== 解析 ===')
print(f'列映射: actual={col_map.actual_col}, budget={col_map.budget_col}, prior_year={col_map.prior_year_col}')
print(f'行数: {len(rows)}')
print()

result = map_accounts(rows)
print('=== 映射结果 ===')
print(f'已识别: {result.recognized_count} / {result.total_accounts} ({result.recognized_count/result.total_accounts*100:.0f}%)')
print(f'未识别: {len(result.unrecognized)}')
print()

if result.unrecognized:
    print('--- 未识别科目 ---')
    for ma in result.unrecognized:
        name = ma.raw.sub_name.strip()
        cat = ma.raw.category
        vals = {k: round(v, 2) for k, v in ma.raw.values.items() if v is not None}
        print(f'  {name:20s} ({cat:12s}) {vals}')
    print()
    suggestions = get_unrecognized_suggestions(result.unrecognized)
    for sug in suggestions:
        print(f'  {sug["raw_name"]:20s} Top-3:')
        for m in sug['top_matches'][:3]:
            print(f'    -> {m["management_code"]:25s} {m["management_name"]} ({m["score"]:.0%})')
else:
    print('✅ 100% 映射率！所有科目已识别。')

# 快速计算
print()
print('=== 计算验证 ===')
metrics = calculate(result, col_map)
print(f'营业收入:  ¥{metrics.revenue.value:,.0f}')
print(f'毛利率:    {metrics.gross_margin.value:.1f}%')
print(f'净利率:    {metrics.net_margin.value:.1f}%')
print(f'广告费占比: {metrics.advertising_ratio.value:.1f}%')
print(f'薪酬占比:   {metrics.salary_ratio.value:.1f}%')
print(f'预收款余额: ¥{metrics.prepaid_balance.value:,.0f}')
if metrics.revenue_yoy.value:
    print(f'收入同比:   {metrics.revenue_yoy.value:+.1f}%')
if metrics.safety_margin.value:
    print(f'安全边际:   {metrics.safety_margin.value:.1f}%')
if metrics.ad_marginal_output.value:
    print(f'广告边际产出: {metrics.ad_marginal_output.value:.1f}倍')
if metrics.budget_revenue_rate.value:
    print(f'预算达成率:  {metrics.budget_revenue_rate.value:.1f}%')
