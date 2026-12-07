import os
import uuid
from datetime import datetime, timezone
from flask import current_app
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

from app.database import get_db
from app.utils import resolve_stored_file_path


def ensure_certificate_for_student(student_id: int, course_id: int) -> tuple[dict | None, str | None]:
    """
    Ensure a certificate record & PDF file exist for a student who completed a course.
    Returns (certificate_dict, error_message).
    """
    db = get_db()
    enrollment = db.execute(
        "SELECT * FROM enrollments WHERE student_id = ? AND course_id = ?",
        (student_id, course_id),
    ).fetchone()
    if not enrollment or (enrollment["status"] != "completed" and float(enrollment["progress_percent"]) < 100.0):
        return None, "Complete 100% of the course lessons to unlock your certificate."

    existing = db.execute(
        "SELECT * FROM certificates WHERE student_id = ? AND course_id = ?",
        (student_id, course_id),
    ).fetchone()

    student = db.execute("SELECT full_name FROM users WHERE id = ?", (student_id,)).fetchone()
    course = db.execute(
        """
        SELECT c.title, c.duration_hours, c.level, u.full_name AS teacher_name, cat.name AS category_name
        FROM courses c
        JOIN users u ON u.id = c.teacher_id
        JOIN categories cat ON cat.id = c.category_id
        WHERE c.id = ?
        """,
        (course_id,),
    ).fetchone()
    if not student or not course:
        return None, "Course or student record not found."

    if existing:
        cert = dict(existing)
        abs_pdf = resolve_stored_file_path(cert["pdf_path"])
        if cert["pdf_path"] and os.path.exists(abs_pdf):
            return cert, None
        code = cert["certificate_code"]
    else:
        code = f"EDU-{datetime.now(timezone.utc).strftime('%Y')}-{uuid.uuid4().hex[:8].upper()}"

    cert_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], "certificates")
    os.makedirs(cert_dir, exist_ok=True)
    filename = f"certificate_{code}.pdf"
    abs_path = os.path.join(cert_dir, filename)
    rel_path = f"uploads/certificates/{filename}"

    _render_certificate_pdf(
        abs_path=abs_path,
        student_name=student["full_name"],
        course_title=course["title"],
        category_name=course["category_name"],
        level=course["level"],
        duration_hours=course["duration_hours"],
        teacher_name=course["teacher_name"],
        certificate_code=code,
        issued_date=datetime.now(timezone.utc).strftime("%B %d, %Y"),
    )

    if existing:
        db.execute("UPDATE certificates SET pdf_path = ? WHERE id = ?", (rel_path, existing["id"]))
        db.commit()
        updated = db.execute("SELECT * FROM certificates WHERE id = ?", (existing["id"],)).fetchone()
        return dict(updated), None

    cur = db.execute(
        "INSERT INTO certificates (student_id, course_id, certificate_code, pdf_path) VALUES (?, ?, ?, ?)",
        (student_id, course_id, code, rel_path),
    )
    db.commit()
    created = db.execute("SELECT * FROM certificates WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(created), None


def _render_certificate_pdf(
    abs_path: str,
    student_name: str,
    course_title: str,
    category_name: str,
    level: str,
    duration_hours: float,
    teacher_name: str,
    certificate_code: str,
    issued_date: str,
) -> None:
    """Render a clean, executive-grade landscape PDF certificate via ReportLab."""
    page_w, page_h = landscape(A4)
    c = canvas.Canvas(abs_path, pagesize=landscape(A4))
    c.setTitle(f"EduSmart Certificate - {student_name}")

    # Background & Border
    c.setFillColor(colors.HexColor("#f8faff"))
    c.rect(0, 0, page_w, page_h, stroke=0, fill=1)

    c.setStrokeColor(colors.HexColor("#2563eb"))
    c.setLineWidth(4)
    c.rect(24, 24, page_w - 48, page_h - 48, stroke=1, fill=0)

    c.setStrokeColor(colors.HexColor("#a78bfa"))
    c.setLineWidth(1.5)
    c.rect(34, 34, page_w - 68, page_h - 68, stroke=1, fill=0)

    # Top accent bar
    c.setFillColor(colors.HexColor("#2563eb"))
    c.rect(34, page_h - 86, page_w - 68, 52, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 18)
    c.drawCentredString(page_w / 2, page_h - 67, "EDUSMART LEARNING PLATFORM")

    # Title
    c.setFillColor(colors.HexColor("#1e293b"))
    c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(page_w / 2, page_h - 145, "CERTIFICATE OF COMPLETION")

    c.setFillColor(colors.HexColor("#64748b"))
    c.setFont("Helvetica", 13)
    c.drawCentredString(page_w / 2, page_h - 180, "This is to proudly certify that")

    # Student Name
    c.setFillColor(colors.HexColor("#1d4ed8"))
    c.setFont("Helvetica-Bold", 28)
    c.drawCentredString(page_w / 2, page_h - 225, student_name)

    c.setStrokeColor(colors.HexColor("#cbd5e1"))
    c.setLineWidth(1)
    c.line(page_w / 2 - 180, page_h - 238, page_w / 2 + 180, page_h - 238)

    c.setFillColor(colors.HexColor("#475569"))
    c.setFont("Helvetica", 13)
    c.drawCentredString(page_w / 2, page_h - 270, "has successfully completed all lessons and requirements for the course")

    # Course Title
    c.setFillColor(colors.HexColor("#0f172a"))
    c.setFont("Helvetica-Bold", 21)
    c.drawCentredString(page_w / 2, page_h - 308, course_title)

    c.setFillColor(colors.HexColor("#6366f1"))
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(
        page_w / 2,
        page_h - 336,
        f"Category: {category_name}   |   Level: {level}   |   Duration: {duration_hours:.1f} Hours",
    )

    # Signatures & Metadata Footer
    y_sig = 115
    c.setStrokeColor(colors.HexColor("#94a3b8"))
    c.line(90, y_sig + 22, 280, y_sig + 22)
    c.line(page_w - 280, y_sig + 22, page_w - 90, y_sig + 22)

    c.setFillColor(colors.HexColor("#1e293b"))
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(185, y_sig + 5, teacher_name)
    c.drawCentredString(page_w - 185, y_sig + 5, "EduSmart Academic Board")

    c.setFillColor(colors.HexColor("#64748b"))
    c.setFont("Helvetica", 10)
    c.drawCentredString(185, y_sig - 10, "Course Instructor")
    c.drawCentredString(page_w - 185, y_sig - 10, f"Issued on {issued_date}")

    c.setFillColor(colors.HexColor("#64748b"))
    c.setFont("Helvetica", 9)
    c.drawCentredString(page_w / 2, 54, f"Verification ID: {certificate_code}  •  EduSmart AI-Powered Learning Platform")

    c.showPage()
    c.save()


def generate_admin_platform_report_pdf(output_path: str, metrics: dict) -> str:
    """Generate a downloadable PDF summary report for administrators."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    c = canvas.Canvas(output_path, pagesize=A4)
    page_w, page_h = A4
    c.setTitle("EduSmart Platform Analytics Report")

    # Header
    c.setFillColor(colors.HexColor("#1d4ed8"))
    c.rect(0, page_h - 85, page_w, 85, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(0.75 * inch, page_h - 45, "EduSmart Platform Analytics Report")
    c.setFont("Helvetica", 10)
    c.drawString(0.75 * inch, page_h - 65, f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")

    y = page_h - 125
    c.setFillColor(colors.HexColor("#0f172a"))
    c.setFont("Helvetica-Bold", 14)
    c.drawString(0.75 * inch, y, "Executive Summary")
    y -= 24

    summary_rows = [
        ("Total Students", str(metrics.get("total_students", 0))),
        ("Total Teachers", str(metrics.get("total_teachers", 0))),
        ("Total Courses (Approved / Pending)", f"{metrics.get('approved_courses', 0)} / {metrics.get('pending_courses', 0)}"),
        ("Total Enrollments", str(metrics.get("total_enrollments", 0))),
        ("Completed Enrollments", str(metrics.get("completed_enrollments", 0))),
        ("Submitted Quiz Attempts", str(metrics.get("total_quiz_attempts", 0))),
        ("Average Quiz Score", f"{metrics.get('avg_quiz_percentage', 0.0):.1f}%"),
        ("Certificates Issued", str(metrics.get("total_certificates", 0))),
    ]

    c.setFont("Helvetica", 11)
    for label, val in summary_rows:
        c.setFillColor(colors.HexColor("#475569"))
        c.drawString(0.85 * inch, y, label)
        c.setFillColor(colors.HexColor("#1e293b"))
        c.setFont("Helvetica-Bold", 11)
        c.drawRightString(page_w - 0.85 * inch, y, val)
        c.setFont("Helvetica", 11)
        c.setStrokeColor(colors.HexColor("#e2e8f0"))
        c.line(0.85 * inch, y - 6, page_w - 0.85 * inch, y - 6)
        y -= 24

    y -= 18
    c.setFillColor(colors.HexColor("#0f172a"))
    c.setFont("Helvetica-Bold", 14)
    c.drawString(0.75 * inch, y, "Top Courses by Enrollment")
    y -= 22

    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(colors.HexColor("#2563eb"))
    c.drawString(0.85 * inch, y, "Course Title")
    c.drawString(4.3 * inch, y, "Category")
    c.drawRightString(page_w - 0.85 * inch, y, "Enrollments")
    y -= 14

    c.setFont("Helvetica", 10)
    for course in metrics.get("top_courses", [])[:10]:
        if y < 80:
            c.showPage()
            y = page_h - 60
        c.setFillColor(colors.HexColor("#1e293b"))
        c.drawString(0.85 * inch, y, (course["title"] or "")[:44])
        c.setFillColor(colors.HexColor("#64748b"))
        c.drawString(4.3 * inch, y, (course["category_name"] or "")[:20])
        c.setFillColor(colors.HexColor("#0f172a"))
        c.drawRightString(page_w - 0.85 * inch, y, str(course["enrollments"]))
        y -= 18

    c.showPage()
    c.save()
    return output_path
