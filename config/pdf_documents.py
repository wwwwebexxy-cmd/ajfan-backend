from io import BytesIO
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.utils.text import slugify
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from rest_framework.renderers import BaseRenderer


class PDFRenderer(BaseRenderer):
    media_type = "application/pdf"
    format = "pdf"
    charset = None
    render_style = "binary"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


def _date(value):
    return value.strftime("%d %b %Y") if value else "—"


def _money(value):
    return f"AED {value:,.2f}"


def _paragraph(value, style):
    text = escape(str(value if value not in (None, "") else "—")).replace("\n", "<br/>")
    return Paragraph(text, style)


def _styles():
    styles = getSampleStyleSheet()
    return {
        "brand": ParagraphStyle(
            "Brand",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=colors.HexColor("#1f286b"),
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "title": ParagraphStyle(
            "DocumentTitle",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            textColor=colors.HexColor("#1f286b"),
            alignment=TA_CENTER,
            spaceAfter=12,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#263238"),
        ),
        "small": ParagraphStyle(
            "Small",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=7.5,
            leading=9,
            textColor=colors.HexColor("#455a64"),
        ),
        "label": ParagraphStyle(
            "Label",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#1f286b"),
        ),
        "right": ParagraphStyle(
            "Right",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            alignment=TA_RIGHT,
            textColor=colors.HexColor("#263238"),
        ),
    }


def _table(data, widths, *, header=True):
    table = Table(data, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    commands = [
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d7dde5")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        commands.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#008eaa")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 7.5),
            ]
        )
    table.setStyle(TableStyle(commands))
    return table


_PDF_ASSET_DIR = Path(__file__).resolve().parent / "pdf_assets"
_COMPANY_NAME = "AJFAN TYPING STUDIO LLC SPC"
_COMPANY_ADDRESS = "Al Galah St, Al Nahyan E20, Muroor Road, Abu Dhabi"
_COMPANY_EMAIL = "ajfantyping@gmail.com"
_COMPANY_PHONE = "Mob : 02 6676 588  |  Tel : 052 9812 786"
_COMPANY_BANK = {
    "Bank Name": "Al Maryah Community Bank LLC",
    "Account Name": "AJFAN TYPING AND STUDIO - L.L.C - S.P.C",
    "Acct No": "300436181000001",
    "SWIFT Address": "E097EAEXX",
    "IBAN": "AE120973004361810000001",
}


def _reference_date(value):
    return value.strftime("%d-%m-%Y") if value else "—"


def _plain_money(value):
    return f"{value:,.2f}"


def _reference_image(name, width, height):
    return Image(str(_PDF_ASSET_DIR / name), width=width, height=height)


def _invoice_qr(invoice, size=38):
    value = (
        f"AJFAN {_COMPANY_NAME} | Invoice {invoice.invoice_number} | "
        f"Customer: {invoice.customer.name} | Total: AED {_plain_money(invoice.total_amount)}"
    )
    widget = QrCodeWidget(value)
    x1, y1, x2, y2 = widget.getBounds()
    width = x2 - x1
    height = y2 - y1
    drawing = Drawing(
        size,
        size,
        transform=[size / width, 0, 0, size / height, -x1 * size / width, -y1 * size / height],
    )
    drawing.add(widget)
    return drawing


