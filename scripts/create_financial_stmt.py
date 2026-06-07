"""生成模拟单体医院标准财务报表（财务报表格式 → 待映射为管理报表）。"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

wb = Workbook()
ws = wb.active
ws.title = '财务报表'

# ===== 样式 =====
hdr_fill = PatternFill(start_color='1F4E79', end_color='1F4E79', fill_type='solid')
hdr_font = Font(bold=True, color='FFFFFF', size=10)
section_fill = PatternFill(start_color='D6E4F0', end_color='D6E4F0', fill_type='solid')
section_font = Font(bold=True, size=10, color='1F4E79')
bold_font = Font(bold=True, size=10)
normal_font = Font(size=10)
thin_border = Border(
    left=Side(style='thin'), right=Side(style='thin'),
    top=Side(style='thin'), bottom=Side(style='thin'),
)
right_align = Alignment(horizontal='right', vertical='center')
left_align = Alignment(horizontal='left', vertical='center')
center_align = Alignment(horizontal='center', vertical='center')

def merge_and_set(ws, row, c1, c2, value, font, align=center_align):
    ws.merge_cells(start_row=row, start_column=c1, end_row=row, end_column=c2)
    c = ws.cell(row=row, column=c1, value=value)
    c.font = font; c.alignment = align

def write_hdr(ws, row, cols):
    for c, h in enumerate(cols, 1):
        cell = ws.cell(row=row, column=c, value=h)
        cell.font = hdr_font; cell.fill = hdr_fill
        cell.alignment = center_align; cell.border = thin_border

def write_row(ws, row, name, note, actual, budget, prior, remark='',
              is_section=False, is_total=False):
    vals = [name, note, actual, budget, prior, remark]
    font = bold_font if is_total else (section_font if is_section else normal_font)
    for c, v in enumerate(vals, 1):
        cell = ws.cell(row=row, column=c, value=v)
        cell.font = font; cell.border = thin_border
        cell.alignment = right_align if c >= 3 else left_align
        if is_section:
            cell.fill = section_fill
    for c in (3, 4, 5):
        cell = ws.cell(row=row, column=c)
        if cell.value is not None:
            cell.number_format = '#,##0'

def blank(ws, row):
    for c in range(1, 7):
        ws.cell(row=row, column=c).border = Border()

# ===== 表头 =====
row = 1
merge_and_set(ws, row, 1, 6, '美悦医疗美容医院有限公司', Font(bold=True, size=14))
row = 2
merge_and_set(ws, row, 1, 6, '利润表', Font(bold=True, size=12))
row = 3
merge_and_set(ws, row, 1, 6, '2024年6月', Font(size=10))
row = 4
merge_and_set(ws, row, 1, 6, '单位：人民币元', Font(size=9), Alignment(horizontal='right'))
row = 6
write_hdr(ws, row, ['项    目', '附注', '本期金额', '本月预算数', '上年同期数', '备注'])
row = 7

# ===== 利润表主体 =====
pl_items = [
    # (名称, 附注, actual, budget, prior, remark, is_section)
    ('一、营业收入', '', None, None, None, '', True),
    ('  营业收入', '五、1', 18_500_000, 18_000_000, 17_200_000, '医疗服务收入', False),
    ('  其他业务收入', '', 50_000, 45_000, 55_000, '设备租赁等', False),
    ('二、营业成本', '', None, None, None, '', True),
    ('  营业成本', '五、2', 10_300_000, 10_150_000, 9_650_000, '明细见附表零', False),
    ('  税金及附加', '五、3', 120_000, 115_000, 110_000, '城建税/教育费附加', False),
    ('三、期间费用', '', None, None, None, '', True),
    ('  销售费用', '五、4', 3_660_000, 3_670_000, 3_460_000, '明细见附表一', False),
    ('  管理费用', '五、5', 2_500_000, 2_483_000, 2_395_000, '明细见附表二', False),
    ('  财务费用', '五、6', 160_000, 165_000, 170_000, '明细见附表三', False),
    ('四、营业利润', '', 1_760_000, 1_347_000, 1_810_000, '', True),
    ('  加：营业外收入', '', 0, 0, 0, '', False),
    ('  减：营业外支出', '', 0, 0, 0, '', False),
    ('五、利润总额', '', 1_760_000, 1_347_000, 1_810_000, '', True),
    ('  减：所得税费用', '', 0, 0, 0, '小微企业免税', False),
    ('六、净利润', '', 1_760_000, 1_347_000, 1_700_000, '', True),
]

for item in pl_items:
    write_row(ws, row, *item)
    row += 1

blank(ws, row); row += 1

# ===== 附表零：营业成本明细 =====
write_row(ws, row, '附表零：营业成本明细', '', None, None, None, '（五、2 明细）', is_section=True)
row += 1
write_hdr(ws, row, ['项    目', '行次', '本期金额', '本月预算数', '上年同期数', '备注'])
row += 1

cost_items = [
    ('医护薪酬', '1', 2_800_000, 2_750_000, 2_600_000, '医生+护士薪酬', False),
    ('医疗耗材', '2', 1_200_000, 1_150_000, 1_100_000, '填充剂/线材/假体等', False),
    ('药品', '3', 800_000, 780_000, 750_000, '麻醉/抗生素等', False),
    ('材料成本', '4', 5_500_000, 5_470_000, 5_200_000, '材料/器械/折旧摊销等', False),
    ('合  计', '', 10_300_000, 10_150_000, 9_650_000, '', False, True),
]
for item in cost_items:
    write_row(ws, row, *item)
    row += 1

blank(ws, row); row += 1

# ===== 附表一：销售费用明细 =====
write_row(ws, row, '附表一：销售费用明细', '', None, None, None, '（五、4 明细）', is_section=True)
row += 1
write_hdr(ws, row, ['项    目', '行次', '本期金额', '本月预算数', '上年同期数', '备注'])
row += 1

selling = [
    ('销售人员薪酬', '1', 600_000, 580_000, 550_000, '含咨询师底薪', False),
    ('销售提成', '2', 450_000, 430_000, 410_000, '成交提成', False),
    ('广告费', '3', 1_200_000, 1_300_000, 1_100_000, '线上投放+SEO', False),
    ('业务宣传费', '4', 300_000, 280_000, 320_000, '线下活动+展会', False),
    ('推广费', '5', 200_000, 220_000, 180_000, '异业合作推广', False),
    ('平台服务费', '6', 250_000, 240_000, 230_000, '新氧/美团/大众点评', False),
    ('渠道佣金', '7', 180_000, 170_000, 190_000, '转介绍返佣', False),
    ('销售服务费', '8', 100_000, 95_000, 90_000, '第三方客服外包', False),
    ('差旅费', '9', 80_000, 75_000, 85_000, '', False),
    ('业务招待费', '10', 120_000, 110_000, 130_000, '', False),
    ('折旧费', '11', 50_000, 50_000, 48_000, '', False),
    ('其他', '12', 130_000, 120_000, 127_000, '', False),
    ('合  计', '', 3_660_000, 3_670_000, 3_460_000, '', False, True),
]
for item in selling:
    write_row(ws, row, *item)
    row += 1

blank(ws, row); row += 1

# ===== 附表二：管理费用明细 =====
write_row(ws, row, '附表二：管理费用明细', '', None, None, None, '（五、5 明细）', is_section=True)
row += 1
write_hdr(ws, row, ['项    目', '行次', '本期金额', '本月预算数', '上年同期数', '备注'])
row += 1

admin = [
    ('管理人员薪酬', '1', 1_000_000, 980_000, 950_000, '行政/财务/人事', False),
    ('办公费', '2', 200_000, 190_000, 210_000, '文具/快递/打印', False),
    ('租金', '3', 600_000, 600_000, 580_000, '医疗用房租赁', False),
    ('物业费', '4', 100_000, 100_000, 100_000, '', False),
    ('咨询费', '5', 80_000, 75_000, 70_000, '法务/财税顾问', False),
    ('中介费', '6', 50_000, 48_000, 55_000, '审计/评估', False),
    ('水电费', '7', 120_000, 115_000, 125_000, '', False),
    ('摊销', '8', 150_000, 150_000, 145_000, '装修/无形资产摊销', False),
    ('差旅费', '9', 50_000, 55_000, 55_000, '', False),
    ('业务招待费', '10', 50_000, 55_000, 60_000, '', False),
    ('折旧费', '11', 50_000, 50_000, 50_000, '', False),
    ('其他', '12', 50_000, 45_000, 45_000, '', False),
    ('合  计', '', 2_500_000, 2_483_000, 2_395_000, '', False, True),
]
for item in admin:
    write_row(ws, row, *item)
    row += 1

blank(ws, row); row += 1

# ===== 附表三：财务费用明细 =====
write_row(ws, row, '附表三：财务费用明细', '', None, None, None, '（五、6 明细）', is_section=True)
row += 1
write_hdr(ws, row, ['项    目', '行次', '本期金额', '本月预算数', '上年同期数', '备注'])
row += 1

finance = [
    ('利息支出', '1', 150_000, 155_000, 160_000, '经营贷利息', False),
    ('利息收入', '2', -20_000, -18_000, -25_000, '银行存款利息', False),
    ('手续费', '3', 30_000, 28_000, 35_000, 'POS/网银手续费', False),
    ('合  计', '', 160_000, 165_000, 170_000, '', False, True),
]
for item in finance:
    write_row(ws, row, *item)
    row += 1

blank(ws, row); row += 1

# ===== 资产负债表相关 =====
write_row(ws, row, '资产负债表相关科目', '', None, None, None, '', is_section=True)
row += 1
write_hdr(ws, row, ['项    目', '行次', '期末余额', '', '期初余额', '备注'])
row += 1

bs = [
    ('预收款项', '1', 55_000_000, None, 48_000_000, '客户充值余额', False),
]
for item in bs:
    write_row(ws, row, *item)
    # 预收款项的预算列和同期列位置不同（期末vs期初），特殊处理
    row += 1

blank(ws, row); row += 1

# ===== 底部标注 =====
merge_and_set(ws, row, 1, 6,
    '⚠ 本报表数据基于医美行业上市公司公开年报（华韩/朗姿/瑞丽 2022-2024）等比推算，'
    '非任何具体机构的真实经营数据，仅供 Demo 演示。',
    Font(size=8, italic=True, color='888888'),
    Alignment(horizontal='left', vertical='center', wrap_text=True))
ws.row_dimensions[row].height = 30

# ===== 列宽 =====
for c, w in {1: 24, 2: 8, 3: 18, 4: 18, 5: 18, 6: 28}.items():
    ws.column_dimensions[get_column_letter(c)].width = w

ws.freeze_panes = 'A7'

path = 'E:/report-analysis-agent/data/财务报表_模拟单院_202406.xlsx'
wb.save(path)
print(f'Created: {path}')

# 摘要
print('\n=== 财务报表摘要 ===')
print(f'营业收入:    18,500,000')
print(f'营业成本:    10,300,000')
print(f'销售费用:     3,660,000 (附表一 12项)')
print(f'管理费用:     2,500,000 (附表二 12项)')
print(f'财务费用:       160,000 (附表三  3项)')
print(f'净利润:       1,760,000')
print(f'预收款项:    55,000,000')
print(f'\n科目总数: ~35 行 (含合计行，parser会跳过合计)')
