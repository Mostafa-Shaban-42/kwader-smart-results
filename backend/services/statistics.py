"""Comprehensive school analytics, historical comparison, and AI Academic Advisor."""
import statistics as stats
from typing import Any, Optional


def _get_grade_info(percentage: float, passed: bool, is_absent: bool) -> tuple[str, str]:
    if is_absent:
        return "Absent", "غائب"
    if not passed:
        return "Fail", "راسب"
    if percentage >= 90:
        return "Excellent", "ممتاز"
    if percentage >= 80:
        return "Very Good", "جيد جداً"
    if percentage >= 65:
        return "Good", "جيد"
    if percentage >= 50:
        return "Pass", "مقبول"
    return "Fail", "راسب"


def calculate_result(record: dict) -> dict:
    """متوافق تماماً مع دالة الحساب الأصلية في main.py"""
    subjects = record.get("subjects", {})
    total_obtained = 0.0
    total_maximum = 0.0
    failed_subjects = []
    absent_subjects = 0

    for sub_name, sub_val in subjects.items():
        if isinstance(sub_val, dict):
            obtained = sub_val.get("obtained", 0)
            maximum = float(sub_val.get("maximum", 100))
            pass_mark = float(sub_val.get("pass_mark", maximum * 0.5))
            is_sub_absent = sub_val.get("absent", False) or str(obtained).strip() in ["غ", "غائب", "absent", "None"]

            total_maximum += maximum
            if is_sub_absent:
                absent_subjects += 1
                sub_val["status"] = "absent"
            else:
                num_obt = float(obtained)
                total_obtained += num_obt
                if num_obt < pass_mark:
                    failed_subjects.append(sub_name)
                    sub_val["status"] = "failed"
                else:
                    sub_val["status"] = "passed"
                sub_val["percentage"] = round((num_obt / maximum) * 100, 1) if maximum > 0 else 0.0

    is_absent = len(subjects) > 0 and absent_subjects == len(subjects)
    percentage = round((total_obtained / total_maximum) * 100, 2) if (total_maximum > 0 and not is_absent) else 0.0
    passed = (not is_absent) and (percentage >= 50.0)
    grade, grade_ar = _get_grade_info(percentage, passed, is_absent)

    record["total_obtained"] = round(total_obtained, 2)
    record["total_maximum"] = round(total_maximum, 2)
    record["percentage"] = percentage
    record["passed"] = passed
    record["is_absent"] = is_absent
    record["failed_subjects"] = failed_subjects
    record["is_full_mark"] = (not is_absent) and (round(total_obtained, 2) >= round(total_maximum, 2)) and total_maximum > 0
    record["grade"] = grade
    record["grade_ar"] = grade_ar
    return record


def year_statistics(records: list[dict]) -> dict:
    """متوافق مع دالة الإحصائيات الأصلية في main.py"""
    if not records:
        return {"count": 0, "average": 0, "highest": 0, "lowest": 0, "pass_rate": 0}

    present = [r for r in records if not r.get("is_absent", False)]
    if not present:
        return {"count": len(records), "average": 0, "highest": 0, "lowest": 0, "pass_rate": 0}

    pcts = [float(r.get("percentage", 0)) for r in present]
    passed = [r for r in present if r.get("passed", r.get("percentage", 0) >= 50)]

    return {
        "count": len(records),
        "present_count": len(present),
        "absent_count": len(records) - len(present),
        "passed_count": len(passed),
        "failed_count": len(present) - len(passed),
        "average": round(stats.mean(pcts), 2),
        "highest": round(max(pcts), 2),
        "lowest": round(min(pcts), 2),
        "pass_rate": round((len(passed) / len(present)) * 100, 2),
        "fail_rate": round(((len(present) - len(passed)) / len(present)) * 100, 2),
        "full_mark_count": sum(1 for r in present if r.get("is_full_mark", False)),
    }


def grade_distribution(records: list[dict]) -> dict:
    """توزيع الدرجات حسب الفئات الـ 5 المطلوبة"""
    present = [r for r in records if not r.get("is_absent", False)]
    pcts = [float(r.get("percentage", 0)) for r in present]
    return {
        "90_to_100": sum(1 for p in pcts if p >= 90),
        "80_to_89": sum(1 for p in pcts if 80 <= p < 90),
        "70_to_79": sum(1 for p in pcts if 70 <= p < 80),
        "50_to_69": sum(1 for p in pcts if 50 <= p < 70),
        "below_50": sum(1 for p in pcts if p < 50),
    }


