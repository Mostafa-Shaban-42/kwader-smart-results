"""Excel reading using Smart Adaptive Parser. Compatible with all backend services."""
import io
import re
import pandas as pd

try:
    from backend.services.smart_parser import parse_dataframe as _legacy_parse
except Exception:
    _legacy_parse = None

ID_KEYWORDS = {
    "student_id", "id", "code", "seat", "seat_no", "seat_number", "number", "no", "roll",
    "رقم الجلوس", "الجلوس", "كود الطالب", "الكود", "رقم الطالب", "الرقم", "الرقم القومي", "م", "مسلسل"
}
NAME_KEYWORDS = {
    "student_name", "name", "full_name", "student", "pupil",
    "اسم الطالب", "الاسم", "اسم", "الاسم بالكامل", "الاسم رباعي", "الطالب"
}
CLASS_KEYWORDS = {
    "class_name", "class", "classroom", "section", "group", "room",
    "الفصل", "الشعبة", "المجموعة", "القسم", "فصل"
}
YEAR_KEYWORDS = {
    "academic_year", "year", "grade_year", "level",
    "السنة الدراسية", "الفرقة", "الصف", "السنة"
}
MAX_KEYWORDS = {
    "max", "maximum", "full_mark", "full_marks", "total_max",
    "النهاية العظمى", "العظمى", "الدرجة العظمى", "الدرجه العظمي", "نهاية عظمى"
}
IGNORE_COLUMNS = {
    "total", "total_obtained", "total_maximum", "sum", "percentage", "percent", "%",
    "grade", "grade_ar", "rank", "student_rank", "class_rank", "status", "result", "notes", "remarks",
    "المجموع", "المجموع الكلي", "اجمالي", "الإجمالي", "النسبة", "النسبة المئوية",
    "التقدير", "الترتيب", "المركز", "الحالة", "النتيجة", "ملاحظات", "توقيع"
}
ABSENT_TOKENS = {"غ", "غائب", "غياب", "absent", "abs", "ab", "-", "—", "none", "null", "nan", ""}


def _clean_text(val) -> str:
    if pd.isna(val):
        return ""
    s = str(val).strip()
    s = re.sub(r"\s+", " ", s)
    return s


def _norm_header(val) -> str:
    s = _clean_text(val).lower()
    s = re.sub(r"[أإآ]", "ا", s)
    s = s.replace("ة", "ه").replace("ى", "ي")
    s = re.sub(r"[\u064b-\u0652]", "", s)
    return s


def _match_role(col_name: str) -> str | None:
    norm = _norm_header(col_name)
    if not norm or norm.startswith("unnamed"):
        return "ignore"
    if norm in {_norm_header(k) for k in IGNORE_COLUMNS}:
        return "ignore"
    if norm in {_norm_header(k) for k in ID_KEYWORDS}:
        return "student_id"
    if norm in {_norm_header(k) for k in NAME_KEYWORDS}:
        return "student_name"
    if norm in {_norm_header(k) for k in CLASS_KEYWORDS}:
        return "class_name"
    if norm in {_norm_header(k) for k in YEAR_KEYWORDS}:
        return "academic_year"
    # Partial matching for flexible Arabic/English headers
    if any(k in norm for k in ["رقم الجلوس", "كود الطالب", "student_id", "seat"]):
        return "student_id"
    if any(k in norm for k in ["اسم الطالب", "student_name", "full_name"]):
        return "student_name"
    if any(k in norm for k in ["المجموع", "النسبه", "التقدير", "الترتيب", "percentage", "total"]):
        return "ignore"
    return None


def _detect_header_row(df_raw: pd.DataFrame) -> int:
    best_row = 0
    best_score = -1
    limit = min(len(df_raw), 15)
    for r in range(limit):
        row_vals = [_clean_text(v) for v in df_raw.iloc[r].tolist()]
        non_empty = [v for v in row_vals if v]
        if len(non_empty) < 2:
            continue
        score = len(non_empty)
        for v in non_empty:
            role = _match_role(v)
            if role in {"student_id", "student_name"}:
                score += 10
            elif role == "class_name":
                score += 4
        if score > best_score:
            best_score = score
            best_row = r
    return best_row


def _infer_max_mark(series: pd.Series) -> float:
    nums = []
    for v in series.tolist():
        s = _norm_header(v)
        if s in ABSENT_TOKENS:
            continue
        try:
            nums.append(float(s))
        except Exception:
            pass
    if not nums:
        return 100.0
    highest = max(nums)
    if highest <= 20:
        return 20.0
    if highest <= 50:
        return 50.0
    if highest <= 100:
        return 100.0
    if highest <= 150:
        return 150.0
    return float(round(highest))


