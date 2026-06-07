"""生成单体医院模拟管理报表 Excel。"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

wb = Workbook()
ws = wb.active
ws.title = '月度管理报表'

# ===== 样式 =====
hdr_fill = PatternFill(start_color='1F4E79', end_color='1F4E79', fill_type='solid')
hdr_font = Font(bold=True, color='FFFFFF', size=10)
cat_fill = PatternFill(start_color='D6E4F0', end_color='D6E4F0', fill_type='solid')
cat_font = Font(bold=True, size=10, color='1F4E79')
total_font = Font(bold=True, size=10)
normal_font = Font(size=10)
title_font = Font(bold=True, size=14)
subtitle_font = Font(bold=True, size=11)
thin_border = Border(
    left=Side(style='thin'), right=Side(style='thin'),
    top=Side(style='thin'), bottom=Side(style='thin'),
)
right_align = Alignment(horizontal='right', vertical='center')
left_align = Alignment(horizontal='left', vertical='center')
center_align = Alignment(horizontal='center', vertical='center')

# ===== 表头 =====
def merge_and_set(ws, row, col_start, col_end, value, font, alignment=center_align):
    ws.merge_cells(start_row=row, start_column=col_start, end_row=row, end_column=col_end)
    cell = ws.cell(row=row, column=col_start, value=value)
    cell.font = font
    cell.alignment = alignment

row = 1
merge_and_set(ws, row, 1, 6, '美悦医疗美容医院', title_font)
row = 2
merge_and_set(ws, row, 1, 6, '月度管理报表', subtitle_font)
row = 3
merge_and_set(ws, row, 1, 6, '2024年6月', Font(size=10))
row = 4
merge_and_set(ws, row, 1, 6, '单位：人民币元', Font(size=9), Alignment(horizontal='right'))

# ===== 列头 =====
row = 6
col_headers = ['项目', '本期实际数', '本月预算数', '上年同期数']
# Add two extra info columns
col_headers_full = ['项目', '行次', '本期实际数', '本月预算数', '上年同期数', '备注']
for c, h in enumerate(col_headers_full, 1):
    cell = ws.cell(row=row, column=c, value=h)
    cell.font = hdr_font
    cell.fill = hdr_fill
    cell.alignment = center_align
    cell.border = thin_border

# ===== 辅助函数 =====
def write_row(ws, row, name, note, actual, budget, prior, remark='', is_category=False):
    """写入一行数据。is_category=True 表示大类标题行。"""
    values = [name, note, actual, budget, prior, remark]
    font = cat_font if is_category else normal_font
    for c, val in enumerate(values, 1):
        cell = ws.cell(row=row, column=c, value=val)
        cell.font = font
        cell.border = thin_border
        if c >= 3:
            cell.alignment = right_align
        else:
            cell.alignment = left_align
        if is_category:
            cell.fill = cat_fill
    # 数值格式
    for c in [3, 4, 5]:
        cell = ws.cell(row=row, column=c)
        if cell.value is not None:
            cell.number_format = '#,##0'

def write_empty(ws, row):
    """空行（分隔用）。"""
    for c in range(1, 7):
        ws.cell(row=row, column=c).border = Border()

# ===== 利润表数据 =====
row = 7

# -- 营业收入 --
write_row(ws, row, '营业收入', '', None, None, None, '', is_category=True); row += 1
write_row(ws, row, '营业收入', '1', 18500000, 18000000, 17200000, '含整形/皮肤/注射/牙科')
row += 1; write_empty(ws, row); row += 1

# -- 营业成本 --
write_row(ws, row, '营业成本', '', None, None, None, '', is_category=True); row += 1
write_row(ws, row, '营业成本', '2', 5500000, 5400000, 5200000, '')
row += 1
write_row(ws, row, '医护薪酬', '3', 2800000, 2750000, 2600000, '含医生+护士')
row += 1
write_row(ws, row, '医疗耗材', '4', 1200000, 1150000, 1100000, '含填充剂/线材/假体')
row += 1
write_row(ws, row, '药品', '5', 800000, 780000, 750000, '含麻醉/抗生素')
row += 1; write_empty(ws, row); row += 1

# -- 销售费用 --
write_row(ws, row, '销售费用', '', None, None, None, '', is_category=True); row += 1
write_row(ws, row, '广告费', '6', 1200000, 1300000, 1100000, '线上投放+SEO')
row += 1
write_row(ws, row, '业务宣传费', '7', 300000, 280000, 320000, '线下活动+展会')
row += 1
write_row(ws, row, '推广费', '8', 200000, 220000, 180000, '异业合作')
row += 1
write_row(ws, row, '销售人员薪酬', '9', 600000, 580000, 550000, '咨询师底薪')
row += 1
write_row(ws, row, '销售提成', '10', 450000, 430000, 410000, '成交提成')
row += 1
write_row(ws, row, '平台服务费', '11', 250000, 240000, 230000, '新氧/美团扣点')
row += 1
write_row(ws, row, '渠道佣金', '12', 180000, 170000, 190000, '转介绍返佣')
row += 1
write_row(ws, row, '销售服务费', '13', 100000, 95000, 90000, '第三方客服外包')
row += 1
write_row(ws, row, '差旅费', '14', 80000, 75000, 85000, '销售出差')
row += 1
write_row(ws, row, '业务招待费', '15', 120000, 110000, 130000, '客户接待')
row += 1
write_row(ws, row, '折旧费', '16', 50000, 50000, 48000, '销售设备折旧')
row += 1
write_row(ws, row, '装修费', '17', 30000, 30000, 35000, '咨询室翻新摊销')
row += 1; write_empty(ws, row); row += 1

# -- 管理费用 --
write_row(ws, row, '管理费用', '', None, None, None, '', is_category=True); row += 1
write_row(ws, row, '管理人员薪酬', '18', 1000000, 980000, 950000, '行政/财务/人事')
row += 1
write_row(ws, row, '办公费', '19', 200000, 190000, 210000, '文具/快递/打印')
row += 1
write_row(ws, row, '租金', '20', 600000, 600000, 580000, '物业租赁')
row += 1
write_row(ws, row, '物业费', '21', 100000, 100000, 100000, '')
row += 1
write_row(ws, row, '咨询费', '22', 80000, 75000, 70000, '法务/财务顾问')
row += 1
write_row(ws, row, '中介费', '23', 50000, 48000, 55000, '审计/评估')
row += 1
write_row(ws, row, '水电费', '24', 120000, 115000, 125000, '')
row += 1
write_row(ws, row, '摊销', '25', 150000, 150000, 145000, '长期待摊/无形资产')
row += 1; write_empty(ws, row); row += 1

# -- 财务费用 --
write_row(ws, row, '财务费用', '', None, None, None, '', is_category=True); row += 1
write_row(ws, row, '利息费用', '26', 150000, 155000, 160000, '经营贷利息')
row += 1
write_row(ws, row, '利息收入', '27', -20000, -18000, -25000, '银行存款利息')
row += 1
write_row(ws, row, '手续费', '28', 30000, 28000, 35000, 'POS/银联手续费')
row += 1; write_empty(ws, row); row += 1

# -- 税金 --
write_row(ws, row, '税金', '', None, None, None, '', is_category=True); row += 1
write_row(ws, row, '税金及附加', '29', 120000, 115000, 110000, '城建税/教育费附加')
row += 1; write_empty(ws, row); row += 1

# -- 其他 --
write_row(ws, row, '其他损益', '', None, None, None, '', is_category=True); row += 1
write_row(ws, row, '其他业务收入', '30', 50000, 45000, 55000, '设备租赁等')
row += 1; write_empty(ws, row); row += 1

# -- 预收款（资产负债科目） --
write_row(ws, row, '预收款项', '', None, None, None, '', is_category=True); row += 1
write_row(ws, row, '预收款项', '31', 55000000, None, 48000000, '充值余额')
row += 1; write_empty(ws, row); row += 1

# -- 科室收入明细 --
write_row(ws, row, '科室收入明细（参考）', '', None, None, None, '', is_category=True); row += 1
dept_data = [
    ('整形外科收入', 'D1', 8000000, 7800000, 7500000, '眼/鼻/胸/吸脂'),
    ('皮肤科收入', 'D2', 5500000, 5300000, 5000000, '光电/激光/祛斑'),
    ('注射科收入', 'D3', 3500000, 3400000, 3300000, '肉毒素/玻尿酸'),
    ('牙科收入', 'D4', 1500000, 1500000, 1400000, '正畸/种植/美白'),
]
for name, note, actual, budget, prior, remark in dept_data:
    write_row(ws, row, name, note, actual, budget, prior, remark)
    row += 1

# ===== 列宽 =====
col_widths = {1: 22, 2: 6, 3: 18, 4: 18, 5: 18, 6: 24}
for c, w in col_widths.items():
    ws.column_dimensions[get_column_letter(c)].width = w

# ===== 冻结 & 打印 =====
ws.freeze_panes = 'A7'
ws.sheet_properties.pageSetUpPr = None

# ===== 底部标注 =====
row += 2
merge_and_set(ws, row, 1, 6,
    '⚠️ 本表数据基于医美行业上市公司公开年报（华韩/朗姿/瑞丽 2022-2024）等比推算，'
    '非任何具体机构的真实经营数据，仅供 Demo 功能演示。',
    Font(size=8, italic=True, color='888888'),
    Alignment(horizontal='left', vertical='center', wrap_text=True))
ws.row_dimensions[row].height = 30

# ===== 保存 =====
path = 'E:/report-analysis-agent/data/mock_单院管理报表_202406.xlsx'
wb.save(path)
print(f'Created: {path}')

# 汇总
print()
print('=== 模拟数据摘要 ===')
print(f'营业收入:        ¥18,500,000')
total_cost = 5500000 + 2800000 + 1200000 + 800000
total_selling = 1200000 + 300000 + 200000 + 600000 + 450000 + 250000 + 180000 + 100000 + 80000 + 120000 + 50000 + 30000
total_admin = 1000000 + 200000 + 600000 + 100000 + 80000 + 50000 + 120000 + 150000
total_finance = 150000 - 20000 + 30000
total_tax = 120000
total_other_income = 50000
net = 18500000 - total_cost - total_selling - total_admin - total_finance - total_tax + total_other_income
gross = 18500000 - total_cost
gm = gross / 18500000 * 100
nm = net / 18500000 * 100
ad_total = 1200000 + 300000 + 200000
salary_total = 2800000 + 600000 + 450000 + 1000000
print(f'营业成本:        ¥{total_cost:,}')
print(f'  毛利:          ¥{gross:,} ({gm:.1f}%)')
print(f'销售费用:        ¥{total_selling:,}')
print(f'  其中广告费:    ¥{ad_total:,} ({ad_total/18500000*100:.1f}%)')
print(f'管理费用:        ¥{total_admin:,}')
print(f'财务费用:        ¥{total_finance:,}')
print(f'净利润:          ¥{net:,} ({nm:.1f}%)')
print(f'薪酬总额:        ¥{salary_total:,} ({salary_total/18500000*100:.1f}%)')
print(f'预收款余额:      ¥55,000,000')
print(f'科目总数:        32 行数据')
