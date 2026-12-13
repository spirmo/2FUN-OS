from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_LEFT
from reportlab.lib.units import mm
import os, math
from decimal import Decimal, getcontext, ROUND_HALF_UP

outdir = "/mnt/data"
docx_path = os.path.join(outdir, "2FUNC_Confidential_Base_Pricing_Reference_FA.docx")
pdf_path = os.path.join(outdir, "2FUNC_Confidential_Base_Pricing_Reference_FA.pdf")

exact_usd_per_coin = Decimal(1) / Decimal(2719050)
rounded_18 = exact_usd_per_coin.quantize(Decimal("0.000000000000000001"), rounding=ROUND_HALF_UP)
rounded_18_str = format(rounded_18, ".18f")
exact_18dp = rounded_18_str
base_units_per_coin = 10**18
# A one-USD reference amount in base units is exact integer 2,719,050 * 10^18
base_units_per_usd = 2719050 * base_units_per_coin

# DOCX
doc = Document()
sec = doc.sections[0]
sec.top_margin = Inches(0.65)
sec.bottom_margin = Inches(0.65)
sec.left_margin = Inches(0.75)
sec.right_margin = Inches(0.75)

styles = doc.styles
styles['Normal'].font.name = 'Noto Sans Arabic'
styles['Normal']._element.rPr.rFonts.set(qn('w:eastAsia'), 'Noto Sans Arabic')
styles['Normal'].font.size = Pt(10.5)
styles['Normal'].paragraph_format.space_after = Pt(5)
for stylename in ['Title','Heading 1','Heading 2']:
    st = styles[stylename]
    st.font.name = 'Noto Sans Arabic'
    st._element.rPr.rFonts.set(qn('w:eastAsia'), 'Noto Sans Arabic')
styles['Title'].font.size = Pt(22)
styles['Title'].font.bold = True
styles['Title'].font.color.rgb = RGBColor(22, 56, 84)
styles['Heading 1'].font.size = Pt(15)
styles['Heading 1'].font.color.rgb = RGBColor(22, 56, 84)
styles['Heading 2'].font.size = Pt(12)
styles['Heading 2'].font.color.rgb = RGBColor(44, 92, 115)

