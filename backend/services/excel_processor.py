"""Excel reading using Smart Adaptive Parser. Compatible with all backend services."""
import io
import re
import openpyxl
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
    if val is None or pd.isna(val):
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


def _is_valid_group_label(label: str) -> bool:
    if not label:
        return False
    norm = _norm_header(label)
    if not norm or norm.startswith("unnamed"):
        return False
    if norm in {_norm_header(k) for k in IGNORE_COLUMNS}:
        return False
    if _match_role(label) is not None:
        return False
    if any(k in norm for k in ["المجموع", "النسبه", "التقدير", "رصد درجات", "كشف", "مدرسه", "الاداره"]):
        return False
    return True


def _sheet_to_matrix_and_groups(ws) -> tuple[pd.DataFrame, dict[int, str]]:
    """Reads an openpyxl worksheet and detects parent group headers above the header row."""
    max_row = ws.max_row or 0
    max_col = ws.max_column or 0
    if max_row == 0 or max_col == 0:
        return pd.DataFrame(), {}

    grid = [[None for _ in range(max_col)] for _ in range(max_row)]
    for r in range(1, max_row + 1):
        for c in range(1, max_col + 1):
            grid[r - 1][c - 1] = ws.cell(row=r, column=c).value

    merged_horizontal_spans: dict[tuple[int, int], tuple[int, int, str]] = {}
    for merged_range in ws.merged_cells.ranges:
        top_val = _clean_text(ws.cell(row=merged_range.min_row, column=merged_range.min_col).value)
        if merged_range.min_row == merged_range.max_row and merged_range.max_col > merged_range.min_col and top_val:
            for c in range(merged_range.min_col, merged_range.max_col + 1):
                merged_horizontal_spans[(merged_range.min_row - 1, c - 1)] = (
                    merged_range.min_col - 1,
                    merged_range.max_col - 1,
                    top_val,
                )

    df_raw = pd.DataFrame(grid)
    non_empty_row_indices = [idx for idx in range(len(df_raw)) if not df_raw.iloc[idx].isna().all()]
    if not non_empty_row_indices:
        return pd.DataFrame(), {}

    df_non_empty = df_raw.iloc[non_empty_row_indices].reset_index(drop=True)
    header_rel_idx = _detect_header_row(df_non_empty)
    orig_header_row = non_empty_row_indices[header_rel_idx]

    col_group_map: dict[int, str] = {}
    # Look up to 3 non-empty rows above the detected header row (e.g., row 3 above row 4)
    candidate_orig_rows = [r for r in non_empty_row_indices if r < orig_header_row][-3:]

    for cand_r in reversed(candidate_orig_rows):
        non_empty_in_row = [c for c in range(max_col) if _clean_text(grid[cand_r][c])]
        # Skip banner/title rows that span almost the entire sheet width
        if len(non_empty_in_row) == 1:
            single_c = non_empty_in_row[0]
            span = merged_horizontal_spans.get((cand_r, single_c))
            if span and (span[1] - span[0] + 1) >= max(4, max_col - 2):
                continue

        for col_idx in range(max_col):
            if col_idx in col_group_map:
                continue
            span = merged_horizontal_spans.get((cand_r, col_idx))
            if span:
                start_c, end_c, group_label = span
                if (end_c - start_c + 1) < max(2, max_col - 1) and _is_valid_group_label(group_label):
                    col_group_map[col_idx] = group_label
            else:
                cell_val = _clean_text(grid[cand_r][col_idx])
                if cell_val and _is_valid_group_label(cell_val):
                    col_group_map[col_idx] = cell_val

    return df_raw, col_group_map