def _reference_styles():
    styles = getSampleStyleSheet()
    return {
        "company": ParagraphStyle(
            "ReferenceCompany",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=13.5,
            leading=16,
            textColor=colors.HexColor("#4b6481"),
            alignment=TA_CENTER,
        ),
        "company_body": ParagraphStyle(
            "ReferenceCompanyBody",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.7,
            leading=13,
            textColor=colors.HexColor("#18202a"),
            alignment=TA_CENTER,
        ),
        "find_us": ParagraphStyle(
            "ReferenceFindUs",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=6.5,
            leading=8,
            alignment=TA_CENTER,
        ),
        "invoice_title": ParagraphStyle(
            "ReferenceInvoiceTitle",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            alignment=TA_CENTER,
        ),
        "box_title": ParagraphStyle(
            "ReferenceBoxTitle",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=11,
            alignment=TA_CENTER,
        ),
        "box_label": ParagraphStyle(
            "ReferenceBoxLabel",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#17202a"),
        ),
        "box_value": ParagraphStyle(
            "ReferenceBoxValue",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#17202a"),
        ),
        "box_value_bold": ParagraphStyle(
            "ReferenceBoxValueBold",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#17202a"),
        ),
        "item_header": ParagraphStyle(
            "ReferenceItemHeader",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#9b9b9b"),
        ),
        "item_body": ParagraphStyle(
            "ReferenceItemBody",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=11,
            textColor=colors.HexColor("#121820"),
        ),
        "item_center": ParagraphStyle(
            "ReferenceItemCenter",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=11,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#121820"),
        ),
        "item_right": ParagraphStyle(
            "ReferenceItemRight",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=11,
            alignment=TA_RIGHT,
            textColor=colors.HexColor("#121820"),
        ),
        "item_small": ParagraphStyle(
            "ReferenceItemSmall",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=6.5,
            leading=8,
            textColor=colors.HexColor("#4c5258"),
        ),
        "remark": ParagraphStyle(
            "ReferenceRemark",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=13,
            textColor=colors.HexColor("#121820"),
        ),
        "remark_italic": ParagraphStyle(
            "ReferenceRemarkItalic",
            parent=styles["BodyText"],
            fontName="Helvetica-Oblique",
            fontSize=8.2,
            leading=16,
            textColor=colors.HexColor("#121820"),
        ),
        "summary_label": ParagraphStyle(
            "ReferenceSummaryLabel",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=13,
            alignment=TA_RIGHT,
        ),
        "summary_value": ParagraphStyle(
            "ReferenceSummaryValue",
            parent=styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=13,
            alignment=TA_RIGHT,
        ),
        "footer_heading": ParagraphStyle(
            "ReferenceFooterHeading",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            underline=True,
        ),
        "footer_body": ParagraphStyle(
            "ReferenceFooterBody",
            parent=styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=13,
            textColor=colors.HexColor("#121820"),
        ),
    }


def _reference_text(value, style):
    return Paragraph(escape(str(value if value not in (None, "") else "-")), style)