def motivation_for_student(rank: int, total_students: int, percentage: float) -> dict:
    """عبارات تحفيزية مخصصة لكل طالب حسب ترتيبه ودرجته"""
    pct = float(percentage or 0)
    if rank == 1:
        return {
            "badge": "المركز الأول على المدرسة ⭐👑",
            "title": "قمة المجد والتميز! أنت الأول على الدفعة!",
            "message": "إنجاز تاريخي يرفع اسمك واسم عائلتك عالياً. حافظ على هذا التاج الذهبي!",
        }
    if rank and 2 <= rank <= 10:
        return {
            "badge": f"لوحة الشرف - المركز {rank} 👑",
            "title": "أنت ضمن العشرة الأوائل على المدرسة!",
            "message": "أداء استثنائي يضعك في مقدمة المتفوقين، خطوة صغيرة تفصلك عن المركز الأول.",
        }
    if pct >= 90:
        return {
            "badge": "متفوق بمرتبة الشرف",
            "title": "تفوق باهر ومستوى رائع!",
            "message": "درجاتك تعكس اجتهاداً كبيراً، استمر في التألق للمنافسة على المراكز العشرة الأولى.",
        }
    if pct >= 80:
        return {
            "badge": "جيد جداً مرتفع",
            "title": "أداء متميز ومجهود يُشكر!",
            "message": "أنت قريب جداً من قائمة المتفوقين، القليل من التركيز ويصبح التاج من نصيبك.",
        }
    if pct >= 65:
        return {
            "badge": "جيد",
            "title": "نتيجة طيبة وتقدم مستمر!",
            "message": "لديك قدرات رائعة، نظّم وقتك في الفصل القادم لتحقق قفزة كبيرة.",
        }
    if pct >= 50:
        return {
            "badge": "ناجح",
            "title": "مبارك النجاح!",
            "message": "اجتزت المرحلة بنجاح، اجعل هدفك القادم هو التميز والمنافسة على المراكز المتقدمة.",
        }
    return {
        "badge": "يحتاج دعم أكاديمي",
        "title": "لا تستسلم، الفرصة قادمة بقوة!",
        "message": "هذه النتيجة مجرد محطة للتعلم، ابدأ خطة مذاكرة جديدة وستحقق النجاح.",
    }


def ai_student_advisor(student_data: dict, all_results: list[dict]) -> dict:
    """ميزة AI للطالب: تحليل نقاط القوة والضعف مقارنة بمتوسط الدفعة"""
    subjects = student_data.get("subjects", {})
    strengths = []
    weaknesses = []

    for sub_name, sub_val in subjects.items():
        if not isinstance(sub_val, dict) or sub_val.get("status") == "absent":
            continue
        obt = float(sub_val.get("obtained", 0))
        mx = float(sub_val.get("maximum", 100))
        st_pct = (obt / mx) * 100 if mx > 0 else 0

        batch_scores = [
            (float(r["subjects"][sub_name]["obtained"]) / mx) * 100
            for r in all_results
            if sub_name in r.get("subjects", {})
            and isinstance(r["subjects"][sub_name], dict)
            and r["subjects"][sub_name].get("status") != "absent"
            and mx > 0
        ]
        batch_avg = stats.mean(batch_scores) if batch_scores else 0

        if st_pct >= 85 or st_pct > batch_avg + 5:
            strengths.append(f"{sub_name} ({round(st_pct, 1)}%)")
        elif st_pct < 65 or st_pct < batch_avg - 5:
            weaknesses.append(f"{sub_name} ({round(st_pct, 1)}%)")

    if weaknesses:
        advice = f"يرشح لك المساعد الذكي تخصيص وقت إضافي لمراجعة: ({'، '.join(weaknesses)}) لرفع مجموعك الكلي في الاختبار القادم."
    else:
        advice = "أداؤك متوازن ومرتفع في جميع المواد مقارنة بمتوسط دفعتك. حافظ على نفس وتيرة المذاكرة!"

    return {
        "strengths": strengths[:3],
        "focus_areas": weaknesses[:3],
        "ai_recommendation": advice,
    }