def set_cell_shading(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:fill'), fill)
    tcPr.append(shd)

def set_cell_text(cell, text, bold=False, color=None, size=10):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p.add_run(text)
    r.bold = bold
    r.font.name = 'Noto Sans Arabic'
    r._element.rPr.rFonts.set(qn('w:eastAsia'), 'Noto Sans Arabic')
    r.font.size = Pt(size)
    if color:
        r.font.color.rgb = RGBColor(*color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

p=doc.add_paragraph()
p.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p.add_run("محرمانه | سند مرجع قیمت‌گذاری پایه")
r.bold=True; r.font.size=Pt(11); r.font.color.rgb=RGBColor(150,35,35)
p=doc.add_paragraph(style='Title')
p.alignment=WD_ALIGN_PARAGRAPH.CENTER
p.add_run("توفان سی (2FUNC)")
p=doc.add_paragraph()
p.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p.add_run("نسخه 1.0  •  شناسه سند: 2FUN-2FUNC-PRICE-REF-001")
r.font.size=Pt(10); r.font.color.rgb=RGBColor(90,100,110)

# Highlight table
t=doc.add_table(rows=2, cols=1)
t.alignment=WD_TABLE_ALIGNMENT.CENTER
t.autofit=True
set_cell_shading(t.cell(0,0), "163854")
set_cell_text(t.cell(0,0), "مبنای دقیق مصوب", True, (255,255,255), 11)
set_cell_shading(t.cell(1,0), "EAF1F5")
set_cell_text(t.cell(1,0), "1 USD = 2,719,050 2FUNC", True, (22,56,84), 17)
doc.add_paragraph("")

doc.add_heading("۱. هدف و وضعیت سند", level=1)
doc.add_paragraph(
    "این سند مرجع تصمیم قیمت‌گذاری پایهٔ 2FUNC در اکوسیستم 2FUN است. "
    "مبنای عددی دقیق، نسبت تعداد واحدهای 2FUNC به یک دلار آمریکا است. "
    "این سند ثبت تصمیم طراحی/اقتصادی را مستند می‌کند و به‌تنهایی اثبات‌کنندهٔ قیمت قابل معامله در بازار، "
    "پشتوانهٔ دلاری، قابلیت بازخرید یا ارزش‌گذاری مستقل بازار نیست."
)
doc.add_paragraph("وضعیت: مبنای عددی توسط مالک پروژه تأیید شده است. تاریخ اثرگذاری مستقل، در صورت متفاوت‌بودن از تاریخ این سند، باید جداگانه تصویب و ثبت شود.")

doc.add_heading("۲. تاریخ مرجع", level=1)
table=doc.add_table(rows=1, cols=2)
table.alignment=WD_TABLE_ALIGNMENT.CENTER
table.style='Table Grid'
set_cell_text(table.rows[0].cells[0], "تقویم", True, (255,255,255))
set_cell_text(table.rows[0].cells[1], "تاریخ", True, (255,255,255))
for c in table.rows[0].cells: set_cell_shading(c, "163854")
date_rows=[
    ("میلادی (Gregorian)", "جمعه، 23 اکتبر 2026"),
    ("هجری شمسی (Solar Hijri)", "1 آبان 1405"),
    ("هجری قمری (Umm al-Qura)", "12 جمادی‌الاولی 1448 هـ.ق"),
]
for a,b in date_rows:
    cells=table.add_row().cells
    set_cell_text(cells[0],a)
    set_cell_text(cells[1],b)
doc.add_paragraph(
    "یادداشت تقویمی: تاریخ قمری بر اساس تقویم محاسباتی Umm al-Qura ثبت شده است؛ "
    "تقویم‌های مبتنی بر رؤیت محلی هلال ممکن است یک روز اختلاف داشته باشند. "
    "این تاریخ، تاریخ مرجع سند است؛ ساعت دقیق تصویب و منطقهٔ زمانی در اطلاعات موجود تعیین نشده است."
)

doc.add_heading("۳. نرخ دقیق و نمایش محاسباتی", level=1)
doc.add_paragraph("نرخ مرجع دقیق:")
p=doc.add_paragraph()
p.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p.add_run("1 USD = 2,719,050 2FUNC")
r.bold=True; r.font.size=Pt(14); r.font.color.rgb=RGBColor(22,56,84)
doc.add_paragraph("قیمت ریاضی هر 2FUNC از معکوس نسبت مرجع محاسبه می‌شود:")
p=doc.add_paragraph()
p.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p.add_run("قیمت هر 2FUNC به USD = 1 ÷ 2,719,050")
r.bold=True; r.font.size=Pt(12)
doc.add_paragraph(f"نمایش قیمت تا 18 رقم اعشار، با گردکردن نیم‌به‌بالا: {rounded_18_str} USD")
doc.add_paragraph(
    "نکتهٔ دقت: نرخ دقیق ریاضی، کسر 1/2,719,050 است. عدد اعشاری بالا فقط نمایش گرد‌شده تا 18 رقم پس از ممیز است "
    "و نباید به‌عنوان جایگزین نرخ دقیق در محاسبات داخلی استفاده شود."
)
doc.add_paragraph("مقدار قبلی 0.000000368 USD برای هر 2FUNC فقط تقریب نمایشی است و مبنای دقیق محاسبات نیست.")

doc.add_heading("۴. دقت عددی و واحد پایه", level=1)
for item in [
    "دقت فنی 2FUNC: 18 رقم اعشار.",
    "هر 1 2FUNC برابر با 10^18 واحد پایه (base units) است.",
    "محاسبات مالی داخلی باید با Decimal یا روش عددی دقیق و بدون گردکردن زودهنگام انجام شوند.",
    "برای دفترکل، صدور و انتقال، مقدار 2FUNC باید به‌صورت عدد صحیح در واحد پایه ذخیره شود.",
    "پیش از ثبت یا انتقال، مقدار نهایی باید به مضرب صحیح 10^-18 2FUNC تبدیل شود؛ روش گردکردن باید صریح، یکسان و آزمون‌پذیر باشد.",
    "برای تبدیل 1 USD بر مبنای نسبت مرجع، مقدار اسمی معادل 2,719,050 × 10^18 واحد پایه است؛ این محاسبه به‌خودی‌خود دستور صدور یا تعهد بازخرید ایجاد نمی‌کند."
]:
    doc.add_paragraph(item, style='List Bullet')

doc.add_heading("۵. تفکیک قیمت پایه از قیمت جاری", level=1)
doc.add_paragraph(
    "قیمت پایه (Base Price) یک مرجع ثابت‌شده در این سند است. قیمت جاری (Current Price) ورودی جداگانه‌ای است "
    "که باید برای هر محاسبه همراه منبع، زمان مشاهده و واحد پول ثبت شود. "
    "قیمت پایه نباید خودکار به‌جای قیمت جاری استفاده شود، مگر اینکه سیاست محاسباتی صریحاً چنین مقرر کند."
)

doc.add_heading("۶. کنترل نسخه و تمامیت سند", level=1)
control=doc.add_table(rows=0, cols=2)
control.style='Table Grid'
for a,b in [
    ("شناسه سند","2FUN-2FUNC-PRICE-REF-001"),
    ("نسخه","1.0"),
    ("تاریخ مرجع","2026-10-23"),
    ("مبنای عددی","1 USD = 2,719,050 2FUNC"),
    ("تغییر نرخ","فقط با تصمیم صریح، نسخهٔ جدید و حفظ سابقهٔ نسخهٔ قبلی"),
    ("اثر انگشت دیجیتال (SHA-256)","پس از نهایی‌سازی فایل محاسبه و جداگانه ثبت شود"),
]:
    cells=control.add_row().cells
    set_cell_text(cells[0],a,True)
    set_cell_text(cells[1],b)
doc.add_paragraph(
    "اثر انگشت دیجیتال تنها پس از نهایی‌شدن فایل باید محاسبه شود؛ هر تغییر بعدی در فایل، اثر انگشت را تغییر می‌دهد. "
    "برای اثبات زمان و هویت تصویب، در صورت نیاز باید امضای دیجیتال یا ثبت مستقل زمان نیز اضافه شود."
)

doc.add_heading("۷. محرمانگی و نگهداری", level=1)
doc.add_paragraph(
    "این نسخه با برچسب «محرمانه» تهیه شده است، اما برچسب محرمانه به‌تنهایی فایل را رمزگذاری نمی‌کند. "
    "تا زمان اعمال رمزگذاری واقعی، تنظیم دسترسی و تهیهٔ نسخهٔ پشتیبان امن، این فایل را محرمانهٔ رمزگذاری‌شده تلقی نکنید. "
    "نسخهٔ محرمانه باید خارج از مخزن عمومی نگهداری شود؛ اگر در مخزن خصوصی پروژه قرار گرفت، همچنان باید کنترل دسترسی و رمزگذاری جداگانه بررسی شود."
)

doc.add_heading("۸. مرزهای این تصمیم", level=1)
for item in [
    "این سند نرخ مرجع محاسباتی را تعیین می‌کند، نه قیمت بازار را.",
    "این سند به‌تنهایی پشتوانهٔ دلاری، ذخیرهٔ نقدی یا تضمین بازخرید تعریف نمی‌کند.",
    "این سند قواعد عرضه، استخراج، تسویه، UVI یا دفترکل را تغییر نمی‌دهد.",
    "هر اتصال نرم‌افزاری به این مرجع باید جداگانه طراحی، بازبینی و آزمون شود."
]:
    doc.add_paragraph(item, style='List Bullet')

doc.add_heading("۹. تصویب و امضا", level=1)
sig=doc.add_table(rows=2, cols=2)
sig.style='Table Grid'
set_cell_text(sig.cell(0,0),"مسئول تصویب",True)
set_cell_text(sig.cell(0,1),"امضا / شناسه تأیید",True)
set_cell_text(sig.cell(1,0),"نام و سمت باید تکمیل شود")
set_cell_text(sig.cell(1,1),"پس از تصویب رسمی تکمیل شود")
doc.add_paragraph("")
p=doc.add_paragraph()
p.alignment=WD_ALIGN_PARAGRAPH.CENTER
r=p.add_run("محرمانه — نسخهٔ مرجع طراحی اقتصادی 2FUN")
r.bold=True; r.font.color.rgb=RGBColor(150,35,35)

# Footer
for section in doc.sections:
    footer=section.footer.paragraphs[0]
    footer.alignment=WD_ALIGN_PARAGRAPH.CENTER
    run=footer.add_run("2FUN | 2FUNC Base Pricing Reference | v1.0 | CONFIDENTIAL")
    run.font.size=Pt(8)
    run.font.color.rgb=RGBColor(100,100,100)

doc.save(docx_path)

# PDF: use built-in fonts; Persian shaping may be limited in reportlab environment, so PDF uses Unicode and simple RTL alignment.
# DOCX is the primary editable Persian artifact; PDF is a fixed-view companion.
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
font_candidates = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]
bold_candidates = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]
regular_font = next((p for p in font_candidates if os.path.exists(p)), None)
bold_font = next((p for p in bold_candidates if os.path.exists(p)), None)
if regular_font:
    pdfmetrics.registerFont(TTFont("DocFont", regular_font))
    if bold_font: pdfmetrics.registerFont(TTFont("DocFontBold", bold_font))
    else: pdfmetrics.registerFont(TTFont("DocFontBold", regular_font))
