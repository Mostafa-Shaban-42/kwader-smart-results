"""Student ranking calculation with Top 10 crowns, #1 star, and class ranking."""


def assign_ranking(records: list[dict]) -> list[dict]:
    if not records:
        return []

    # ترتيب الطلاب تنازلياً حسب المجموع الكلي ثم النسبة المئوية
    sorted_records = sorted(
        records,
        key=lambda r: (
            not r.get("is_absent", False),
            float(r.get("total_obtained", 0)),
            float(r.get("percentage", 0)),
        ),
        reverse=True,
    )

    total_present = sum(1 for r in sorted_records if not r.get("is_absent", False))
    current_rank = 0
    last_score = None
    position = 0

    for rec in sorted_records:
        rec["total_students"] = len(sorted_records)
        if rec.get("is_absent", False):
            rec["rank"] = None
            rec["student_rank"] = None
            rec["visual_badge"] = {"has_crown": False, "has_star": False, "tier": "absent"}
            continue

        position += 1
        score = round(float(rec.get("total_obtained", 0)), 2)

        # تطبيق قاعدة تساوي المجموع
        if score != last_score:
            current_rank = position
            last_score = score

        rec["rank"] = current_rank
        rec["student_rank"] = current_rank

        is_first = current_rank == 1
        is_top_10 = current_rank <= 10

        rec["visual_badge"] = {
            "has_crown": is_top_10,
            "has_star": is_first,
            "tier": "gold_star" if is_first else ("top_10_crown" if is_top_10 else "standard"),
        }

    # حساب الترتيب داخل الفصل (إن وجد حقل class_name أو classroom)
    classes: dict[str, list[dict]] = {}
    for r in sorted_records:
        cls = r.get("class_name") or r.get("classroom") or "عام"
        classes.setdefault(cls, []).append(r)

    for cls, cls_list in classes.items():
        c_rank = 0
        c_last = None
        c_pos = 0
        for r in cls_list:
            if r.get("is_absent", False):
                r["class_rank"] = None
                continue
            c_pos += 1
            sc = round(float(r.get("total_obtained", 0)), 2)
            if sc != c_last:
                c_rank = c_pos
                c_last = sc
            r["class_rank"] = c_rank

    return sorted_records