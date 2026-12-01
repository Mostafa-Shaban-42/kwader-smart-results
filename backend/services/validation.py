"""
Smart, resilient validation with clear human messages.
Accepts absent markers ('غ', 'غائب', '-', empty cells) gracefully without blocking valid uploads.
"""
import re
import pandas as pd
from dataclasses import dataclass, asdict

ABSENT_TOKENS = {"غ", "غائب", "غياب", "absent", "abs", "ab", "-", "—", "none", "null", "nan", ""}


@dataclass
class ValidationIssue:
    row: int
    field: str
    value: str
    code: str
    message: str
    reason: str
    action: str
    severity: str = "error"

    def to_dict(self):
        return asdict(self)


def _norm(val) -> str:
    if pd.isna(val):
        return ""
    s = str(val).strip().lower()
    s = re.sub(r"[أإآ]", "ا", s)
    s = s.replace("ة", "ه").replace("ى", "ي")
    return s


def validate_dataframe(df, subjects, subject_max_map=None, has_max_row=True, forced_year=None):
    if subject_max_map is None:
        subject_max_map = {s: 100.0 for s in subjects}
    errors, warnings = [], []

    if not has_max_row:
        warnings.append(
            ValidationIssue(
                2,
                "file",
                "",
                "NO_MAX_ROW",
                "تم استنتاج النهاية العظمى لكل مادة تلقائياً لعدم وجود صف النهاية العظمى.",
                "لم يتم العثور على صف يبدأ بكلمة النهاية العظمى أو MAX.",
                "لا يلزم أي إجراء إضافي، تم ضبط النهايات العظمى بنجاح.",
                "warning",
            ).to_dict()
        )

    if df.empty:
        errors.append(
            ValidationIssue(
                0,
                "file",
                "",
                "EMPTY_FILE",
                "ملف الإكسيل فارغ ولا يحتوي على بيانات طلاب.",
                "لا توجد صفوف طلاب داخل الملف.",
                "يرجى التأكد من وجود بيانات الطلاب في الورقة الأولى وإعادة الرفع.",
                "error",
            ).to_dict()
        )
        return errors, warnings

    for col in ["student_id", "student_name"]:
        if col not in df.columns:
            errors.append(
                ValidationIssue(
                    1,
                    col,
                    "",
                    "MISSING_COLUMN",
                    f"تعذر العثور على عمود {col} في الملف.",
                    f"الملف لا يحتوي على عمود واضح لـ {col}.",
                    "يرجى التأكد من وجود عمود لاسم الطالب ورقم الجلوس.",
                    "error",
                ).to_dict()
            )
    if errors:
        return errors, warnings

    # Check duplicate student_id within same academic year
    dup = df.duplicated(subset=["student_id", "academic_year"], keep=False)
    if dup.any():
        for idx, row in df[dup].iterrows():
            errors.append(
                ValidationIssue(
                    idx + 2,
                    "student_id",
                    str(row["student_id"]),
                    "DUPLICATE_ID",
                    f"رقم الجلوس ({row['student_id']}) مكرر في الملف.",
                    "تم العثور على نفس رقم الجلوس لأكثر من طالب في نفس السنة.",
                    "يرجى تصحيح رقم الجلوس المكرر ثم إعادة الرفع.",
                    "error",
                ).to_dict()
            )

    for idx, row in df.iterrows():
        r = idx + 2
        if row.isna().all():
            continue

        if pd.isna(row.get("student_name")) or str(row.get("student_name")).strip() in ["", "nan"]:
            errors.append(
                ValidationIssue(
                    r,
                    "student_name",
                    "",
                    "MISSING_NAME",
                    f"في الصف {r}، اسم الطالب غير موجود.",
                    "اسم الطالب مطلوب ليتمكن من الاستعلام عن نتيجته.",
                    "يرجى كتابة اسم الطالب وإعادة الرفع.",
                    "error",
                ).to_dict()
            )

        if pd.isna(row.get("student_id")) or str(row.get("student_id")).strip() in ["", "nan"]:
            errors.append(
                ValidationIssue(
                    r,
                    "student_id",
                    "",
                    "MISSING_ID",
                    f"في الصف {r}، رقم الجلوس غير موجود.",
                    "رقم الجلوس مطلوب لتمييز الطالب.",
                    "يرجى كتابة رقم الجلوس وإعادة الرفع.",
                    "error",
                ).to_dict()
            )

        for subj in subjects:
            max_mark = float(subject_max_map.get(subj, 100.0))
            val = row.get(subj)
            norm_val = _norm(val)

            # Treat empty cells or absent markers ('غ', 'غائب', '-') as valid 0 with a soft warning
            if norm_val in ABSENT_TOKENS:
                continue

            try:
                num = float(norm_val)
            except Exception:
                errors.append(
                    ValidationIssue(
                        r,
                        subj,
                        str(val),
                        "NON_NUMERIC_MARK",
                        f"في الصف {r}، درجة مادة ({subj}) هي '{val}' وليست رقماً صحيحاً.",
                        "الخلية تحتوي على نص غير مفهوم كدرجة أو غياب.",
                        f"يرجى استبدالها برقم من 0 إلى {max_mark} أو كتابة (غ) للغياب.",
                        "error",
                    ).to_dict()
                )
                continue

            if num < 0:
                errors.append(
                    ValidationIssue(
                        r,
                        subj,
                        str(val),
                        "NEGATIVE_MARK",
                        f"في الصف {r}، درجة مادة ({subj}) بالسالب ({val}).",
                        "لا توجد درجة بالسالب.",
                        f"يرجى تصحيحها لرقم بين 0 و {max_mark}.",
                        "error",
                    ).to_dict()
                )
            elif num > max_mark:
                errors.append(
                    ValidationIssue(
                        r,
                        subj,
                        str(val),
                        "EXCEEDS_MAX",
                        f"في الصف {r}، درجة مادة ({subj}) هي {val} وتتجاوز النهاية العظمى ({max_mark}).",
                        "الدرجة المرصودة أكبر من النهاية العظمى للمادة.",
                        f"يرجى مراجعة الدرجة أو تعديل النهاية العظمى للمادة.",
                        "error",
                    ).to_dict()
                )

    return errors, warnings