def _reference_box(data, widths, *, row_heights=None, spans=()):
    table = Table(data, colWidths=widths, rowHeights=row_heights, hAlign="LEFT")
    commands = [
        ("GRID", (0, 0), (-1, -1), 0.65, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    commands.extend(("SPAN", start, end) for start, end in spans)
    table.setStyle(TableStyle(commands))
    return table


def _number_words(number):
    units = (
        "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
        "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
        "seventeen", "eighteen", "nineteen",
    )
    tens = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
    if number < 20:
        return units[number]
    if number < 100:
        return tens[number // 10] + (f"-{units[number % 10]}" if number % 10 else "")
    if number < 1000:
        remainder = number % 100
        return f"{units[number // 100]} hundred" + (f" and {_number_words(remainder)}" if remainder else "")
    if number < 1_000_000:
        remainder = number % 1000
        return f"{_number_words(number // 1000)} thousand" + (f" {_number_words(remainder)}" if remainder else "")
    remainder = number % 1_000_000
    return f"{_number_words(number // 1_000_000)} million" + (f" {_number_words(remainder)}" if remainder else "")


def _amount_words(value):
    amount = Decimal(value or 0).quantize(Decimal("0.01"))
    whole = int(amount)
    cents = int((amount - whole) * 100)
    words = _number_words(whole).title().replace(" And ", " and ")
    cents_words = _number_words(cents).title().replace(" And ", " and ")
    return f"{words} AED Only" if not cents else f"{words} AED and {cents_words} Fils Only"


def _invoice_staff_name(invoice):
    if not invoice.staff:
        return "—"
    first_name = getattr(invoice.staff, "first_name", "")
    last_name = getattr(invoice.staff, "last_name", "")
    return " ".join(part for part in (first_name, last_name) if part) or invoice.staff.email


def _reference_border(canvas, document):
    canvas.saveState()
    canvas.setStrokeColor(colors.black)
    canvas.setLineWidth(0.65)
    canvas.rect(
        document.leftMargin - 2,
        document.bottomMargin - 2,
        document.width + 4,
        document.height + 4,
        stroke=1,
        fill=0,
    )
    canvas.restoreState()


def _document(title, number_label, number, date_label, document_date, customer, rows, summary, notes):
    styles = _styles()
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=title,
        author="AJFAN Documents",
    )
    story = [
        Paragraph("AJFAN DOCUMENTS", styles["brand"]),
        Paragraph(title, styles["title"]),
        _table(
            [
                [
                    _paragraph(number_label, styles["label"]),
                    _paragraph(number, styles["body"]),
                    _paragraph(date_label, styles["label"]),
                    _paragraph(_date(document_date), styles["body"]),
                ]
            ],
            [34 * mm, 48 * mm, 28 * mm, 48 * mm],
            header=False,
        ),
        Spacer(1, 8),
        _table(
            [
                [
                    _paragraph("Customer", styles["label"]),
                    _paragraph(customer.name, styles["body"]),
                    _paragraph("Email", styles["label"]),
                    _paragraph(customer.email, styles["body"]),
                ]
            ],
            [24 * mm, 58 * mm, 20 * mm, 56 * mm],
            header=False,
        ),
        Spacer(1, 12),
        _table(rows, [25 * mm, 39 * mm, 22 * mm, 22 * mm, 12 * mm, 23 * mm, 23 * mm, 25 * mm]),
        Spacer(1, 12),
        _table(
            [
                [_paragraph(label, styles["label"]), _paragraph(_money(value), styles["right"])]
                for label, value in summary
            ],
            [110 * mm, 40 * mm],
            header=False,
        ),
    ]
    if notes:
        story.extend(
            [
                Spacer(1, 10),
                Paragraph("Notes", styles["label"]),
                Spacer(1, 3),
                _paragraph(notes, styles["body"]),
            ]
        )
    document.build(story)
    return buffer.getvalue()


def build_sales_invoice_pdf(invoice):
    styles = _reference_styles()
    customer = invoice.customer
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=12 * mm,
        bottomMargin=14 * mm,
        title=f"Sales Invoice {invoice.invoice_number}",
        author=_COMPANY_NAME,
    )

    company_details = Table(
        [
            [Paragraph(_COMPANY_NAME, styles["company"])],
            [Paragraph(_COMPANY_ADDRESS, styles["company_body"])],
            [Paragraph(f"Email : {_COMPANY_EMAIL}", styles["company_body"])],
            [Paragraph(_COMPANY_PHONE, styles["company_body"])],
        ],
        colWidths=[330],
        hAlign="CENTER",
    )
    company_details.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    header = Table(
        [
            [
                _reference_image("ajfan-typing-logo.jpg", 104, 64),
                company_details,
                Table(
                    [
                        [_reference_text("Find us on", styles["find_us"])],
                        [_reference_image("find-us-qr.jpg", 38, 38)],
                        [_reference_text("INVOICE", styles["invoice_title"])],
                    ],
                    colWidths=[70],
                    hAlign="CENTER",
                ),
            ]
        ],
        colWidths=[112, 330, 70],
        rowHeights=[74],
        hAlign="LEFT",
    )
    header.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "LEFT"),
                ("ALIGN", (1, 0), (2, 0), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    address = ", ".join(
        value
        for value in (
            customer.address_line_1,
            customer.address_line_2,
            customer.address_line_3,
        )
        if value
    )
    customer_box = _reference_box(
        [
            [Paragraph("CUSTOMER", styles["box_title"]), ""],
            [_reference_text("Customer", styles["box_label"]), Paragraph(f": <b>{escape(customer.name)}</b>", styles["box_value_bold"])],
            [_reference_text("Phone", styles["box_label"]), _reference_text(f": {customer.phone}", styles["box_value"])],
            [_reference_text("Address", styles["box_label"]), _reference_text(f": {address}", styles["box_value"])],
            [_reference_text("TRN", styles["box_label"]), _reference_text(f": {customer.trn}", styles["box_value"])],
        ],
        [68, 174],
        row_heights=[18, 15, 15, 15, 15],
        spans=(((0, 0), (1, 0)),),
    )
    invoice_box = _reference_box(
        [
            [Paragraph("INVOICE DETAILS", styles["box_title"]), "", ""],
            [_reference_text("Invoice No", styles["box_label"]), _reference_text(f": {invoice.invoice_number}", styles["box_value"]), _invoice_qr(invoice)],
            [_reference_text("Invoice Date", styles["box_label"]), _reference_text(f": {_reference_date(invoice.invoice_date)}", styles["box_value"]), ""],
            [_reference_text("Sales Man", styles["box_label"]), _reference_text(f": {_invoice_staff_name(invoice)}", styles["box_value"]), ""],
            [_reference_text("TRN", styles["box_label"]), _reference_text(f": {customer.trn}", styles["box_value"]), ""],
        ],
        [76, 116, 58],
        row_heights=[18, 15, 15, 15, 15],
        spans=(((0, 0), (2, 0)), ((2, 1), (2, 4))),
    )
    details = Table([[customer_box, invoice_box]], colWidths=[254, 250], hAlign="LEFT")
    details.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    item_rows = [
        [
            Paragraph("SL No", styles["item_header"]),
            Paragraph("Description", styles["item_header"]),
            Paragraph("Service Fee", styles["item_header"]),
            Paragraph("Qty", styles["item_header"]),
            Paragraph("VAT Amt", styles["item_header"]),
            Paragraph("Total", styles["item_header"]),
        ]
    ]
    for index, item in enumerate(invoice.items.all(), start=1):
        description = f"<b>{escape(item.service.name.upper())}</b>"
        if item.description:
            description += f"<br/>{escape(item.description)}"
        description += (
            f"<br/><font size=6>Sub fee: AED {_plain_money(item.sub_fee)}"
            f" | {_reference_date(item.start_date)} - {_reference_date(item.expiry_date)}</font>"
        )
        item_rows.append(
            [
                Paragraph(str(index), styles["item_center"]),
                Paragraph(description, styles["item_body"]),
                Paragraph(_plain_money(item.sub_fee + item.service_fee), styles["item_right"]),
                Paragraph(str(item.quantity), styles["item_center"]),
                Paragraph("0.00 (0.00%)", styles["item_right"]),
                Paragraph(_plain_money(item.line_total), styles["item_right"]),
            ]
        )
    items_table = Table(
        item_rows,
        colWidths=[70, 114, 112, 48, 100, 70],
        repeatRows=1,
        hAlign="LEFT",
    )
    items_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.65, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )

    summary_rows = [
        ("Sub Total", invoice.subtotal),
        ("VAT Total", Decimal("0.00")),
        ("Discount", invoice.discount_amount),
        ("Invoice Total", invoice.total_amount),
        ("Received Amount", invoice.received_amount),
        ("Balance Amount", invoice.balance_amount),
    ]
    summary_table = Table(
        [
            [Paragraph(label, styles["summary_label"]), Paragraph(_plain_money(value), styles["summary_value"])]
            for label, value in summary_rows
        ],
        colWidths=[118, 62],
        rowHeights=[17] * len(summary_rows),
        hAlign="RIGHT",
    )
    summary_table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.65, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]
        )
    )
    remarks_table = Table(
        [
            [Paragraph("Remarks:-", styles["remark"])],
            [_reference_text(invoice.notes, styles["remark"])],
            [Paragraph(f"Total {_amount_words(invoice.total_amount)}", styles["remark_italic"])],
            [Paragraph(f"Received {_amount_words(invoice.received_amount)}", styles["remark_italic"])],
            [Paragraph(f"Balance To Pay {_amount_words(invoice.balance_amount)}", styles["remark_italic"])],
        ],
        colWidths=[324],
        rowHeights=[18, 48, 19, 19, 19],
        hAlign="LEFT",
    )
    remarks_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.65, colors.black),
                ("INNERGRID", (0, 0), (-1, -1), 0.65, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    summary_block = Table([[remarks_table, summary_table]], colWidths=[324, 180], hAlign="LEFT")
    summary_block.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    receiver_table = Table(
        [
            [
                Paragraph("<u>Receiver Details</u>", styles["footer_heading"]),
                Paragraph(f"For <b>{_COMPANY_NAME}</b>", styles["footer_body"]),
                "",
            ],
            [
                Paragraph("Name: ____________________<br/><br/>Sign: ____________________", styles["footer_body"]),
                Paragraph(f"Prepared by, {_invoice_staff_name(invoice)}", styles["footer_body"]),
                _reference_image("company-stamp.jpg", 80, 78),
            ],
        ],
        colWidths=[170, 230, 104],
        rowHeights=[28, 86],
        hAlign="LEFT",
    )
    receiver_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.65, colors.black),
                ("INNERGRID", (0, 0), (-1, -1), 0.0, colors.white),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (2, 1), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )

    customer_bank_rows = [[Paragraph("<u>Customer Bank Details</u>", styles["footer_heading"])]]
    for label, value in (
        ("Bank Name", customer.bank_name),
        ("Account Name", customer.account_holder_name),
        ("Acct No", customer.account_number),
        ("SWIFT Address", customer.swift_address),
        ("IBAN", customer.iban),
    ):
        customer_bank_rows.append([_reference_text(f"{label} : {value}", styles["footer_body"])])
    company_bank_rows = [[Paragraph("<u>Company Bank Details</u>", styles["footer_heading"])]]
    for label, value in _COMPANY_BANK.items():
        company_bank_rows.append([_reference_text(f"{label} : {value}", styles["footer_body"])])
    bank_details = Table(
        [[
            Table(customer_bank_rows, colWidths=[252], hAlign="LEFT"),
            Table(company_bank_rows, colWidths=[252], hAlign="LEFT"),
        ]],
        colWidths=[252, 252],
        hAlign="LEFT",
    )
    bank_details.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.65, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    footer = Table([[receiver_table], [bank_details]], colWidths=[504], hAlign="LEFT")
    footer.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )

    story = [
        header,
        Spacer(1, 8),
        details,
        Spacer(1, 8),
        items_table,
        Spacer(1, 0),
        summary_block,
        Spacer(1, 0),
        footer,
    ]
    document.build(story, onFirstPage=_reference_border, onLaterPages=_reference_border)
    return buffer.getvalue()