def _smart_parse_sheet(
    df_raw: pd.DataFrame,
    forced_year: str | None = None,
    col_group_map: dict[int, str] | None = None,
) -> tuple[pd.DataFrame, dict[str, float], bool, list[str]]:
    df_raw = df_raw.dropna(how="all").reset_index(drop=True)
    if df_raw.empty:
        return pd.DataFrame(), {}, False, []

    header_idx = _detect_header_row(df_raw)
    raw_headers = [_clean_text(v) for v in df_raw.iloc[header_idx].tolist()]
    data_df = df_raw.iloc[header_idx + 1:].copy().reset_index(drop=True)

    seen_counts: dict[str, int] = {}
    unique_headers = []
    col_name_to_orig_idx: dict[str, int] = {}
    for i, h in enumerate(raw_headers):
        base = h if h else f"col_{i}"
        if base in seen_counts:
            seen_counts[base] += 1
            col_name = f"{base}_{seen_counts[base]}"
        else:
            seen_counts[base] = 0
            col_name = base
        unique_headers.append(col_name)
        col_name_to_orig_idx[col_name] = i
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
                rename_map[col] = "student_name"
                assigned_roles.add("student_name")
                keep_cols.append(col)

    df = data_df[keep_cols].rename(columns=rename_map).copy()
    df = df.dropna(how="all").reset_index(drop=True)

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

    # Detect MAX row in top 3 rows of data_df (handles rows like "10 | 10 | 10" right under headers)
    has_max_row = False
    subject_max_map: dict[str, float] = {}
    max_norm_set = {_norm_header(k) for k in MAX_KEYWORDS}
    rows_to_drop = []

    for idx in range(min(3, len(df))):
        id_cell = _norm_header(df.loc[idx, "student_id"])
        name_cell = _norm_header(df.loc[idx, "student_name"])
        id_is_numeric = False
        try:
            float(id_cell)
            id_is_numeric = True
        except Exception:
            id_is_numeric = False

        # Explicit max label OR row with empty name/id where subject columns contain small max marks
        explicit_max = (
            id_cell in max_norm_set
            or name_cell in max_norm_set
            or "عظمى" in id_cell
            or "عظمى" in name_cell
        )
        implicit_max_row = (
            not name_cell
            and (not id_cell or (id_is_numeric and len(df) > 1))
            and idx == 0
            and len(subject_cols) >= 2
        )

        if explicit_max or implicit_max_row:
            parsed_maxes: dict[str, float] = {}
            valid_max_count = 0
            for s in subject_cols:
                try:
                    val = float(_norm_header(df.loc[idx, s]))
                    if 0 < val <= 200:
                        parsed_maxes[s] = val
                        valid_max_count += 1
                except Exception:
                    pass
            if explicit_max or valid_max_count >= max(2, len(subject_cols) // 2):
                has_max_row = True
                rows_to_drop.append(idx)
                for s in subject_cols:
                    subject_max_map[s] = parsed_maxes.get(s, 100.0)

    if rows_to_drop:
        df = df.drop(index=rows_to_drop).reset_index(drop=True)

    df = df[
        ~(
            df["student_name"].apply(lambda x: _clean_text(x) == "")
            & df["student_id"].apply(lambda x: _clean_text(x) == "")
        )
    ].reset_index(drop=True)

    df["student_id"] = df["student_id"].apply(
        lambda x: re.sub(r"\.0$", "", _clean_text(x))
    )
    df["student_name"] = df["student_name"].apply(_clean_text)
    df["class_name"] = df["class_name"].apply(lambda x: _clean_text(x) or "عام")

    if not has_max_row:
        for s in subject_cols:
            subject_max_map[s] = _infer_max_mark(df[s])

    subject_groups: dict[str, str | None] = {}
    if col_group_map:
        for s in subject_cols:
            orig_idx = col_name_to_orig_idx.get(s)
            subject_groups[s] = col_group_map.get(orig_idx) if orig_idx is not None else None
    else:
        for s in subject_cols:
            subject_groups[s] = None

    ordered_cols = ["student_id", "student_name", "class_name", "academic_year"] + subject_cols
    out_df = df[ordered_cols].copy()
    out_df.attrs["subject_groups"] = subject_groups
    return out_df, subject_max_map, has_max_row, subject_cols


def read_excel(file_bytes: bytes, forced_year: str | None = None) -> tuple[pd.DataFrame, dict[str, float], bool, list[str]]:
    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
    best_result = (pd.DataFrame(), {}, False, [])

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        df_raw, col_group_map = _sheet_to_matrix_and_groups(ws)
        df, max_map, has_max, subjects = _smart_parse_sheet(
            df_raw, forced_year=forced_year, col_group_map=col_group_map
        )
        if not df.empty and len(subjects) > len(best_result[3]):
            best_result = (df, max_map, has_max, subjects)
            if len(subjects) >= 1 and len(df) >= 1:
                break

    if not best_result[0].empty and best_result[3]:
        return best_result

    if _legacy_parse is not None:
        df_raw = pd.read_excel(io.BytesIO(file_bytes), engine="openpyxl", header=None)
        return _legacy_parse(df_raw, forced_year=forced_year)

    return best_result


def detect_subjects(df: pd.DataFrame) -> list[str]:
    reserved = {"student_id", "student_name", "class_name", "academic_year"}
    return [c for c in df.columns if c not in reserved]


def df_to_records(df: pd.DataFrame, subjects: list[str], subject_max_map: dict[str, float]) -> list[dict]:
    subject_groups: dict[str, str | None] = df.attrs.get("subject_groups", {}) if hasattr(df, "attrs") else {}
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
            entry = {
                "obtained": obtained,
                "maximum": float(subject_max_map.get(s, 100.0)),
                "absent": is_absent,
            }
            grp = subject_groups.get(s)
            if grp:
                entry["group"] = grp
            subj[s] = entry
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