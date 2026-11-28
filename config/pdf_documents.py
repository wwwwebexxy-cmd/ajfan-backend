from io import BytesIO
from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.utils.text import slugify
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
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
    rows = [[
        "Service",
        "Description",
        "Sub fee",
        "Service fee",
        "Qty",
        "Start",
        "Expiry",
        "Total",
    ]]
    for item in invoice.items.all():
        rows.append([
            item.service.name,
            item.description,
            _money(item.sub_fee),
            _money(item.service_fee),
            item.quantity,
            _date(item.start_date),
            _date(item.expiry_date),
            _money(item.line_total),
        ])
    return _document(
        "Sales Invoice",
        "Invoice number",
        invoice.invoice_number,
        "Invoice date",
        invoice.invoice_date,
        invoice.customer,
        rows,
        (("Subtotal", invoice.subtotal), ("Discount", invoice.discount_amount), ("Total invoice", invoice.total_amount), ("Received amount", invoice.received_amount), ("Balance amount", invoice.balance_amount)),
        invoice.notes,
    )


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