else:
    raise RuntimeError("No Unicode font found for PDF generation")

pdfdoc = SimpleDocTemplate(pdf_path, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=16*mm, bottomMargin=16*mm)
base_styles = getSampleStyleSheet()
title_style = ParagraphStyle("PersianTitle", parent=base_styles["Title"], fontName="DocFontBold", fontSize=20, leading=28, alignment=TA_CENTER, textColor=colors.HexColor("#163854"), spaceAfter=8)
h_style = ParagraphStyle("PersianH", parent=base_styles["Heading2"], fontName="DocFontBold", fontSize=13, leading=19, alignment=TA_RIGHT, textColor=colors.HexColor("#163854"), spaceBefore=10, spaceAfter=5)
body_style = ParagraphStyle("PersianBody", parent=base_styles["BodyText"], fontName="DocFont", fontSize=9, leading=14, alignment=TA_RIGHT, spaceAfter=5)
center_style = ParagraphStyle("PersianCenter", parent=body_style, alignment=TA_CENTER)
small_style = ParagraphStyle("PersianSmall", parent=body_style, fontSize=8, leading=11, textColor=colors.HexColor("#555555"))
story=[]
story.append(Paragraph("محرمانه | سند مرجع قیمت‌گذاری پایه", center_style))
story.append(Spacer(1,4*mm))
story.append(Paragraph("توفان سی (2FUNC)", title_style))
story.append(Paragraph("نسخه 1.0 | شناسه سند: 2FUN-2FUNC-PRICE-REF-001", center_style))
story.append(Spacer(1,5*mm))
headline = Table([[Paragraph("<b>مبنای دقیق مصوب</b>", center_style)], [Paragraph("<b>1 USD = 2,719,050 2FUNC</b>", center_style)]], colWidths=[170*mm])
headline.setStyle(TableStyle([
    ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#163854")),
    ("TEXTCOLOR",(0,0),(-1,0),colors.white),
    ("BACKGROUND",(0,1),(-1,1),colors.HexColor("#EAF1F5")),
    ("BOX",(0,0),(-1,-1),0.7,colors.HexColor("#163854")),
    ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8)
]))
story.append(headline)
story.append(Paragraph("۱. هدف و وضعیت سند", h_style))
story.append(Paragraph("این سند مرجع تصمیم قیمت‌گذاری پایهٔ 2FUNC در اکوسیستم 2FUN است. مبنای عددی دقیق، نسبت تعداد واحدهای 2FUNC به یک دلار آمریکا است. این سند به‌تنهایی اثبات‌کنندهٔ قیمت قابل معامله در بازار، پشتوانهٔ دلاری، قابلیت بازخرید یا ارزش‌گذاری مستقل بازار نیست.", body_style))
story.append(Paragraph("وضعیت: مبنای عددی توسط مالک پروژه تأیید شده است. تاریخ اثرگذاری مستقل، در صورت تفاوت با تاریخ سند، باید جداگانه تصویب و ثبت شود.", body_style))
story.append(Paragraph("۲. تاریخ مرجع", h_style))
date_data = [
    [Paragraph("<b>تقویم</b>", body_style), Paragraph("<b>تاریخ</b>", body_style)],
    [Paragraph("میلادی", body_style), Paragraph("جمعه، 23 اکتبر 2026", body_style)],
    [Paragraph("هجری شمسی", body_style), Paragraph("1 آبان 1405", body_style)],
    [Paragraph("هجری قمری (Umm al-Qura)", body_style), Paragraph("12 جمادی‌الاولی 1448 هـ.ق", body_style)],
]
dt=Table(date_data, colWidths=[55*mm,115*mm])
dt.setStyle(TableStyle([("GRID",(0,0),(-1,-1),0.4,colors.grey),("BACKGROUND",(0,0),(-1,0),colors.HexColor("#EAF1F5")),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6)]))
story.append(dt)
story.append(Paragraph("یادداشت تقویمی: تاریخ قمری بر اساس تقویم محاسباتی Umm al-Qura ثبت شده است؛ تقویم‌های مبتنی بر رؤیت محلی هلال ممکن است یک روز اختلاف داشته باشند. ساعت دقیق تصویب و منطقهٔ زمانی در اطلاعات موجود تعیین نشده است.", small_style))
story.append(Paragraph("۳. نرخ دقیق و نمایش محاسباتی", h_style))
story.append(Paragraph("<b>نرخ مرجع دقیق: 1 USD = 2,719,050 2FUNC</b>", center_style))
story.append(Paragraph("قیمت هر 2FUNC به دلار = 1 ÷ 2,719,050", center_style))
story.append(Paragraph(f"نمایش قیمت تا 18 رقم اعشار، با گردکردن نیم‌به‌بالا: <b>{rounded_18_str} USD</b>", body_style))
story.append(Paragraph("نرخ دقیق ریاضی کسر 1/2,719,050 است. عدد اعشاری بالا فقط نمایش گرد‌شده تا 18 رقم پس از ممیز است و نباید جایگزین نرخ دقیق در محاسبات داخلی شود. مقدار 0.000000368 USD فقط تقریب نمایشی قبلی است.", body_style))
story.append(Paragraph("۴. دقت عددی و واحد پایه", h_style))
for x in [
    "دقت فنی 2FUNC: 18 رقم اعشار؛ هر 1 2FUNC برابر با 10^18 واحد پایه است.",
    "محاسبات داخلی با Decimal یا روش عددی دقیق و بدون گردکردن زودهنگام انجام شود.",
    "دفترکل، صدور و انتقال باید مقدار را به‌صورت عدد صحیح در واحد پایه ذخیره کنند.",
    "مقدار نهایی قابل ثبت یا انتقال باید مضرب صحیح 10^-18 2FUNC باشد و روش گردکردن صریح و آزمون‌پذیر باشد.",
    "معادل یک دلار بر اساس نسبت مرجع برابر با 2,719,050 × 10^18 واحد پایه است؛ این عدد به‌خودی‌خود دستور صدور یا تعهد بازخرید نیست."
]:
    story.append(Paragraph("• " + x, body_style))
