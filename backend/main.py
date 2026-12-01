"""FastAPI entrypoint. Routing + auth + orchestration only."""
import json
import re
import time
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    Query,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from backend.core.config import settings, ALLOWED_ORIGINS, YEARS_CONFIG
from backend.core.security import (
    check_lookup_rate_limit,
    create_token,
    names_match,
    verify_password,
    verify_token,
)
from backend.core.exceptions import bad_request, unauthorized, AppError
from backend.core.years import get_enabled_years
from backend.database.firebase import get_db
from backend.services import (
    excel_processor,
    publication,
    ranking,
    statistics,
    validation,
)
from backend.services.statistics import (
    ai_student_advisor,
    build_full_analytics,
    motivation_for_student,
)
from backend.services.report_exporter import export_excel_report, export_pdf_report
from backend.utils.file_utils import (
    is_allowed_file,
    is_real_excel,
    validate_file_size,
)
from backend.utils.response_utils import (
    GENERIC_NOT_FOUND,
    error_response,
    success,
)

# -----------------------------------------------------------------------------
# Application setup & High-Traffic In-Memory Cache
# -----------------------------------------------------------------------------
app = FastAPI(title=settings.PROJECT_NAME)

origins = list(
    set(
        ALLOWED_ORIGINS
        + [
            settings.FRONTEND_ORIGIN,
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "https://kwader-smart-results-frontend.vercel.app",
        ]
    )
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o for o in origins if o],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cache structure: { academic_year: { "expires_at": float, "pub_id": str, "by_id": dict, "all_results": list, "stats": dict } }
_LOOKUP_CACHE: dict[str, dict] = {}
_CACHE_TTL_SECONDS = 300  # 5 minutes


def clear_lookup_cache(academic_year: str | None = None):
    if academic_year:
        _LOOKUP_CACHE.pop(academic_year, None)
    else:
        _LOOKUP_CACHE.clear()


# -----------------------------------------------------------------------------
# Request schemas and authentication
# -----------------------------------------------------------------------------
class LoginReq(BaseModel):
    email: str
    password: str


class LookupReq(BaseModel):
    student_name: str
    academic_year: str
    student_id: str


