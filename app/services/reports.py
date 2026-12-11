"""PDF report generation for a case."""
from __future__ import annotations

import io
import uuid
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def generate_case_report(
    case_id: uuid.UUID,
    case_title: str,
    case_description: str | None,
    case_status: str,
    owner_email: str,
    searches: list[dict],   # [{search_id, created_at, threshold, results: [...]}]
    notes: list[dict],      # [{author, content, created_at}]
    audit_entries: list[dict],  # [{action, user, created_at, detail}]
) -> bytes:
    """Generate a PDF report and return it as bytes."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("title", parent=styles["Title"], fontSize=18, spaceAfter=6)
    h2_style = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=13, spaceBefore=12)
    body_style = styles["BodyText"]
    small_style = ParagraphStyle("small", parent=styles["Normal"], fontSize=8)

    story = []

    # Header
    story.append(Paragraph("Face Search Investigation Report", title_style))
    story.append(Paragraph(f"Case: {case_title}", styles["Heading1"]))
    story.append(Paragraph(
        f"Status: {case_status.upper()} | Owner: {owner_email} | "
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        small_style,
    ))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.grey))
    story.append(Spacer(1, 0.3 * cm))

    if case_description:
        story.append(Paragraph("Description", h2_style))
        story.append(Paragraph(case_description, body_style))
        story.append(Spacer(1, 0.3 * cm))

    # Searches
    story.append(Paragraph(f"Searches ({len(searches)})", h2_style))
    for s in searches:
        story.append(Paragraph(
            f"Search ID: {s['search_id']} | "
            f"Date: {s['created_at']} | Threshold: {s['threshold']}",
            small_style,
        ))
        results = s.get("results", [])
        if results:
            table_data = [["Rank", "Name", "Score", "Confidence", "Tag"]]
            for r in results:
                table_data.append([
                    str(r.get("rank", "")),
                    r.get("name", ""),
                    f"{r.get('score', 0):.4f}",
                    r.get("confidence", ""),
                    r.get("tag") or "—",
                ])
            t = Table(table_data, colWidths=[1.5 * cm, 5 * cm, 2.5 * cm, 3 * cm, 3 * cm])
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]))
            story.append(t)
        else:
            story.append(Paragraph("No matches found.", body_style))
        story.append(Spacer(1, 0.3 * cm))

    # Notes
    if notes:
        story.append(Paragraph(f"Case Notes ({len(notes)})", h2_style))
        for n in notes:
            story.append(Paragraph(
                f"<b>{n.get('author', 'Unknown')}</b> — {n.get('created_at', '')}",
                small_style,
            ))
            story.append(Paragraph(n.get("content", ""), body_style))
            story.append(Spacer(1, 0.2 * cm))

    # Audit trail
    if audit_entries:
        story.append(Paragraph(f"Audit Trail ({len(audit_entries)})", h2_style))
        audit_data = [["Timestamp", "User", "Action", "Detail"]]
        for entry in audit_entries:
            audit_data.append([
                str(entry.get("created_at", ""))[:19],
                str(entry.get("user", "")),
                str(entry.get("action", "")),
                str(entry.get("detail", ""))[:60],
            ])
        at = Table(audit_data, colWidths=[4 * cm, 4 * cm, 4 * cm, 5 * cm])
        at.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 7),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f5f5")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ]))
        story.append(at)

    doc.build(story)
    return buf.getvalue()
