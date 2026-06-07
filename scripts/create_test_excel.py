"""从华韩股份 2024 年报生成测试用 Excel 利润表。"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

wb = Workbook()
ws = wb.active
ws.title = '利润表'

# ===== 通用样式 =====
header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
header_font = Font(bold=True, color='FFFFFF', size=10)
section_fill = PatternFill(start_color='D9E2F3', end_color='D9E2F3', fill_type='solid')
section_font = Font(bold=True, size=10)
bold_font = Font(bold=True, size=10)
normal_font = Font(size=10)
thin_border = Border(
    left=Side(style='thin'), right=Side(style='thin'),
    top=Side(style='thin'), bottom=Side(style='thin'),
)

def write_header_row(ws, row, cols):
    for c, h in enumerate(cols, 1):
        cell = ws.cell(row=row, column=c, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center')
        cell.border = thin_border

def write_data_row(ws, row, name, note, curr, prior, is_section=False, is_total=False):
    c1 = ws.cell(row=row, column=1, value=name)
    c2 = ws.cell(row=row, column=2, value=note)
    c3 = ws.cell(row=row, column=3, value=curr)
    c4 = ws.cell(row=row, column=4, value=prior)
    font = bold_font if is_total else (section_font if is_section else normal_font)
    for c in [c1, c2, c3, c4]:
        c.font = font
        c.border = thin_border
        c.alignment = Alignment(horizontal='right' if c.column >= 3 else 'left')
    if is_section:
        for c in [c1, c2, c3, c4]:
            c.fill = section_fill
    if curr is not None:
        c3.number_format = '#,##0.00'
    if prior is not None:
        c4.number_format = '#,##0.00'

def write_section_title(ws, row, title):
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
    ws.cell(row=row, column=1, value=title).font = Font(bold=True, size=11)

# ===== 报表头 =====
ws.merge_cells('A1:D1')
c = ws.cell(row=1, column=1, value='华韩医疗科学技术股份有限公司')
c.font = Font(bold=True, size=14); c.alignment = Alignment(horizontal='center')

ws.merge_cells('A2:D2')
c = ws.cell(row=2, column=1, value='合并利润表')
c.font = Font(bold=True, size=12); c.alignment = Alignment(horizontal='center')

ws.merge_cells('A3:D3')
c = ws.cell(row=3, column=1, value='2024年度')
c.alignment = Alignment(horizontal='center')

ws.merge_cells('A4:D4')
c = ws.cell(row=4, column=1, value='单位：人民币元')
c.alignment = Alignment(horizontal='right')

# ===== 利润表主体 =====
row = 6
write_header_row(ws, row, ['项  目', '附注', '本期金额', '上期金额'])
row = 7

pl_data = [
    ('一、营业总收入', '', None, None, True),
    ('  其中：营业收入', '六、29', 1059094927.08, 1094725482.95, False),
    ('二、营业总成本', '', None, None, True),
    ('  其中：营业成本', '六、29', 617072389.69, 614569682.85, False),
    ('      税金及附加', '', None, None, False),
    ('      销售费用', '六、31', 182046069.37, 194235997.80, False),
    ('      管理费用', '六、32', 135075803.01, 131765498.81, False),
    ('      研发费用', '六、33', 17802009.47, 14680982.31, False),
    ('      财务费用', '六、34', 9481296.43, 10702281.75, False),
    ('      其中：利息支出', '', 9464273.20, 10001671.14, False),
    ('            利息收入', '', -3122720.44, -1313172.31, False),
    ('            手续费', '', 3139743.67, 2013782.92, False),
    ('三、其他经营收益', '', None, None, True),
    ('  信用减值损失', '', -859410.82, -1577197.85, False),
    ('  其他收益', '', 709734.07, 3178860.35, False),
    ('  投资收益', '', 7963656.92, 8820199.90, False),
    ('  公允价值变动收益', '', -656435.36, 397838.87, False),
    ('  资产处置收益', '', 571020.57, 145544.15, False),
    ('四、营业利润', '', 84669010.00, 139207049.57, True),
    ('  加：营业外收入', '', 292726.04, 926162.22, False),
    ('  减：营业外支出', '', 7384227.79, 4783674.70, False),
    ('五、利润总额', '', None, None, True),
    ('  减：所得税费用', '', 38540423.84, 37917454.54, False),
    ('六、净利润', '', 39037084.41, 97432082.55, True),
]

for name, note, curr, prior, is_sect in pl_data:
    write_data_row(ws, row, name, note, curr, prior, is_section=is_sect)
    row += 1

# ===== 销售费用明细 =====
row += 2
write_section_title(ws, row, '销售费用明细（附注六、31）')
row += 1
write_header_row(ws, row, ['项  目', '', '本年发生额', '上年发生额'])
row += 1

selling = [
    ('职工薪酬', 54048970.74, 46902948.50),
    ('办公费及差旅费', 812334.72, 913943.65),
    ('业务招待费', 1009604.44, 1764382.02),
    ('房租费', 324403.16, 382252.36),
    ('广告及业务宣传费', 115115116.64, 133876069.95),
    ('折旧与摊销', 8312686.89, 7688715.82),
    ('其他', 2422952.78, 2707685.50),
    ('合  计', 182046069.37, 194235997.80),
]
for name, curr, prior in selling:
    is_total = '合' in name
    write_data_row(ws, row, name, '', curr, prior, is_total=is_total)
    row += 1

# ===== 管理费用明细 =====
row += 2
write_section_title(ws, row, '管理费用明细（附注六、32）')
row += 1
write_header_row(ws, row, ['项  目', '', '本年发生额', '上年发生额'])
row += 1

admin = [
    ('职工薪酬', 83231145.52, 73489542.94),
    ('办公费及差旅费', 9560446.75, 11046648.15),
    ('业务招待费', 5007918.70, 7108766.56),
    ('房租费', 413057.94, 435976.48),
    ('服务费', 2265836.35, 4058080.57),
    ('中介机构费', 917939.62, 1688735.85),
    ('折旧与摊销', 18408387.60, 16750453.58),
    ('交通费用', 2344178.55, 3673684.17),
    ('维修费', 2208472.53, 2840905.81),
    ('水电及物业管理费', 2855689.67, 2615851.43),
    ('其他', 7862729.78, 8056853.27),
    ('合  计', 135075803.01, 131765498.81),
]
for name, curr, prior in admin:
    is_total = '合' in name
    write_data_row(ws, row, name, '', curr, prior, is_total=is_total)
    row += 1

# ===== 财务费用明细 =====
row += 2
write_section_title(ws, row, '财务费用明细（附注六、34）')
row += 1
write_header_row(ws, row, ['项  目', '', '本年发生额', '上年发生额'])
row += 1

finance = [
    ('利息支出', 9464273.20, 10001671.14),
    ('其中：租赁负债利息', 0, 0),
    ('减：利息收入', 3122720.44, 1313172.31),
    ('手续费', 3139743.67, 2013782.92),
    ('合  计', 9481296.43, 10702281.75),
]
for name, curr, prior in finance:
    is_total = '合' in name
    write_data_row(ws, row, name, '', curr, prior, is_total=is_total)
    row += 1

# 列宽
ws.column_dimensions['A'].width = 28
ws.column_dimensions['B'].width = 10
ws.column_dimensions['C'].width = 22
ws.column_dimensions['D'].width = 22

path = 'E:/report-analysis-agent/data/test_华韩2024_利润表.xlsx'
wb.save(path)
print(f'Created: {path}')
print('Company: 华韩股份 (430335) | Period: 2024')
print(f'Revenue: 1,059,094,927.08 | Net Profit: 39,037,084.41')