def _build_subjects_hierarchy(subjects_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """بناء شجرة هرمية للمواد الأم وتفرعاتها المنبثقة مع إحصائيات المجموعة"""
    sections: list[dict[str, Any]] = []
    group_idx_map: dict[str, int] = {}

    for item in subjects_list:
        grp = (item.get("group") or "").strip()
        if grp:
            if grp in group_idx_map:
                sections[group_idx_map[grp]]["children"].append(item)
            else:
                group_idx_map[grp] = len(sections)
                sections.append({
                    "type": "group",
                    "group": grp,
                    "subject": grp,
                    "children": [item],
                })
        else:
            sections.append({
                "type": "standalone",
                "group": None,
                "subject": item["subject"],
                "children": [],
                **item,
            })

    for sec in sections:
        if sec.get("type") == "group":
            ch = sec["children"]
            avg_pct = round(stats.mean([c["average_percentage"] for c in ch]), 2) if ch else 0.0
            pass_rt = round(stats.mean([c["pass_rate"] for c in ch]), 2) if ch else 0.0
            excelling = sum(int(c.get("excelling_count", 0)) for c in ch)
            sec["average_percentage"] = avg_pct
            sec["pass_rate"] = pass_rt
            sec["excelling_count"] = excelling
            sec["children_count"] = len(ch)

    return sections


def build_full_analytics(
    records: list[dict],
    previous_records: Optional[list[dict]] = None,
    filter_class: str = "all",
    filter_subject: str = "all",
) -> dict[str, Any]:
    """بناء لوحة الإحصائيات الشاملة (6 محاور + AI Insights)"""
    classes_available = sorted(set((r.get("class_name") or r.get("classroom") or "عام") for r in records))

    filtered = records
    if filter_class and filter_class != "all":
        filtered = [r for r in records if (r.get("class_name") or r.get("classroom") or "عام") == filter_class]

    gen = year_statistics(filtered)
    dist = grade_distribution(filtered)
    present = [r for r in filtered if not r.get("is_absent", False)]

    sample_subjects_dict = present[0].get("subjects", {}) if present else (records[0].get("subjects", {}) if records else {})
    all_subjects = list(sample_subjects_dict.keys())
    target_subjects = [filter_subject] if (filter_subject and filter_subject != "all" and filter_subject in all_subjects) else all_subjects

    subjects_list = []
    for sub in target_subjects:
        sub_pcts = []
        sub_raw = []
        sub_passed = 0
        sub_excelling = 0
        sub_group = None
        sample_meta = sample_subjects_dict.get(sub)
        if isinstance(sample_meta, dict):
            sub_group = sample_meta.get("group")

        for r in present:
            s_obj = r.get("subjects", {}).get(sub)
            if isinstance(s_obj, dict) and s_obj.get("status") != "absent":
                if not sub_group and s_obj.get("group"):
                    sub_group = s_obj.get("group")
                obt = float(s_obj.get("obtained", 0))
                mx = float(s_obj.get("maximum", 100))
                pm = float(s_obj.get("pass_mark", mx * 0.5))
                pct = (obt / mx) * 100 if mx > 0 else 0
                sub_raw.append(obt)
                sub_pcts.append(pct)
                if obt >= pm:
                    sub_passed += 1
                if pct >= 90:
                    sub_excelling += 1

        if sub_raw:
            item = {
                "subject": sub,
                "average_score": round(stats.mean(sub_raw), 2),
                "average_percentage": round(stats.mean(sub_pcts), 2),
                "highest_score": max(sub_raw),
                "lowest_score": min(sub_raw),
                "pass_rate": round((sub_passed / len(sub_raw)) * 100, 2),
                "excelling_count": sub_excelling,
            }
            if sub_group:
                item["group"] = sub_group
            subjects_list.append(item)

    hierarchy_list = _build_subjects_hierarchy(subjects_list)

    best_sub = max(subjects_list, key=lambda x: x["average_percentage"])["subject"] if subjects_list else None
    weak_sub = min(subjects_list, key=lambda x: x["average_percentage"])["subject"] if subjects_list else None

    classes_map: dict[str, list[dict]] = {}
    for r in records:
        cls = r.get("class_name") or r.get("classroom") or "عام"
        classes_map.setdefault(cls, []).append(r)

    classes_list = []
    for cls, c_recs in classes_map.items():
        c_stat = year_statistics(c_recs)
        classes_list.append({
            "class_name": cls,
            "total_students": c_stat["count"],
            "average_percentage": c_stat["average"],
            "pass_rate": c_stat["pass_rate"],
            "needs_support": c_stat["pass_rate"] < 75 or c_stat["average"] < 65,
        })
    classes_list.sort(key=lambda x: (x["average_percentage"], x["pass_rate"]), reverse=True)
    for idx, c in enumerate(classes_list):
        c["rank"] = idx + 1

    top_10 = [
        {
            "rank": r.get("rank"),
            "student_id": r.get("student_id"),
            "student_name": r.get("student_name"),
            "class_name": r.get("class_name") or r.get("classroom") or "عام",
            "total_obtained": r.get("total_obtained"),
            "percentage": r.get("percentage"),
        }
        for r in present if r.get("rank") and r.get("rank") <= 10
    ]

    score_freq: dict[float, int] = {}
    for r in present:
        sc = round(float(r.get("total_obtained", 0)), 2)
        score_freq[sc] = score_freq.get(sc, 0) + 1
    tied_count = sum(v for v in score_freq.values() if v > 1)

    improved_count = 0
    declined_subjects = []
    historical_comparison = None

    if previous_records:
        prev_map = {str(r.get("student_id")): r for r in previous_records if not r.get("is_absent", False)}
        for r in present:
            p_rec = prev_map.get(str(r.get("student_id")))
            if p_rec and float(r.get("percentage", 0)) > float(p_rec.get("percentage", 0)):
                improved_count += 1

        prev_stats = year_statistics(previous_records)
        historical_comparison = {
            "previous_average": prev_stats["average"],
            "current_average": gen["average"],
            "average_diff": round(gen["average"] - prev_stats["average"], 2),
            "previous_pass_rate": prev_stats["pass_rate"],
            "current_pass_rate": gen["pass_rate"],
            "pass_rate_diff": round(gen["pass_rate"] - prev_stats["pass_rate"], 2),
            "improved_students_count": improved_count,
        }

        for s_item in subjects_list:
            s_name = s_item["subject"]
            prev_sub_pcts = []
            for pr in previous_records:
                ps = pr.get("subjects", {}).get(s_name)
                if isinstance(ps, dict) and ps.get("status") != "absent":
                    mx = float(ps.get("maximum", 100))
                    if mx > 0:
                        prev_sub_pcts.append((float(ps.get("obtained", 0)) / mx) * 100)
            if prev_sub_pcts:
                p_avg = stats.mean(prev_sub_pcts)
                if s_item["average_percentage"] < p_avg:
                    declined_subjects.append({
                        "subject": s_name,
                        "previous_avg": round(p_avg, 2),
                        "current_avg": s_item["average_percentage"],
                        "drop": round(p_avg - s_item["average_percentage"], 2),
                    })

    ai_insights = []
    if gen["pass_rate"] >= 90:
        ai_insights.append(f"مؤشر ممتاز: نسبة النجاح العامة مرتفعة جداً ({gen['pass_rate']}%) مما يعكس استقرار العملية التعليمية.")
    elif gen["pass_rate"] < 70:
        ai_insights.append(f"تنبيه أكاديمي: نسبة النجاح العامة ({gen['pass_rate']}%) تتطلب خطة دعم عاجلة للطلاب المتعثرين.")

    if weak_sub:
        ai_insights.append(f"توصية المناهج: مادة ({weak_sub}) سجلت أقل متوسط درجات، يُنصح بعقد حصص تقوية إضافية لها.")
    if best_sub:
        ai_insights.append(f"نقطة تميز: مادة ({best_sub}) هي الأعلى تفوقاً بين الطلاب.")

    support_classes = [c["class_name"] for c in classes_list if c["needs_support"]]
    if support_classes:
        ai_insights.append(f"متابعة الفصول: الفصول ({'، '.join(support_classes)}) تحتاج إلى إشراف ومتابعة أكاديمية مكثفة.")

    if historical_comparison and historical_comparison["average_diff"] > 0:
        ai_insights.append(f"تطور إيجابي: ارتفع متوسط درجات الطلاب بمقدار (+{historical_comparison['average_diff']}%) مقارنة بالنتيجة السابقة، وتحسن مستوى ({improved_count}) طالباً.")

    return {
        "count": gen["count"],
        "average": gen["average"],
        "highest": gen["highest"],
        "lowest": gen["lowest"],
        "pass_rate": gen["pass_rate"],
        "general": gen,
        "grade_distribution": dist,
        "subjects": {
            "list": subjects_list,
            "hierarchy": hierarchy_list,
            "best_subject": best_sub,
            "needs_improvement_subject": weak_sub,
            "declined_subjects": declined_subjects,
        },
        "classes": {
            "list": classes_list,
            "classes_needing_support": support_classes,
        },
        "excellence": {
            "top_10": top_10,
            "excelling_count": dist["90_to_100"],
            "improved_students_count": improved_count,
            "tied_students_count": tied_count,
        },
        "historical_comparison": historical_comparison,
        "ai_executive_insights": ai_insights,
        "filters": {
            "classes": classes_available,
            "subjects": all_subjects,
        },
    }