def build_government_invoice_pdf(invoice):
    rows = [[
        "Service",
        "Description",
        "Govt. fee",
        "Service fee",
        "Qty",
        "Start",
        "End",
        "Total",
    ]]
    for item in invoice.items.all():
        rows.append([
            item.service.name,
            item.description,
            _money(item.government_fee),
            _money(item.service_fee),
            item.quantity,
            _date(item.start_date),
            _date(item.end_date),
            _money(item.line_total),
        ])
    return _document(
        "Government Invoice",
        "Invoice number",
        invoice.invoice_number,
        "Invoice date",
        invoice.invoice_date,
        invoice.customer,
        rows,
        (("Subtotal", invoice.subtotal), ("Discount", invoice.discount_amount), ("Total invoice", invoice.total_amount), ("Received amount", invoice.received_amount), ("Balance amount", invoice.balance_amount)),
        invoice.notes,
    )


def build_quotation_pdf(quotation):
    rows = [[
        "Service",
        "Description",
        "Govt. fee",
        "Service fee",
        "Qty",
        "Start",
        "End",
        "Total",
    ]]
    for item in quotation.items.all():
        rows.append([
            item.service.name,
            item.description,
            _money(item.government_fee),
            _money(item.service_fee),
            item.quantity,
            _date(item.start_date),
            _date(item.end_date),
            _money(item.line_total),
        ])
    return _document(
        "Quotation",
        "Quotation number",
        quotation.quotation_number,
        "Quotation date",
        quotation.quotation_date,
        quotation.customer,
        rows,
        (("Total invoice", quotation.subtotal), ("Discount", quotation.discount_amount), ("Total net", quotation.total_amount)),
        quotation.notes,
    )


def build_customer_document_pdf(customer_document):
    styles = _styles()
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=customer_document.document_title,
        author="AJFAN Documents",
    )
    story = [
        Paragraph("AJFAN DOCUMENTS", styles["brand"]),
        Paragraph("Customer Document", styles["title"]),
        _table(
            [
                [_paragraph("Document title", styles["label"]), _paragraph(customer_document.document_title, styles["body"])],
                [_paragraph("Customer", styles["label"]), _paragraph(customer_document.customer.name, styles["body"])],
                [_paragraph("Email", styles["label"]), _paragraph(customer_document.customer.email, styles["body"])],
                [_paragraph("Expiry date", styles["label"]), _paragraph(_date(customer_document.expiry_date), styles["body"])],
            ],
            [42 * mm, 118 * mm],
            header=False,
        ),
    ]
    if customer_document.notes:
        story.extend([Spacer(1, 12), Paragraph("Notes", styles["label"]), Spacer(1, 3), _paragraph(customer_document.notes, styles["body"])])
    document.build(story)
    return buffer.getvalue()


def pdf_response(content, filename):
    safe_name = slugify(filename.rsplit(".", 1)[0]) or "ajfan-document"
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{safe_name}.pdf"'
    response["Content-Length"] = str(len(content))
    return response