def _smart_parse_sheet(df_raw: pd.DataFrame, forced_year: str | None = None) -> tuple[pd.DataFrame, dict[str, float], bool, list[str]]:
    df_raw = df_raw.dropna(how="all").reset_index(drop=True)
    if df_raw.empty:
        return pd.DataFrame(), {}, False, []

    header_idx = _detect_header_row(df_raw)
    raw_headers = [_clean_text(v) for v in df_raw.iloc[header_idx].tolist()]
    data_df = df_raw.iloc[header_idx + 1:].copy().reset_index(drop=True)

    # Ensure unique column names
    seen_counts: dict[str, int] = {}
    unique_headers = []
    for i, h in enumerate(raw_headers):
        base = h if h else f"col_{i}"
        if base in seen_counts:
            seen_counts[base] += 1
            unique_headers.append(f"{base}_{seen_counts[base]}")
        else:
            seen_counts[base] = 0
            unique_headers.append(base)
    data_df.columns = unique_headers

    rename_map: dict[str, str] = {}
    keep_cols: list[str] = []
    subject_cols: list[str] = []
    assigned_roles: set[str] = set()

    for col in unique_headers:
        role = _match_role(col)
        if role == "ignore":
            continue
        if role in {"student_id", "student_name", "class_name", "academic_year"} and role not in assigned_roles:
            rename_map[col] = role
            assigned_roles.add(role)
            keep_cols.append(col)
        else:
            # Verify column has at least some numeric or absent values to treat as subject
            sample_vals = data_df[col].dropna().tolist()
            if not sample_vals:
                continue
            numeric_like = 0
            for v in sample_vals:
                s = _norm_header(v)
                if s in ABSENT_TOKENS:
                    numeric_like += 1
                else:
                    try:
                        float(s)
                        numeric_like += 1
                    except Exception:
                        pass
            if numeric_like >= max(1, len(sample_vals) * 0.4):
                subject_cols.append(col)
                keep_cols.append(col)
            elif "student_name" not in assigned_roles:
                # Fallback: text-heavy column becomes student_name if missing
                rename_map[col] = "student_name"
                assigned_roles.add("student_name")
                keep_cols.append(col)

    df = data_df[keep_cols].rename(columns=rename_map).copy()
    df = df.dropna(how="all").reset_index(drop=True)

    # Auto-heal missing student_id or student_name so valid grade sheets never fail
    if "student_name" not in df.columns and "student_id" in df.columns:
        df["student_name"] = df["student_id"].apply(lambda x: f"طالب {_clean_text(x)}")
    if "student_id" not in df.columns:
        df["student_id"] = [str(1001 + i) for i in range(len(df))]
    if "class_name" not in df.columns:
        df["class_name"] = "عام"
    if forced_year:
        df["academic_year"] = forced_year
    elif "academic_year" not in df.columns:
        df["academic_year"] = "first_year"

    # Detect MAX row anywhere in top 3 rows
    has_max_row = False
    subject_max_map: dict[str, float] = {}
    max_norm_set = {_norm_header(k) for k in MAX_KEYWORDS}
    rows_to_drop = []

    for idx in range(min(3, len(df))):
        id_cell = _norm_header(df.loc[idx, "student_id"])
        name_cell = _norm_header(df.loc[idx, "student_name"])
        if id_cell in max_norm_set or name_cell in max_norm_set or "عظمى" in id_cell or "عظمى" in name_cell:
            has_max_row = True
            rows_to_drop.append(idx)
            for s in subject_cols:
                try:
                    val = float(_norm_header(df.loc[idx, s]))
                    subject_max_map[s] = val if val > 0 else 100.0
                except Exception:
                    subject_max_map[s] = 100.0

    if rows_to_drop:
        df = df.drop(index=rows_to_drop).reset_index(drop=True)

    # Drop completely empty name/id rows
    df = df[
        ~(
            df["student_name"].apply(lambda x: _clean_text(x) == "")
            & df["student_id"].apply(lambda x: _clean_text(x) == "")
        )
    ].reset_index(drop=True)

    # Clean IDs and Names
    df["student_id"] = df["student_id"].apply(
        lambda x: re.sub(r"\.0$", "", _clean_text(x))
    )
    df["student_name"] = df["student_name"].apply(_clean_text)
    df["class_name"] = df["class_name"].apply(lambda x: _clean_text(x) or "عام")

    if not has_max_row:
        for s in subject_cols:
            subject_max_map[s] = _infer_max_mark(df[s])

    ordered_cols = ["student_id", "student_name", "class_name", "academic_year"] + subject_cols
    return df[ordered_cols], subject_max_map, has_max_row, subject_cols


def read_excel(file_bytes: bytes, forced_year: str | None = None) -> tuple[pd.DataFrame, dict[str, float], bool, list[str]]:
    excel_file = pd.ExcelFile(io.BytesIO(file_bytes), engine="openpyxl")
    best_result = (pd.DataFrame(), {}, False, [])

    for sheet_name in excel_file.sheet_names:
        df_raw = excel_file.parse(sheet_name=sheet_name, header=None)
        df, max_map, has_max, subjects = _smart_parse_sheet(df_raw, forced_year=forced_year)
        if not df.empty and len(subjects) > len(best_result[3]):
            best_result = (df, max_map, has_max, subjects)
            if len(subjects) >= 1 and len(df) >= 1:
                break

    if not best_result[0].empty and best_result[3]:
        return best_result

    # Fallback to legacy parser if available
    if _legacy_parse is not None:
        df_raw = pd.read_excel(io.BytesIO(file_bytes), engine="openpyxl", header=None)
        return _legacy_parse(df_raw, forced_year=forced_year)

    return best_result


def detect_subjects(df: pd.DataFrame) -> list[str]:
    reserved = {"student_id", "student_name", "class_name", "academic_year"}
    return [c for c in df.columns if c not in reserved]


def df_to_records(df: pd.DataFrame, subjects: list[str], subject_max_map: dict[str, float]) -> list[dict]:
    records = []
    for _, row in df.iterrows():
        if row.isna().all():
            continue
        subj = {}
        for s in subjects:
            raw_val = _norm_header(row.get(s, ""))
            is_absent = raw_val in ABSENT_TOKENS
            if is_absent:
                obtained = 0.0
            else:
                try:
                    obtained = float(raw_val)
                except Exception:
                    obtained = 0.0
            subj[s] = {
                "obtained": obtained,
                "maximum": float(subject_max_map.get(s, 100.0)),
                "absent": is_absent,
            }
        records.append(
            {
                "student_id": str(row["student_id"]).strip(),
                "student_name": str(row["student_name"]).strip(),
                "class_name": str(row.get("class_name", "عام")).strip() or "عام",
                "academic_year": str(row["academic_year"]).strip(),
                "subjects": subj,
                "active": True,
            }
        )
    return records