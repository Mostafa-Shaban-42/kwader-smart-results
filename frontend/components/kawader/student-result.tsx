"use client";

import React, { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { Award, BookOpen, Crown, Layers, Printer, Star, UserRound } from 'lucide-react';
import { motion } from 'framer-motion';
import { asRecord, Crest, isRecord, readArray, readBoolean, readNumber, readString, responseData, SiteHeader, PageFrame } from './shared';
import type { JsonRecord } from './shared';

type SubjectSection = {
  group: string | null;
  items: JsonRecord[];
};

function safeParseStoredResult(): JsonRecord | null {
  try {
    if (typeof window === 'undefined' || !window.sessionStorage) return null;
    const raw = window.sessionStorage.getItem('kawader_result');
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    if (!isRecord(parsed)) return null;
    const data = responseData(parsed as JsonRecord);
    return isRecord(data) && Object.keys(data).length > 0 ? data : null;
  } catch {
    return null;
  }
}

export default function StudentResultPage() {
  const [result, setResult] = useState<JsonRecord | null>(null);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    setResult(safeParseStoredResult());
    setHydrated(true);
  }, []);

  if (!hydrated) {
    return (
      <PageFrame header={<SiteHeader portal="student" />}>
        <div className="relative z-10 mx-auto flex min-h-[calc(100vh-76px)] max-w-xl flex-col items-center justify-center px-6 text-center">
          <div className="rounded-full bg-[#F0EAF7] p-4 text-[#4B267D]"><Award size={28} /></div>
          <h1 className="mt-5 font-serif text-3xl text-[#30174D]">Loading transcript…</h1>
        </div>
      </PageFrame>
    );
  }

  if (!result) {
    return (
      <PageFrame header={<SiteHeader portal="student" />}>
        <div className="relative z-10 mx-auto flex min-h-[calc(100vh-76px)] max-w-xl flex-col items-center justify-center px-6 text-center">
          <div className="rounded-full bg-[#F0EAF7] p-4 text-[#4B267D]"><Award size={28} /></div>
          <h1 className="mt-5 font-serif text-4xl text-[#30174D]">Your transcript is ready after a lookup</h1>
          <p className="mt-3 text-sm text-[#756A80]">Start a new search to view an official result.</p>
          <Link href="/student" className="mt-7 rounded-full bg-[#4B267D] px-6 py-3 text-sm font-bold text-white">New Search</Link>
        </div>
      </PageFrame>
    );
  }

  return <Transcript result={result} />;
}

