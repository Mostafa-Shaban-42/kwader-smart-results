"use client";

import { useEffect, useState, type FormEvent } from 'react';
import { CalendarDays, Hash, LoaderCircle, UserRound } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { motion } from 'framer-motion';
import { apiRequest, asRecord, Crest, Field, getYears, isRecord, PageFrame, readString, responseData, SiteHeader, Toast } from './shared';

function hasValidStudentRecord(payload: unknown): boolean {
  const rec = isRecord(payload) ? responseData(payload) : {};
  if (!isRecord(rec) || Object.keys(rec).length === 0) return false;
  const studentId = readString(rec, 'student_id', '').trim();
  const studentName = readString(rec, 'student_name', '').trim();
  const hasSubjects =
    (Array.isArray(rec.subjects) && rec.subjects.length > 0) ||
    (isRecord(rec.subjects) && Object.keys(rec.subjects).length > 0);
  return Boolean(studentId || studentName || hasSubjects);
}

export default function StudentLookupPage() {
  const router = useRouter();
  const [studentName, setStudentName] = useState('');
  const [studentId, setStudentId] = useState('');
  const [academicYear, setAcademicYear] = useState('');
  const [years, setYears] = useState<string[]>([]);
  const [loadingYears, setLoadingYears] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [toast, setToast] = useState('');

  useEffect(() => {
    apiRequest('/api/v1/years')
      .then((payload) => setYears(getYears(payload)))
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : 'Academic years could not be loaded.'))
      .finally(() => setLoadingYears(false));
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setToast('');
    if (!studentName.trim() || !studentId.trim() || !academicYear) {
      setError('Please complete all three fields. / يرجى إدخال الاسم ورقم الجلوس والعام الدراسي.');
      return;
    }
    setLoading(true);
    try {
      const payload = await apiRequest('/api/v1/results/lookup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          student_name: studentName.trim(),
          student_id: studentId.trim(),
          academic_year: academicYear,
        }),
      });

      if (!hasValidStudentRecord(payload)) {
        const backendMsg = isRecord(payload) ? readString(asRecord(payload), 'message', '') : '';
        window.sessionStorage.removeItem('kawader_result');
        setError(
          backendMsg ||
            'عذراً، لا يوجد طالب مسجل بهذا الاسم ورقم الجلوس في العام الدراسي المختار. / No matching student result was found.'
        );
        return;
      }

      window.sessionStorage.setItem('kawader_result', JSON.stringify(payload));
      router.push('/student/result');
    } catch (reason: unknown) {
      window.sessionStorage.removeItem('kawader_result');
      setError(reason instanceof Error ? reason.message : 'We could not find that result.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <PageFrame header={<SiteHeader portal="student" />}>
      <section className="relative z-10 mx-auto grid min-h-[calc(100vh-76px)] max-w-[1300px] items-center gap-12 px-6 py-10 lg:grid-cols-[1fr_470px_1fr] lg:px-12">
        <EditorialQuote align="left" />
        <motion.div
          initial={{ opacity: 0, y: 25 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.65 }}
          className="rounded-2xl border border-white/80 bg-white/90 p-7 shadow-[0_18px_50px_rgba(75,38,125,0.1)] backdrop-blur-sm sm:p-9"
        >
          <div className="flex flex-col items-center text-center">
            <Crest size="lg" />
            <div className="mt-6 text-[11px] font-bold uppercase tracking-[0.23em] text-[#4B267D]">Kawader Nursing School</div>
            <div className="mt-1 text-sm text-[#8D7F90]">مدرسة كوادر للتمريض</div>
            <div className="mt-4 h-px w-14 bg-[#C6A15B]" />
            <p className="mt-3 text-[9px] font-semibold uppercase tracking-[0.28em] text-[#A196A4]">
              Education today · Healthier tomorrows
            </p>
          </div>

          <form onSubmit={handleSubmit} className="mt-8 space-y-4">
            <Field icon={<UserRound size={18} />}>
              <input
                value={studentName}
                onChange={(event) => setStudentName(event.target.value)}
                className="h-14 w-full rounded-xl border border-[#E2DCE6] bg-[#FCFBFD] pl-12 pr-4 text-sm text-[#281943] outline-none transition placeholder:text-[#A69BAA] focus:border-[#4B267D] focus:ring-4 focus:ring-[#4B267D]/10"
                placeholder="Student Name / اسم الطالب"
              />
            </Field>

            <Field icon={<Hash size={18} />}>
              <input
                value={studentId}
                onChange={(event) => setStudentId(event.target.value)}
                className="h-14 w-full rounded-xl border border-[#E2DCE6] bg-[#FCFBFD] pl-12 pr-4 text-sm text-[#281943] outline-none transition placeholder:text-[#A69BAA] focus:border-[#4B267D] focus:ring-4 focus:ring-[#4B267D]/10"
                placeholder="Seat Number / رقم الجلوس"
              />
            </Field>

            <Field icon={<CalendarDays size={18} />}>
              <div className="relative">
                <select
                  value={academicYear}
                  onChange={(event) => setAcademicYear(event.target.value)}
                  disabled={loadingYears}
                  className="h-14 w-full appearance-none rounded-xl border border-[#E2DCE6] bg-[#FCFBFD] pl-12 pr-10 text-sm text-[#281943] outline-none transition focus:border-[#4B267D] focus:ring-4 focus:ring-[#4B267D]/10"
                >
                  <option value="">{loadingYears ? 'Loading academic years…' : 'Academic Year / العام الدراسي'}</option>
                  {years.map((year) => (
                    <option key={year} value={year}>
                      {year}
                    </option>
                  ))}
                </select>
                {loadingYears ? (
                  <LoaderCircle className="absolute right-4 top-1/2 -translate-y-1/2 animate-spin text-[#4B267D]" size={17} />
                ) : (
                  <span className="pointer-events-none absolute right-4 top-1/2 -translate-y-1/2 text-[#8D779E]">⌄</span>
                )}
              </div>
            </Field>

            {error && (
              <div className="rounded-xl border border-[#C44747]/20 bg-[#FFF5F5] px-4 py-3 text-center text-xs font-semibold text-[#A32F2F]">
                {error}
              </div>
            )}

            <button
              disabled={loading || loadingYears}
              className="flex h-14 w-full items-center justify-center rounded-xl bg-[#4B267D] text-sm font-bold text-white shadow-[0_10px_22px_rgba(75,38,125,0.22)] transition hover:-translate-y-0.5 hover:bg-[#3D1F68] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? (
                <LoaderCircle className="animate-spin" size={20} />
              ) : (
                <>
                  View Result <span className="ml-3 text-lg">→</span>
                </>
              )}
            </button>
          </form>
        </motion.div>
        <EditorialQuote align="right" />
      </section>
      {error && !loadingYears && (
        <div className="sr-only" aria-live="polite">
          {error}
        </div>
      )}
      {toast && <Toast message={toast} tone="error" onClose={() => setToast('')} />}
    </PageFrame>
  );
}

function EditorialQuote({ align }: { align: 'left' | 'right' }) {
  return (
    <motion.aside
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ delay: 0.35 }}
      className={'hidden max-w-[190px] lg:block ' + (align === 'right' ? 'justify-self-end text-right' : '')}
    >
      <div className="mb-5 text-5xl leading-none text-[#C6A15B]/50">“</div>
      <h2 className="font-serif text-3xl leading-[1.08] text-[#4B267D]">
        {align === 'left' ? 'More Than a Profession — A Kinder Healthier Tomorrow' : 'Nursing is a work of heart.'}
      </h2>
      <div className={'mt-5 h-px w-10 bg-[#C6A15B] ' + (align === 'right' ? 'ml-auto' : '')} />
      <p className="mt-5 text-[9px] font-bold uppercase tracking-[0.25em] text-[#9A8C9C]">
        {align === 'left' ? 'Rooted in a noble past' : 'Care today · A stronger tomorrow'}
      </p>
    </motion.aside>
  );
}