def require_admin(authorization: str | None = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise unauthorized()
    return verify_token(authorization.replace("Bearer ", ""))


# -----------------------------------------------------------------------------
# Input normalization
# -----------------------------------------------------------------------------
def normalize_id(v):
    v = str(v or "").strip()
    arabic_digits = "٠١٢٣٤٥٦٧٨٩"
    for i, ch in enumerate(arabic_digits):
        v = v.replace(ch, str(i))
    v = re.sub(r"\D", "", v)
    v = v.lstrip("0") or "0"
    return v


def normalize_name(v):
    v = str(v or "").strip().lower()
    v = re.sub(r"[أإآ]", "ا", v)
    v = v.replace("ة", "ه").replace("ى", "ي")
    v = re.sub(r"[\u064b-\u0652]", "", v)
    v = re.sub(r"\s+", " ", v)
    return v


# -----------------------------------------------------------------------------
# Exception handling
# -----------------------------------------------------------------------------
@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    detail = (
        exc.detail
        if isinstance(exc.detail, dict)
        else {"error_code": "UNKNOWN", "message": str(exc.detail)}
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(detail.get("error_code", "UNKNOWN"), detail.get("message", "Error")),
    )


# -----------------------------------------------------------------------------
# Public endpoints
# -----------------------------------------------------------------------------
@app.get(f"{settings.API_V1_PREFIX}/health")
def health():
    return success({"status": "ok", "school": "KAWADER NURSING SCHOOL"})


@app.get(f"{settings.API_V1_PREFIX}/years")
def years():
    return success({"years": get_enabled_years()})


@app.post(f"{settings.API_V1_PREFIX}/auth/login")
def login(req: LoginReq):
    db = get_db()
    doc = db.collection("admins").document(req.email.lower().strip()).get()
    if not doc.exists or not verify_password(req.password, doc.to_dict().get("password_hash", "")):
        raise unauthorized(
            "INVALID_CREDENTIALS",
            "Dear Sir/Madam, the email or password is incorrect. Please kindly check and try again.",
        )
    return success({"token": create_token(req.email), "email": req.email})


# -----------------------------------------------------------------------------
# Import, validation, and calculation
# -----------------------------------------------------------------------------
@app.post(f"{settings.API_V1_PREFIX}/imports/upload")
async def upload(file: UploadFile = File(...), academic_year: str = Form(""), admin=Depends(require_admin)):
    if not is_allowed_file(file.filename):
        raise bad_request(
            "INVALID_FILE_TYPE",
            "Dear Sir/Madam, please kindly upload an Excel file (.xlsx or .xls) only. Thank you.",
        )
    content = await file.read()
    try:
        validate_file_size(len(content), settings.MAX_UPLOAD_SIZE_MB)
    except ValueError:
        raise bad_request(
            "FILE_TOO_LARGE",
            "Dear Sir/Madam, the file is too large. Please kindly upload a file smaller than 10 MB.",
        )
    if not is_real_excel(content, file.filename):
        raise bad_request(
            "FAKE_EXCEL",
            "Dear Sir/Madam, this file looks like Excel but its content is not a real Excel file. Could you please open it in Excel, save it as .xlsx, and upload again? Thank you.",
        )
    forced_year = academic_year if academic_year in YEARS_CONFIG else None
    try:
        df, subject_max_map, has_max_row, _ = excel_processor.read_excel(content, forced_year=forced_year)
    except Exception:
        raise bad_request(
            "CANNOT_READ_EXCEL",
            "Dear Sir/Madam, we could not read this file. Could you please open it in Excel, save it as .xlsx, and try again? Thank you.",
        )
    subjects = excel_processor.detect_subjects(df)
    if not subjects:
        raise bad_request(
            "NO_SUBJECTS",
            "Dear Sir/Madam, we could not find any subjects in this file. Could you please make sure the file contains at least one subject column? Thank you.",
        )
    errors, warnings = validation.validate_dataframe(df, subjects, subject_max_map, has_max_row, forced_year)
    records = excel_processor.df_to_records(df, subjects, subject_max_map) if not errors else []
    db = get_db()
    batch_ref = db.collection("import_batches").document()
    batch_ref.set(
        {
            "id": batch_ref.id,
            "filename": file.filename,
            "academic_year": forced_year or "mixed",
            "subjects": subjects,
            "subject_max_map": subject_max_map,
            "has_max_row": has_max_row,
            "total_rows": len(df),
            "errors": errors,
            "warnings": warnings,
            "status": "uploaded" if not errors else "failed_validation",
            "records": records,
        }
    )
    return success(
        {
            "batch_id": batch_ref.id,
            "academic_year": forced_year,
            "subjects": subjects,
            "subject_max_map": subject_max_map,
            "has_max_row": has_max_row,
            "total_rows": len(df),
            "errors": errors,
            "warnings": warnings,
            "preview": records[:5],
        },
        message="Dear Sir/Madam, the file was checked successfully. Please kindly review the preview before calculating."
        if not errors
        else "Dear Sir/Madam, there are some small issues in the file. Please kindly review them below.",
    )


@app.post(f"{settings.API_V1_PREFIX}/imports/{{batch_id}}/calculate")
def calculate(batch_id: str, admin=Depends(require_admin)):
    db = get_db()
    doc = db.collection("import_batches").document(batch_id).get()
    if not doc.exists:
        raise bad_request(
            "BATCH_NOT_FOUND",
            "Dear Sir/Madam, this upload was not found. Please kindly upload the file again.",
        )
    data = doc.to_dict()
    if data.get("errors"):
        raise bad_request(
            "VALIDATION_ERRORS",
            "Dear Sir/Madam, please kindly fix the issues in the file first, then calculate again. Thank you.",
        )
    calculated = [statistics.calculate_result(dict(r)) for r in data["records"]]
    ranked = ranking.assign_ranking(calculated)
    stats = {}
    for y in set(r["academic_year"] for r in ranked):
        yr = [r for r in ranked if r["academic_year"] == y]
        stats[y] = {**statistics.year_statistics(yr), "grade_distribution": statistics.grade_distribution(yr)}
    db.collection("import_batches").document(batch_id).update(
        {"records": ranked, "stats_by_year": stats, "status": "calculated"}
    )
    return success({"batch_id": batch_id, "stats_by_year": stats, "count": len(ranked)})


# -----------------------------------------------------------------------------
# One-Click Upload, Calculate & Publish
# -----------------------------------------------------------------------------
@app.post(f"{settings.API_V1_PREFIX}/imports/quick-publish")
async def quick_publish(
    file: UploadFile = File(...),
    academic_year: str = Form(""),
    admin=Depends(require_admin),
):
    """يرفع ملف الإكسيل ويحسب الترتيب وينشر النتيجة في خطوة واحدة ويعيد حالة النشر الخضراء"""
    upload_res = await upload(file=file, academic_year=academic_year, admin=admin)
    parsed_res = (
        json.loads(upload_res.body.decode("utf-8"))
        if hasattr(upload_res, "body")
        else upload_res
    )
    if not parsed_res.get("success"):
        return upload_res

    batch_id = parsed_res["data"]["batch_id"]
    errors = parsed_res["data"].get("errors") or []
    if errors:
        first_err = errors[0]
        err_msg = first_err.get("message") if isinstance(first_err, dict) else str(first_err)
        raise bad_request(
            "VALIDATION_ERRORS",
            f"خطأ في بيانات الإكسيل: {err_msg}",
        )

    calculate(batch_id=batch_id, admin=admin)
    pub_res = publish_batch(batch_id=batch_id, admin=admin)
    pub_data = (
        json.loads(pub_res.body.decode("utf-8"))
        if hasattr(pub_res, "body")
        else pub_res
    )

    clear_lookup_cache(academic_year or None)

    return success(
        {
            "published": True,
            "status": "published",
            "batch_id": batch_id,
            "publication_ids": pub_data.get("data", {}).get("publication_ids", []),
            "total_rows": parsed_res["data"]["total_rows"],
        },
        message="تم رفع الملف وحساب الترتيب ونشر النتائج بنجاح!",
    )


# -----------------------------------------------------------------------------
# Publication management
# -----------------------------------------------------------------------------
@app.post(f"{settings.API_V1_PREFIX}/publications/{{batch_id}}/publish")
def publish_batch(batch_id: str, admin=Depends(require_admin)):
    db = get_db()
    batch = db.collection("import_batches").document(batch_id).get()
    if not batch.exists:
        raise bad_request("BATCH_NOT_FOUND", "Dear Sir/Madam, this upload was not found.")
    data = batch.to_dict()
    if data.get("status") != "calculated":
        raise bad_request(
            "NOT_CALCULATED",
            "Dear Sir/Madam, please kindly calculate the results first, then publish. Thank you.",
        )
    target_year = data.get("academic_year") if data.get("academic_year") != "mixed" else None
    pub_ids = publication.publish_atomic(
        db,
        batch_id,
        data["records"],
        target_year=target_year,
    )
    db.collection("import_batches").document(batch_id).update({"status": "published", "publication_ids": pub_ids})
    clear_lookup_cache(target_year)
    return success({"publication_ids": pub_ids})


@app.get(f"{settings.API_V1_PREFIX}/publications/status")
def pub_status(admin=Depends(require_admin)):
    db = get_db()
    return success({y: publication.get_publication_status(db, y) for y in YEARS_CONFIG})


# -----------------------------------------------------------------------------
# Administrative result management
# -----------------------------------------------------------------------------
@app.get(f"{settings.API_V1_PREFIX}/publications")
def list_all_publications(admin=Depends(require_admin)):
    db = get_db()
    pubs = publication.get_all_publications(db)
    return success(pubs)


@app.delete(f"{settings.API_V1_PREFIX}/publications/{{publication_id}}")
def delete_publication_item(publication_id: str, admin=Depends(require_admin)):
    db = get_db()
    res = publication.admin_delete_publication(db, publication_id)
    clear_lookup_cache()
    return success(res, message="Publication deleted successfully.")


@app.put(f"{settings.API_V1_PREFIX}/results/{{result_id}}")
def update_student_result_score(result_id: str, payload: dict, admin=Depends(require_admin)):
    db = get_db()
    result_ref = db.collection("results").document(result_id)
    doc = result_ref.get()
    if not doc.exists:
        raise bad_request("RESULT_NOT_FOUND", "Student result record not found.")

    update_data = {}
    if "grades" in payload:
        update_data["subjects"] = payload["grades"]
        total_obtained = sum(
            float(subject.get("obtained", 0))
            for subject in payload["grades"].values()
            if isinstance(subject, dict)
        )
        update_data["total_obtained"] = total_obtained

    result_ref.update(update_data)
    clear_lookup_cache(doc.to_dict().get("academic_year"))
    return success({"result_id": result_id}, message="Student result updated successfully.")


# -----------------------------------------------------------------------------
# Student result lookup (Cached for High-Traffic Concurrency)
# -----------------------------------------------------------------------------
def _get_year_lookup_bundle(academic_year: str) -> dict | None:
    now = time.time()
    cached = _LOOKUP_CACHE.get(academic_year)
    if cached and cached["expires_at"] > now:
        return cached

    db = get_db()
    pub = publication.get_active_publication(db, academic_year)
    if not pub:
        return None

    docs = (
        db.collection("results")
        .where("academic_year", "==", academic_year)
        .where("publication_id", "==", pub["id"])
        .stream()
    )
    all_results = [d.to_dict() for d in docs]
    by_id: dict[str, list[dict]] = {}
    for rec in all_results:
        nid = normalize_id(rec.get("student_id"))
        by_id.setdefault(nid, []).append(rec)

    stats = statistics.year_statistics(all_results)
    bundle = {
        "expires_at": now + _CACHE_TTL_SECONDS,
        "pub_id": pub["id"],
        "by_id": by_id,
        "all_results": all_results,
        "stats": stats,
    }
    _LOOKUP_CACHE[academic_year] = bundle
    return bundle


@app.post(f"{settings.API_V1_PREFIX}/results/lookup")
def lookup(req: LookupReq, request: Request):
    ip = request.client.host if request.client else "unknown"
    check_lookup_rate_limit(ip)
    if req.academic_year not in YEARS_CONFIG:
        return success(None, GENERIC_NOT_FOUND)

    bundle = _get_year_lookup_bundle(req.academic_year)
    if not bundle:
        return success(None, GENERIC_NOT_FOUND)

    search_id = normalize_id(req.student_id)
    search_name = normalize_name(req.student_name)
    candidates = bundle["by_id"].get(search_id, [])

    if not candidates:
        return success(None, GENERIC_NOT_FOUND)

    chosen = candidates[0]
    for data in candidates:
        db_name = normalize_name(data.get("student_name", ""))
        db_name_en = normalize_name(data.get("student_name_en", "") or data.get("english_name", ""))
        if (
            names_match(req.student_name, data.get("student_name", ""))
            or search_name == db_name
            or search_name == db_name_en
            or search_name in db_name
            or db_name in search_name
        ):
            chosen = data
            break
    data = chosen

    all_results = bundle["all_results"]
    stats = bundle["stats"]
    real_rank = data.get("rank") or data.get("student_rank") or 0
    total_students = data.get("total_students") or len(all_results)
    motivation = motivation_for_student(real_rank, total_students, data["percentage"])
    ai_advice = ai_student_advisor(data, all_results)

    visual_badge = data.get("visual_badge") or {
        "has_crown": bool(real_rank and real_rank <= 10),
        "has_star": bool(real_rank == 1),
        "tier": "gold_star" if real_rank == 1 else ("top_10_crown" if (real_rank and real_rank <= 10) else "standard"),
    }

    return success(
        {
            "student_name": data["student_name"],
            "student_id": data["student_id"],
            "academic_year": data["academic_year"],
            "class_name": data.get("class_name") or data.get("classroom") or "عام",
            "subjects": data["subjects"],
            "total_obtained": data["total_obtained"],
            "total_maximum": data["total_maximum"],
            "percentage": round(float(data["percentage"]), 1),
            "grade": data["grade"],
            "grade_ar": data.get("grade_ar", ""),
            "passed": data.get("passed", float(data.get("percentage", 0)) >= 50 and data.get("grade") != "Fail"),
            "rank": real_rank,
            "class_rank": data.get("class_rank"),
            "total_students": total_students,
            "batch_average": stats["average"],
            "batch_highest": stats["highest"],
            "visual_badge": visual_badge,
            "motivation": motivation,
            "ai_advisor": ai_advice,
        }
    )


# -----------------------------------------------------------------------------
# Administrative analytics & Export
# -----------------------------------------------------------------------------
@app.get(f"{settings.API_V1_PREFIX}/analytics/{{academic_year}}")
def analytics(
    academic_year: str,
    class_name: str = Query("all"),
    subject: str = Query("all"),
    compare_pub_id: str | None = Query(None),
    admin=Depends(require_admin),
):
    db = get_db()
    pub = publication.get_active_publication(db, academic_year)
    if not pub:
        return success({"count": 0})

    docs = (
        db.collection("results")
        .where("academic_year", "==", academic_year)
        .where("publication_id", "==", pub["id"])
        .stream()
    )
    results = [d.to_dict() for d in docs]

    prev_id = compare_pub_id or pub.get("previous_publication_id")
    previous_results = None
    if prev_id:
        prev_docs = (
            db.collection("results")
            .where("academic_year", "==", academic_year)
            .where("publication_id", "==", prev_id)
            .stream()
        )
        previous_results = [d.to_dict() for d in prev_docs]

    full_stats = build_full_analytics(
        records=results,
        previous_records=previous_results,
        filter_class=class_name,
        filter_subject=subject,
    )
    return success(full_stats)


@app.get(f"{settings.API_V1_PREFIX}/analytics/{{academic_year}}/export")
def export_analytics(
    academic_year: str,
    format: str = Query("excel"),
    admin=Depends(require_admin),
):
    db = get_db()
    pub = publication.get_active_publication(db, academic_year)
    if not pub:
        raise bad_request("NO_ACTIVE_PUBLICATION", "لا توجد نتائج منشورة لهذه السنة الدراسية.")

    docs = (
        db.collection("results")
        .where("academic_year", "==", academic_year)
        .where("publication_id", "==", pub["id"])
        .stream()
    )
    results = [d.to_dict() for d in docs]
    full_stats = build_full_analytics(records=results)

    if format.lower() == "pdf":
        pdf_bytes = export_pdf_report(academic_year, full_stats)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=kwader_report_{academic_year}.pdf"},
        )

    excel_bytes = export_excel_report(results, full_stats)
    return Response(
        content=excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=kwader_report_{academic_year}.xlsx"},
    )