function Transcript({ result }: { result: JsonRecord }) {
  const subjects = useMemo(() => {
    try {
      const rawSubjects = result.subjects;
      if (Array.isArray(rawSubjects)) {
        return rawSubjects.map((item: unknown) => asRecord(item));
      }
      if (isRecord(rawSubjects)) {
        return Object.entries(rawSubjects).map(([subjectName, details]) => {
          const d = asRecord(details);
          const isAbsent = readBoolean(d, 'absent') || readString(d, 'status').toLowerCase() === 'absent';
          const obtained = readNumber(d, 'obtained', readNumber(d, 'obtained_marks', 0));
          const maximum = readNumber(d, 'maximum', readNumber(d, 'max_marks', 100));
          const rawStatus = readString(d, 'status', '');
          const groupName = readString(d, 'group', '');
          const isSubPassed = !isAbsent && (rawStatus.toLowerCase() === 'passed' || (rawStatus === '' && obtained >= maximum * 0.5));
          const displayStatus = isAbsent
            ? 'Absent / غائب'
            : isSubPassed
              ? 'Passed / ناجح'
              : 'Failed / راسب';
          return {
            subject: subjectName,
            group: groupName || undefined,
            maximum,
            obtained: isAbsent ? 'غ' : obtained,
            status: displayStatus,
            grade: displayStatus,
          };
        });
      }
      return readArray(result, 'subjects').map((item: unknown) => asRecord(item));
    } catch {
      return [];
    }
  }, [result]);

  const subjectSections = useMemo<SubjectSection[]>(() => {
    const sections: SubjectSection[] = [];
    const groupIndexMap = new Map<string, number>();

    subjects.forEach((subj) => {
      const grp = readString(subj, 'group', '').trim();
      if (grp) {
        const existingIdx = groupIndexMap.get(grp);
        if (existingIdx !== undefined) {
          sections[existingIdx].items.push(subj);
        } else {
          groupIndexMap.set(grp, sections.length);
          sections.push({ group: grp, items: [subj] });
        }
      } else {
        sections.push({ group: null, items: [subj] });
      }
    });

    return sections;
  }, [subjects]);

  const badge = asRecord(result.visual_badge);
  const motivation = asRecord(result.motivation);
  const advisor = asRecord(result.ai_advisor);
  const totalObtained = firstNumber(result, ['total_obtained', 'obtained_marks']);
  const totalMaximum = firstNumber(result, ['total_maximum', 'maximum_marks']);
  const percentage = firstNumber(result, ['percentage', 'total_percentage']);

  const gradeText = readString(result, 'grade', '');
  const isAbsentOverall = readBoolean(result, 'is_absent') || gradeText.toLowerCase() === 'absent';
  const passed = !isAbsentOverall && percentage >= 50;

  const computedGradeAr =
    percentage >= 90 ? 'ممتاز' :
    percentage >= 80 ? 'جيد جداً' :
    percentage >= 65 ? 'جيد' :
    percentage >= 50 ? 'مقبول' : 'راسب';
  const rawGradeAr = readString(result, 'grade_ar', '');
  const gradeArText = passed
    ? (!rawGradeAr || rawGradeAr.includes('راسب') ? computedGradeAr : rawGradeAr)
    : rawGradeAr;

  const studentName = readString(result, 'student_name', 'Student');
  const rank = readString(result, 'rank', '—');
  const statusLabel = isAbsentOverall
    ? 'Absent / غائب'
    : passed
      ? 'Passed / ناجح' + (gradeArText ? ' (' + gradeArText + ')' : '')
      : 'Failed / راسب';

  const renderedRows: React.ReactNode[] = [];
  let runningRowNumber = 0;

  subjectSections.forEach((section, secIdx) => {
    if (section.group) {
      const groupMax = section.items.reduce(
        (sum, item) => sum + readNumber(item, 'max_marks', readNumber(item, 'maximum', 0)),
        0
      );
      const groupObt = section.items.reduce((sum, item) => {
        const rawObt = readString(item, 'obtained_marks', readString(item, 'obtained', '0'));
        const num = Number(rawObt);
        return sum + (Number.isFinite(num) ? num : 0);
      }, 0);

      renderedRows.push(
        <tr key={`group-${secIdx}-${section.group}`} className="border-b border-[#DCCFDF] bg-[#F5F0FA]">
          <td colSpan={2} className="px-3 py-2.5">
            <div className="flex items-center gap-2 text-xs font-bold text-[#4B267D]">
              <Layers size={14} className="text-[#C6A15B]" />
              <span>{section.group}</span>
              <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold text-[#6E568A]">
                {section.items.length} branches
              </span>
            </div>
          </td>
          <td className="px-2 py-2.5 text-xs font-bold tabular-nums text-[#4B267D]">{groupMax}</td>
          <td className="px-2 py-2.5 text-xs font-bold tabular-nums text-[#4B267D]">{groupObt}</td>
          <td className="px-2 py-2.5 text-[11px] font-semibold text-[#756A80]">Group summary</td>
        </tr>
      );

      section.items.forEach((subject, itemIdx) => {
        const currentIdx = runningRowNumber;
        runningRowNumber += 1;
        const subName = readString(subject, 'subject', readString(subject, 'name', 'Subject'));
        renderedRows.push(
          <SubjectRow
            key={`group-${secIdx}-${subName}-${itemIdx}`}
            subject={subject}
            index={currentIdx}
            nested
          />
        );
      });
    } else {
      section.items.forEach((subject, itemIdx) => {
        const currentIdx = runningRowNumber;
        runningRowNumber += 1;
        const subName = readString(subject, 'subject', readString(subject, 'name', 'Subject'));
        renderedRows.push(
          <SubjectRow
            key={`indep-${secIdx}-${subName}-${itemIdx}`}
            subject={subject}
            index={currentIdx}
            nested={false}
          />
        );
      });
    }
  });

  return (
    <PageFrame header={<SiteHeader portal="student" />} className="print:bg-white">
      <div className="relative z-10 mx-auto grid max-w-[1400px] gap-7 px-5 py-8 lg:grid-cols-[210px_1fr] lg:px-10">
        <aside className="hidden lg:block print:hidden">
          <div className="sticky top-8 rounded-2xl border border-[#DED4E3] bg-white/65 p-4">
            <div className="mb-6 px-3 text-[9px] font-bold uppercase tracking-[0.25em] text-[#9B8A66]">Student space</div>
            <ResultNav active="Academic Results" />
            <button type="button" onClick={() => document.getElementById('advisor')?.scrollIntoView({ behavior: 'smooth' })} className="result-nav">AI Study Advisor</button>
            <button type="button" onClick={() => window.print()} className="result-nav"><Printer size={15} /> Print Transcript</button>
            <Link href="/student" className="result-nav">New Search</Link>
          </div>
        </aside>

        <motion.article initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="print:shadow-none overflow-hidden rounded-2xl bg-white shadow-[0_14px_45px_rgba(75,38,125,0.1)]">
          <div className="relative overflow-hidden bg-[linear-gradient(110deg,#321653,#4B267D)] px-7 py-7 text-white sm:px-10">
            <div className="absolute bottom-0 left-0 right-0 h-3 opacity-70" style={{ backgroundImage: 'linear-gradient(45deg, transparent 42%, #C6A15B 43%, #C6A15B 50%, transparent 51%), linear-gradient(-45deg, transparent 42%, #C6A15B 43%, #C6A15B 50%, transparent 51%)', backgroundSize: '20px 20px' }} />
            <div className="relative flex items-center gap-4">
              <Crest size="sm" light />
              <div className="flex-1 text-center">
                <div className="font-serif text-2xl tracking-[0.16em] sm:text-3xl">KAWADER</div>
                <div className="mt-1 text-[10px] font-bold uppercase tracking-[0.3em] text-[#E6CA88]">Nursing School</div>
                <div className="mt-2 text-[9px] uppercase tracking-[0.26em] text-white/70">Knowledge · Care · A healthier tomorrow</div>
              </div>
              <div className="hidden w-12 sm:block" />
            </div>
          </div>

          <div className="border-b border-[#E7E0E7] px-7 py-7 sm:px-10">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="text-[10px] font-bold uppercase tracking-[0.25em] text-[#9B8A66]">Official academic transcript</div>
                <h1 className="mt-2 font-serif text-3xl text-[#30174D] sm:text-4xl">Student Academic Result</h1>
              </div>
              <div className="rounded-xl bg-[#F7F3FA] px-4 py-3 text-right">
                <div className="text-[9px] font-bold uppercase tracking-[0.18em] text-[#93859A]">Issued on</div>
                <div className="mt-1 text-sm font-bold tabular-nums text-[#4B267D]">{new Date().toLocaleDateString('en-GB')}</div>
              </div>
            </div>

            <div className="mt-8 grid gap-5 sm:grid-cols-4">
              <div className="flex items-center gap-3 sm:col-span-2">
                <div className="relative flex h-14 w-14 items-center justify-center rounded-full bg-[#F0EAF7] text-[#4B267D]">
                  {readBoolean(badge, 'has_star') && <Star className="absolute -top-5 fill-[#C6A15B] text-[#C6A15B]" size={16} />}
                  {readBoolean(badge, 'has_crown') && <Crown className="absolute -top-4 fill-[#C6A15B] text-[#C6A15B]" size={18} />}
                  <UserRound size={26} />
                </div>
                <div>
                  <div className="text-[9px] font-bold uppercase tracking-[0.18em] text-[#A095A4]">Student name</div>
                  <div className="mt-1 text-base font-bold text-[#30174D]">{studentName}</div>
                </div>
              </div>
              <Meta label="Seat number" value={readString(result, 'student_id', '—')} />
              <Meta label="Academic year" value={readString(result, 'academic_year', '—')} />
              <Meta label="School rank" value={rank + ' / ' + readString(result, 'total_students', '—')} />
            </div>
          </div>

          <div className="px-7 py-7 sm:px-10">
            <div className="mb-5 flex items-center justify-between">
              <h2 className="font-serif text-2xl text-[#30174D]">Subjects & grades</h2>
              <div className="text-[10px] font-bold uppercase tracking-[0.2em] text-[#9B8A66]">Verified record</div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[620px] border-collapse text-left">
                <thead>
                  <tr className="border-b border-[#DCCFDF] text-[10px] font-bold uppercase tracking-[0.12em] text-[#8D7F90]">
                    <th className="pb-3 pl-3">#</th>
                    <th className="pb-3">Subject</th>
                    <th className="pb-3">Max. Marks</th>
                    <th className="pb-3">Obtained Marks</th>
                    <th className="pb-3">Grade / status</th>
                  </tr>
                </thead>
                <tbody>
                  {renderedRows.length ? (
                    renderedRows
                  ) : (
                    <tr>
                      <td colSpan={5} className="py-10 text-center text-sm text-[#978B9C]">
                        No subject details were returned for this record.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div className="grid gap-8 border-t border-[#E7E0E7] bg-[#FCFBFD] px-7 py-8 sm:grid-cols-[180px_1fr_1fr] sm:px-10">
            <ScoreRing percentage={percentage} totalObtained={totalObtained} totalMaximum={totalMaximum} />
            <div>
              <div className={'inline-flex rounded-full px-4 py-2 text-xs font-bold ' + (passed ? 'bg-[#E8F7EF] text-[#23865A]' : 'bg-[#FFF0F0] text-[#C44747]')}>
                {statusLabel}
              </div>
              <h3 className="mt-4 font-serif text-2xl text-[#30174D]">
                {readString(motivation, 'title', passed ? 'Well done, keep caring.' : 'Your next chapter starts here.')}
              </h3>
              <p className="mt-2 text-sm leading-6 text-[#756A80]">
                {readString(motivation, 'message', 'Every thoughtful step in learning becomes a kinder step in care.')}
              </p>
              <div id="advisor" className="mt-5 rounded-xl border border-[#C6A15B]/45 bg-[#FBF7ED] p-4">
                <div className="flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.16em] text-[#9B8A66]">
                  <BookOpen size={14} /> AI Academic Advisor
                </div>
                <p className="mt-2 text-xs leading-5 text-[#675B76]">
                  {readString(advisor, 'ai_recommendation', 'Continue building strong foundations through focused practice and reflection.')}
                </p>
              </div>
            </div>
            <div className="flex flex-col justify-center border-t border-[#E3DCE5] pt-7 sm:border-l sm:border-t-0 sm:pl-8">
              <div className="font-serif text-3xl leading-tight text-[#4B267D]">“Caring for People Builds Stronger Nations”</div>
              <div className="mt-4 text-[10px] font-bold uppercase tracking-[0.2em] text-[#9B8A66]">Kawader Nursing School</div>
            </div>
          </div>

          <div className="flex justify-center border-t border-[#E7E0E7] px-7 py-7 print:hidden">
            <button type="button" onClick={() => window.print()} className="inline-flex items-center rounded-full bg-[#4B267D] px-7 py-3 text-sm font-bold text-white shadow-[0_10px_20px_rgba(75,38,125,0.2)] transition hover:-translate-y-0.5">
              <Printer size={16} className="mr-2" /> Download / Print Result
            </button>
          </div>
        </motion.article>
      </div>
    </PageFrame>
  );
}

function ResultNav({ active }: { active: string }) {
  return <div className="result-nav active"><BookOpen size={15} />{active}</div>;
}
function Meta({ label, value }: { label: string; value: string }) {
  return <div><div className="text-[9px] font-bold uppercase tracking-[0.18em] text-[#A095A4]">{label}</div><div className="mt-1 text-sm font-semibold text-[#4B267D]">{value}</div></div>;
}
function SubjectRow({ subject, index, nested = false }: { subject: JsonRecord; index: number; nested?: boolean }) {
  const grade = readString(subject, 'grade', readString(subject, 'status', '—'));
  const good = /excellent|very good|passed|ناجح/i.test(grade);
  const failed = /fail|راسب|absent|غائب/i.test(grade);
  return (
    <tr
      className={
        'border-b border-[#EEE9F0] text-sm text-[#584D64] ' +
        (nested ? 'bg-[#FCFBFD]' : 'even:bg-[#FCFBFD]')
      }
    >
      <td className="py-4 pl-3 text-[#9B8A9F]">{index + 1}</td>
      <td className={'py-4 font-semibold text-[#30174D] ' + (nested ? 'pl-6' : '')}>
        {nested && <span className="mr-2 inline-block h-1.5 w-1.5 rounded-full bg-[#C6A15B] align-middle" />}
        {readString(subject, 'subject', readString(subject, 'name', 'Subject'))}
      </td>
      <td className="py-4 tabular-nums">{readString(subject, 'max_marks', readString(subject, 'maximum', '—'))}</td>
      <td className="py-4 tabular-nums">{readString(subject, 'obtained_marks', readString(subject, 'obtained', '—'))}</td>
      <td className="py-4">
        <span className={'rounded-full px-3 py-1 text-[10px] font-bold ' + (good ? 'bg-[#E8F7EF] text-[#23865A]' : failed ? 'bg-[#FFF0F0] text-[#C44747]' : 'bg-[#FFF2D6] text-[#9A6A17]')}>
          {grade}
        </span>
      </td>
    </tr>
  );
}
function ScoreRing({ percentage, totalObtained, totalMaximum }: { percentage: number; totalObtained: number; totalMaximum: number }) {
  const radius = 46;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - Math.min(100, Math.max(0, percentage)) / 100 * circumference;
  return (
    <div className="flex flex-col items-center">
      <div className="relative h-36 w-36">
        <svg className="h-full w-full -rotate-90">
          <circle cx="72" cy="72" r={radius} fill="none" stroke="#E9E2EF" strokeWidth="9" />
          <motion.circle initial={{ strokeDashoffset: circumference }} animate={{ strokeDashoffset: offset }} transition={{ duration: 1.3, ease: 'easeOut' }} cx="72" cy="72" r={radius} fill="none" stroke="#4B267D" strokeWidth="9" strokeLinecap="round" strokeDasharray={circumference} />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="font-serif text-3xl text-[#4B267D]">{percentage}%</span>
          <span className="text-[9px] uppercase tracking-[0.12em] text-[#9A8F9E]">Total</span>
        </div>
      </div>
      <div className="mt-3 text-xs font-semibold text-[#756A80]">{totalObtained} / {totalMaximum}</div>
    </div>
  );
}
function firstNumber(record: JsonRecord, keys: string[]): number {
  for (const key of keys) {
    const value = readNumber(record, key, -1);
    if (value >= 0) return value;
  }
  return 0;
}