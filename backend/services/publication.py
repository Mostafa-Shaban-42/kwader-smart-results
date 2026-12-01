"""Atomic publication per year. Each year independent with full admin management."""
from datetime import datetime
from fastapi import HTTPException

def create_publication(db, batch_id: str, academic_year: str) -> dict:
    ref = db.collection("publications").document()
    pub = {"id": ref.id, "batch_id": batch_id, "academic_year": academic_year, "status": "draft", "created_at": datetime.utcnow(), "published_at": None, "previous_publication_id": None}
    ref.set(pub)
    return pub

def publish_atomic(db, batch_id: str, records: list[dict], target_year: str | None = None) -> list[str]:
    years = [target_year] if target_year else sorted(set(r["academic_year"] for r in records))
    pub_ids = []
    for year in years:
        prev = get_active_publication(db, year)
        prev_id = prev["id"] if prev else None
        pub = create_publication(db, batch_id, year)
        pub["previous_publication_id"] = prev_id
        batch = db.batch()
        for r in [x for x in records if x["academic_year"] == year]:
            ref = db.collection("results").document(f"{year}{r['student_id']}{pub['id']}")
            batch.set(ref, {**r, "publication_id": pub["id"]})
        batch.commit()
        db.collection("active_publications").document(year).set({"publication_id": pub["id"], "batch_id": batch_id, "activated_at": datetime.utcnow(), "previous_publication_id": prev_id})
        db.collection("publications").document(pub["id"]).update({"status": "published", "published_at": datetime.utcnow(), "previous_publication_id": prev_id})
        pub_ids.append(pub["id"])
    return pub_ids

def get_active_publication(db, academic_year: str):
    doc = db.collection("active_publications").document(academic_year).get()
    if not doc.exists: return None
    pub_doc = db.collection("publications").document(doc.to_dict()["publication_id"]).get()
    return pub_doc.to_dict() if pub_doc.exists else None

def unpublish(db, publication_id: str) -> dict:
    pub_doc = db.collection("publications").document(publication_id).get()
    if not pub_doc.exists: raise ValueError("Publication not found")
    pub = pub_doc.to_dict()
    year = pub["academic_year"]
    prev_id = pub.get("previous_publication_id")
    if prev_id:
        db.collection("active_publications").document(year).set({"publication_id": prev_id, "rolled_back_from": publication_id, "activated_at": datetime.utcnow()})
    else:
        db.collection("active_publications").document(year).delete()
    db.collection("publications").document(publication_id).update({"status": "unpublished"})
    return {"id": publication_id, "status": "unpublished", "rolled_back_to": prev_id}

def get_publication_status(db, year: str) -> dict:
    pub = get_active_publication(db, year)
    return {"academic_year": year, "published": bool(pub), "publication_id": pub["id"] if pub else None, "published_at": str(pub.get("published_at")) if pub else None}

def get_all_publications(db) -> list:
    """جلب قائمة بكل ملفات النتائج المرفوعة لعرضها في لوحة التحكم"""
    pubs_ref = db.collection("publications").order_by("created_at", direction="DESCENDING").stream()
    publications = []
    for doc in pubs_ref:
        data = doc.to_dict()
        data["id"] = doc.id
        if "created_at" in data and data["created_at"]:
            data["created_at"] = str(data["created_at"])
        if "published_at" in data and data["published_at"]:
            data["published_at"] = str(data["published_at"])
        publications.append(data)
    return publications

def admin_delete_publication(db, publication_id: str) -> dict:
    """حذف أي ملف نتائج وسجلاته المرتبطة من قاعدة البيانات بناءً على طلب الأدمن"""
    pub_ref = db.collection("publications").document(publication_id)
    pub_doc = pub_ref.get()

    if not pub_doc.exists:
        raise HTTPException(status_code=404, detail="عذراً، لم يتم العثور على ملف النتائج المطلوب.")

    pub_data = pub_doc.to_dict()
    year = pub_data.get("academic_year")

    # إزالة الارتباط النشط إذا كان هو المفعل حالياً
    active_doc = db.collection("active_publications").document(year).get()
    if active_doc.exists and active_doc.to_dict().get("publication_id") == publication_id:
        db.collection("active_publications").document(year).delete()

    # حذف نتائج الطلاب المرتبطة بهذا الإصدار على دفعات لتجنب حدود الفايربيز
    results_query = db.collection("results").where("publication_id", "==", publication_id).stream()
    batch = db.batch()
    count = 0
    deleted_count = 0

    for doc in results_query:
        batch.delete(doc.reference)
        count += 1
        deleted_count += 1
        if count == 400:
            batch.commit()
            batch = db.batch()
            count = 0

    if count > 0:
        batch.commit()

    pub_ref.delete()
    return {
        "publication_id": publication_id,
        "deleted_records": deleted_count,
        "message": f"تم حذف ملف النتائج وعدد ({deleted_count}) سجل طالب مرتبطة به بنجاح."
    }