story.append(Paragraph("۵. تفکیک قیمت پایه از قیمت جاری", h_style))
story.append(Paragraph("قیمت پایه یک مرجع ثابت‌شده در این سند است. قیمت جاری ورودی جداگانه‌ای است که باید برای هر محاسبه همراه منبع، زمان مشاهده و واحد پول ثبت شود. قیمت پایه نباید خودکار جایگزین قیمت جاری شود، مگر آنکه سیاست محاسباتی صریحاً چنین مقرر کند.", body_style))
story.append(Paragraph("۶. کنترل نسخه و تمامیت سند", h_style))
for x in [
    "شناسه: 2FUN-2FUNC-PRICE-REF-001 | نسخه: 1.0 | تاریخ مرجع: 2026-10-23",
    "تغییر نرخ فقط با تصمیم صریح، نسخهٔ جدید و حفظ سابقهٔ نسخهٔ قبلی مجاز است.",
    "اثر انگشت SHA-256 پس از نهایی‌سازی فایل محاسبه و جداگانه ثبت شود. برای اثبات زمان و هویت تصویب، امضای دیجیتال یا ثبت مستقل زمان لازم است."
]:
    story.append(Paragraph("• " + x, body_style))
story.append(Paragraph("۷. محرمانگی و نگهداری", h_style))
story.append(Paragraph("این نسخه با برچسب محرمانه تهیه شده است، اما برچسب به‌تنهایی فایل را رمزگذاری نمی‌کند. تا زمان اعمال رمزگذاری واقعی، کنترل دسترسی و تهیهٔ نسخهٔ پشتیبان امن، این فایل را محرمانهٔ رمزگذاری‌شده تلقی نکنید. نسخهٔ محرمانه باید خارج از مخزن عمومی نگهداری شود.", body_style))
story.append(Paragraph("۸. مرزهای این تصمیم", h_style))
for x in [
    "این سند نرخ مرجع محاسباتی را تعیین می‌کند، نه قیمت بازار.",
    "این سند پشتوانهٔ دلاری، ذخیرهٔ نقدی یا تضمین بازخرید تعریف نمی‌کند.",
    "این سند قواعد عرضه، استخراج، تسویه، UVI یا دفترکل را تغییر نمی‌دهد.",
    "اتصال نرم‌افزاری به این مرجع باید جداگانه طراحی، بازبینی و آزمون شود."
]:
    story.append(Paragraph("• " + x, body_style))
story.append(Paragraph("۹. تصویب و امضا", h_style))
story.append(Paragraph("مسئول تصویب: ____________________________     امضا / شناسه تأیید: ____________________________", body_style))
story.append(Spacer(1,4*mm))
story.append(Paragraph("محرمانه — نسخهٔ مرجع طراحی اقتصادی 2FUN", center_style))

def add_footer(canvas, doc_obj):
    canvas.saveState()
    canvas.setFont("DocFont", 7)
    canvas.setFillColor(colors.grey)
    canvas.drawCentredString(A4[0]/2, 8*mm, "2FUN | 2FUNC Base Pricing Reference | v1.0 | CONFIDENTIAL")
    canvas.restoreState()

pdfdoc.build(story, onFirstPage=add_footer, onLaterPages=add_footer)

print("Created files:")
print(docx_path, os.path.getsize(docx_path), "bytes")
print(pdf_path, os.path.getsize(pdf_path), "bytes")
print("Exact unit price:", str(exact_usd_per_coin))
print("Rounded to 18 decimal places:", rounded_18_str)
