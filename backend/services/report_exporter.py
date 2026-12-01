"""Export executive school analytics to Excel (.xlsx) and PDF."""
import io
import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def export_excel_report(records: list[dict], analytics_data: dict) -> bytes:
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        gen = analytics_data.get("general", {})
        df_gen = pd.DataFrame([
            {"المؤشر": "إجمالي الطلاب", "القيمة": gen.get("count", 0)},
            {"المؤشر": "الناجحون", "القيمة": gen.get("passed_count", 0)},
            {"المؤشر": "الراسبون", "القيمة": gen.get("failed_count", 0)},
            {"المؤشر": "الغائبون", "القيمة": gen.get("absent_count", 0)},
            {"المؤشر": "نسبة النجاح %", "القيمة": gen.get("pass_rate", 0)},
            {"المؤشر": "متوسط الدرجات %", "القيمة": gen.get("average", 0)},
            {"المؤشر": "الحاصلون على الدرجة النهائية", "القيمة": gen.get("full_mark_count", 0)},
        ])
        df_gen.to_excel(writer, sheet_name="ملخص المدرسة", index=False)

        df_sub = pd.DataFrame(analytics_data.get("subjects", {}).get("list", []))
        if not df_sub.empty:
            df_sub.to_excel(writer, sheet_name="إحصائيات المواد", index=False)

        df_cls = pd.DataFrame(analytics_data.get("classes", {}).get("list", []))
        if not df_cls.empty:
            df_cls.to_excel(writer, sheet_name="ترتيب الفصول", index=False)

        rows = []
        for r in sorted(records, key=lambda x: x.get("rank") or 999999):
            row = {
                "الترتيب": r.get("rank") or "غائب",
                "رقم الجلوس": r.get("student_id"),
                "اسم الطالب": r.get("student_name"),
                "الفصل": r.get("class_name") or r.get("classroom") or "عام",
                "المجموع": r.get("total_obtained"),
                "النهاية العظمى": r.get("total_maximum"),
                "النسبة %": r.get("percentage"),
                "التقدير": r.get("grade_ar", ""),
            }
            for s_name, s_val in r.get("subjects", {}).items():
                if isinstance(s_val, dict):
                    row[s_name] = s_val.get("obtained")
            rows.append(row)
        pd.DataFrame(rows).to_excel(writer, sheet_name="كشف النتائج والترتيب", index=False)

    return output.getvalue()


def export_pdf_report(academic_year: str, analytics_data: dict) -> bytes:
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    _, height = A4

    gen = analytics_data.get("general", {})
    dist = analytics_data.get("grade_distribution", {})

    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, height - 50, f"KAWADER NURSING SCHOOL - Analytics Report ({academic_year})")

    c.setFont("Helvetica", 12)
    y = height - 90
    summary_lines = [
        f"Total Students: {gen.get('count', 0)}",
        f"Passed: {gen.get('passed_count', 0)} | Failed: {gen.get('failed_count', 0)} | Absent: {gen.get('absent_count', 0)}",
        f"Pass Rate: {gen.get('pass_rate', 0)}% | Average Score: {gen.get('average', 0)}%",
        f"Highest Score: {gen.get('highest', 0)}% | Lowest Score: {gen.get('lowest', 0)}%",
        f"Full Marks Count: {gen.get('full_mark_count', 0)}",
        "------------------------------------------------------------------",
        "Grade Distribution:",
        f"  90% - 100%: {dist.get('90_to_100', 0)} students",
        f"  80% - 89%:  {dist.get('80_to_89', 0)} students",
        f"  70% - 79%:  {dist.get('70_to_79', 0)} students",
        f"  50% - 69%:  {dist.get('50_to_69', 0)} students",
        f"  Below 50%:  {dist.get('below_50', 0)} students",
    ]
    for line in summary_lines:
        c.drawString(50, y, line)
        y -= 22

    y -= 15
    c.setFont("Helvetica-Bold", 13)
    c.drawString(50, y, "Top 10 Ranked Students:")
    y -= 22
    c.setFont("Helvetica", 11)
    for st in analytics_data.get("excellence", {}).get("top_10", []):
        c.drawString(60, y, f"Rank #{st['rank']} | ID: {st['student_id']} | Score: {st['total_obtained']} ({st['percentage']}%)")
        y -= 18

    c.showPage()
    c.save()
    return buffer.getvalue()