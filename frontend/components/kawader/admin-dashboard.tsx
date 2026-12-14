"use client";

import React, { useCallback, useEffect, useMemo, useState, type ChangeEvent, type DragEvent } from 'react';
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { BarChart3, Check, ChevronDown, CloudUpload, Download, FileSpreadsheet, Filter, Layers, LoaderCircle, LogOut, Sparkles, UploadCloud, X } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { motion } from 'framer-motion';
import { API_BASE, apiRequest, asRecord, Crest, getYears, isRecord, PageFrame, readArray, readBoolean, readNumber, readString, responseData, SectionKicker, SiteHeader, Toast, type JsonRecord } from './shared';

type SubjectAnalyticsRow = {
  name: string;
  group?: string;
  score: number;
  passRate: number;
};

type SubjectHierarchySection = {
  group: string | null;
  avgScore?: number;
  passRate?: number;
  items: SubjectAnalyticsRow[];
};

export default function AdminDashboardPage() {
  const router = useRouter();
  const [token, setToken] = useState('');
  const [years, setYears] = useState<string[]>([]);
  const [academicYear, setAcademicYear] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [step, setStep] = useState(0);
  const [published, setPublished] = useState(false);
  const [analytics, setAnalytics] = useState<JsonRecord | null>(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(false);
  const [classFilter, setClassFilter] = useState('all');
  const [subjectFilter, setSubjectFilter] = useState('all');
  const [toast, setToast] = useState('');

  const loadAnalytics = useCallback((authToken: string, year: string, cls: string, subj: string) => {
    if (!authToken || !year) return;
    setAnalyticsLoading(true);
    const params = new URLSearchParams({ class_name: cls, subject: subj });
    apiRequest('/api/v1/analytics/' + encodeURIComponent(year) + '?' + params.toString(), {
      headers: { Authorization: 'Bearer ' + authToken },
    })
      .then((payload) => setAnalytics(responseData(payload)))
      .catch((reason: unknown) => setToast(reason instanceof Error ? reason.message : 'Analytics could not be loaded.'))
      .finally(() => setAnalyticsLoading(false));
  }, []);

  useEffect(() => {
    const stored = window.localStorage.getItem('kawader_admin_token');
    if (!stored) {
      router.replace('/admin');
      return;
    }
    setToken(stored);
    apiRequest('/api/v1/years')
      .then((payload) => {
        const nextYears = getYears(payload);
        setYears(nextYears);
        if (nextYears[0]) setAcademicYear(nextYears[0]);
      })
      .catch((reason: unknown) => setToast(reason instanceof Error ? reason.message : 'Academic years could not be loaded.'));
  }, [router]);

  useEffect(() => {
    loadAnalytics(token, academicYear, classFilter, subjectFilter);
  }, [token, academicYear, classFilter, subjectFilter, loadAnalytics]);

  function chooseFile(nextFile: File | undefined) {
    if (!nextFile) return;
    setFile(nextFile);
    setPublished(false);
    setStep(1);
  }
  function clearFile() {
    setFile(null);
    setPublished(false);
    setStep(0);
    const input = document.getElementById('results-file') as HTMLInputElement | null;
    if (input) input.value = '';
  }
  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    chooseFile(event.dataTransfer.files[0]);
  }
  function handleFileInput(event: ChangeEvent<HTMLInputElement>) {
    chooseFile(event.target.files?.[0]);
  }

  async function publishResults() {
    if (!file || !academicYear || !token) {
      setToast('Choose an Excel file and academic year first.');
      return;
    }
    setPublishing(true);
    setStep(2);
    const formData = new FormData();
    formData.append('file', file);
    formData.append('academic_year', academicYear);
    try {
      const payload = await apiRequest('/api/v1/imports/quick-publish', {
        method: 'POST',
        headers: { Authorization: 'Bearer ' + token },
        body: formData,
      });
      const data = responseData(payload);
      if (!readBoolean(data, 'published')) throw new Error('The service did not confirm publication.');
      setPublished(true);
      setStep(3);
      setToast('Results published successfully.');
      loadAnalytics(token, academicYear, classFilter, subjectFilter);
    } catch (reason: unknown) {
      setStep(1);
      setToast(reason instanceof Error ? reason.message : 'Results could not be published.');
    } finally {
      setPublishing(false);
    }
  }

  function logout() {
    window.localStorage.removeItem('kawader_admin_token');
    router.replace('/admin');
  }

  async function exportAnalytics(format: 'excel' | 'pdf') {
    if (!token || !academicYear) return;
    try {
      const response = await fetch(
        API_BASE + '/api/v1/analytics/' + encodeURIComponent(academicYear) + '/export?format=' + format,
        { headers: { Authorization: 'Bearer ' + token } }
      );
      if (!response.ok) throw new Error('The export could not be generated.');
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = 'kawader-analytics-' + academicYear + '.' + (format === 'excel' ? 'xlsx' : 'pdf');
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (reason: unknown) {
      setToast(reason instanceof Error ? reason.message : 'The export could not be generated.');
    }
  }

  const general = useMemo(() => {
    const g = asRecord(analytics?.general);
    if (Object.keys(g).length) return g;
    return analytics ?? {};
  }, [analytics]);

  const excellence = asRecord(analytics?.excellence);
  const subjects = asRecord(analytics?.subjects);
  const filters = asRecord(analytics?.filters);
  const insights = readArray(analytics ?? {}, 'ai_executive_insights');

  const gradeData = useMemo(() => toChartData(analytics?.grade_distribution), [analytics]);

  const subjectRows = useMemo<SubjectAnalyticsRow[]>(
    () =>
      readArray(subjects, 'list')
        .map((item: unknown) => asRecord(item))
        .map((item) => {
          const grp = readString(item, 'group', '').trim();
          return {
            name: readString(item, 'subject', readString(item, 'name', 'Subject')),
            group: grp || undefined,
            score: readNumber(item, 'average_percentage', readNumber(item, 'average', readNumber(item, 'score'))),
            passRate: readNumber(item, 'pass_rate', 0),
          };
        }),
    [subjects]
  );

  const subjectData = useMemo<ChartRow[]>(
    () => subjectRows.map((item) => ({ name: item.name, score: item.score })),
    [subjectRows]
  );

  const subjectHierarchy = useMemo<SubjectHierarchySection[]>(() => {
    const backendHierarchy = readArray(subjects, 'hierarchy');
    if (backendHierarchy.length > 0) {
      return backendHierarchy.map((rawSec: unknown) => {
        const sec = asRecord(rawSec);
        const secType = readString(sec, 'type', '');
        const grp = readString(sec, 'group', '').trim();
        if (secType === 'group' && grp) {
          const children = readArray(sec, 'children').map((c: unknown) => {
            const child = asRecord(c);
            return {
              name: readString(child, 'subject', readString(child, 'name', 'Subject')),
              group: grp,
              score: readNumber(child, 'average_percentage', readNumber(child, 'average', readNumber(child, 'score'))),
              passRate: readNumber(child, 'pass_rate', 0),
            };
          });
          return {
            group: grp,
            avgScore: readNumber(sec, 'average_percentage', 0),
            passRate: readNumber(sec, 'pass_rate', 0),
            items: children,
          };
        }
        return {
          group: null,
          items: [
            {
              name: readString(sec, 'subject', readString(sec, 'name', 'Subject')),
              score: readNumber(sec, 'average_percentage', readNumber(sec, 'average', readNumber(sec, 'score'))),
              passRate: readNumber(sec, 'pass_rate', 0),
            },
          ],
        };
      });
    }

    const sections: SubjectHierarchySection[] = [];
    const groupIndexMap = new Map<string, number>();

    subjectRows.forEach((subj) => {
      if (subj.group) {
        const existingIdx = groupIndexMap.get(subj.group);
        if (existingIdx !== undefined) {
          sections[existingIdx].items.push(subj);
        } else {
          groupIndexMap.set(subj.group, sections.length);
          sections.push({ group: subj.group, items: [subj] });
        }
      } else {
        sections.push({ group: null, items: [subj] });
      }
    });

    return sections;
  }, [subjects, subjectRows]);

  const classData = useMemo(
    () =>
      readArray(asRecord(analytics?.classes), 'list')
        .map((item: unknown) => asRecord(item))
        .map((item) => ({
          name: readString(item, 'class_name', readString(item, 'name', 'Class')),
          score: readNumber(item, 'average_percentage', readNumber(item, 'average', readNumber(item, 'score'))),
        })),
    [analytics]
  );

  const historical = useMemo(() => {
    const raw = analytics?.historical_comparison;
    if (Array.isArray(raw)) {
      return raw
        .map((item: unknown) => asRecord(item))
        .map((item) => ({
          name: readString(item, 'academic_year', readString(item, 'year', 'Year')),
          score: readNumber(item, 'average', readNumber(item, 'pass_rate')),
        }));
    }
    if (isRecord(raw)) {
      return [
        { name: 'Previous / السابق', score: readNumber(raw, 'previous_average', 0) },
        { name: 'Current / الحالي', score: readNumber(raw, 'current_average', 0) },
      ];
    }
    return [];
  }, [analytics]);

  return (
    <PageFrame header={<SiteHeader portal="admin" />} className="pb-20">
      <div className="relative z-10 mx-auto max-w-[1450px] px-5 py-8 lg:px-10">
        <div className="mb-10 flex flex-wrap items-end justify-between gap-5">
          <div>
            <SectionKicker>Educate · Empower · Care</SectionKicker>
            <h1 className="max-w-xl font-serif text-5xl leading-[.9] tracking-[-0.03em] text-[#30174D] sm:text-6xl">
              Building<br />Healthier Tomorrows
            </h1>
            <p className="mt-5 max-w-md text-sm leading-6 text-[#756A80]">
              Compassionate education for a stronger, healthier society.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <div className="rounded-xl border border-[#DED4E3] bg-white/75 px-4 py-3">
              <div className="text-[9px] font-bold uppercase tracking-[0.16em] text-[#9A8C9C]">Publishing year</div>
              <div className="mt-1 flex items-center gap-2">
                <select
                  value={academicYear}
                  onChange={(event) => setAcademicYear(event.target.value)}
                  className="bg-transparent text-sm font-bold text-[#4B267D] outline-none"
                >
                  <option value="">Select year</option>
                  {years.map((year) => (
                    <option key={year} value={year}>{year}</option>
                  ))}
                </select>
                <ChevronDown size={14} className="text-[#8D779E]" />
              </div>
            </div>
            <button
              onClick={logout}
              className="inline-flex h-11 items-center gap-2 rounded-full border border-[#D7CDE4] bg-white/70 px-4 text-xs font-bold text-[#4B267D] transition hover:border-[#4B267D]"
            >
              <LogOut size={15} /> Logout
            </button>
          </div>
        </div>

        <section className="grid gap-7 xl:grid-cols-[.75fr_1.25fr]">
          <div className="flex flex-col justify-center rounded-2xl border border-[#C6A15B]/20 bg-white/40 p-7">
            <div className="hidden sm:block">
              <div className="mb-5 text-[10px] font-bold uppercase tracking-[0.23em] text-[#9B8A66]">Kawader publication suite</div>
              <div className="h-px w-16 bg-[#C6A15B]" />
              <p className="mt-6 max-w-xs font-serif text-3xl leading-tight text-[#4B267D]">
                A calm, considered way to make results available to every learner.
              </p>
            </div>
            <div className="mt-auto hidden items-center gap-4 pt-14 sm:flex">
              <Crest size="sm" />
              <div className="text-[10px] font-bold uppercase tracking-[0.16em] text-[#93859A]">People · Care · Knowledge</div>
            </div>
          </div>
          <div>
            <UploadZone
              file={file}
              dragging={dragging}
              publishing={publishing}
              published={published}
              step={step}
              onDragEnter={() => setDragging(true)}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              onFileInput={handleFileInput}
              onClear={clearFile}
              onPublish={publishResults}
            />
            <Workflow step={step} />
          </div>
        </section>

        <AnalyticsPanel
          analytics={analytics}
          loading={analyticsLoading}
          general={general}
          excellence={excellence}
          filters={filters}
          gradeData={gradeData}
          subjectData={subjectData}
          subjectHierarchy={subjectHierarchy}
          classData={classData}
          historical={historical}
          insights={insights}
          classFilter={classFilter}
          subjectFilter={subjectFilter}
          onClassChange={setClassFilter}
          onSubjectChange={setSubjectFilter}
          onExport={exportAnalytics}
        />
      </div>
      {toast && <Toast message={toast} tone={toast.includes('successfully') ? 'success' : 'error'} onClose={() => setToast('')} />}
    </PageFrame>
  );
}

function UploadZone({
  file,
  dragging,
  publishing,
  published,
  step,
  onDragEnter,
  onDragLeave,
  onDrop,
  onFileInput,
  onClear,
  onPublish,
}: {
  file: File | null;
  dragging: boolean;
  publishing: boolean;
  published: boolean;
  step: number;
  onDragEnter: () => void;
  onDragLeave: () => void;
  onDrop: (event: DragEvent<HTMLDivElement>) => void;
  onFileInput: (event: ChangeEvent<HTMLInputElement>) => void;
  onClear: () => void;
  onPublish: () => void;
}) {
  return (
    <motion.div
      animate={{ scale: dragging ? 1.01 : 1 }}
      className={
        'rounded-2xl border-2 border-dashed p-8 text-center transition sm:p-12 ' +
        (dragging ? 'border-[#4B267D] bg-[#F5F0FA] shadow-[0_16px_42px_rgba(75,38,125,0.12)]' : 'border-[#806695] bg-white/85')
      }
      onDragOver={(event) => {
        event.preventDefault();
        onDragEnter();
      }}
      onDragLeave={onDragLeave}
      onDrop={onDrop}
    >
      <input id="results-file" type="file" accept=".xlsx,.xls,.csv" onChange={onFileInput} className="hidden" />
      <label htmlFor="results-file" className="mx-auto flex cursor-pointer flex-col items-center">
        <div className="relative flex h-24 w-24 items-center justify-center rounded-full bg-[#F0EAF7] text-[#4B267D]">
          <Crest size="md" />
          <CloudUpload className="absolute -bottom-2 -right-2 rounded-full border-4 border-white bg-[#4B267D] p-2 text-white" size={36} />
        </div>
        <h2 className="mt-7 font-serif text-3xl text-[#30174D]">Upload Student Results File</h2>
        <p className="mt-2 text-xs font-bold uppercase tracking-[0.14em] text-[#8C8090]">Excel / CSV</p>
        <p className="mt-7 text-sm leading-6 text-[#756A80]">
          Drag and drop your file here<br />or click to browse
        </p>
      </label>
      {file && (
        <div className="mx-auto mt-6 flex max-w-sm items-center gap-3 rounded-xl border border-[#C6A15B]/35 bg-[#FBF7ED] px-4 py-3 text-left">
          <FileSpreadsheet className="shrink-0 text-[#23865A]" size={22} />
          <div className="min-w-0 flex-1">
            <div className="truncate text-xs font-bold text-[#30174D]">{file.name}</div>
            <div className="mt-1 text-[10px] text-[#8D7F90]">{formatFileSize(file.size)}</div>
          </div>
          <button
            type="button"
            onClick={onClear}
            aria-label="Remove selected file"
            className="rounded-full p-1 text-[#8D7F90] transition hover:bg-[#4B267D]/10 hover:text-[#4B267D]"
          >
            <X size={15} />
          </button>
        </div>
      )}
      <button
        onClick={onPublish}
        disabled={!file || publishing || !step}
        className="mt-7 inline-flex h-14 min-w-64 items-center justify-center rounded-xl bg-[#4B267D] px-8 text-sm font-bold text-white shadow-[0_11px_24px_rgba(75,38,125,0.2)] transition hover:-translate-y-0.5 disabled:cursor-not-allowed disabled:opacity-45"
      >
        {publishing ? (
          <LoaderCircle size={20} className="animate-spin" />
        ) : published ? (
          <><Check size={18} className="mr-2" /> Published / تم النشر بنجاح</>
        ) : (
          <><UploadCloud size={18} className="mr-2" /> Publish Results</>
        )}
      </button>
      <p className="mt-5 text-[10px] text-[#A196A4]">
        Accepted formats: .xlsx, .xls, .csv <span className="mx-2">|</span> Max size: 10 MB
      </p>
    </motion.div>
  );
}

function Workflow({ step }: { step: number }) {
  const items = [
    { label: 'Upload', arabic: 'تم الرفع', icon: FileSpreadsheet },
    { label: 'Validate & Calculate', arabic: 'تم الحساب', icon: BarChart3 },
    { label: 'Publish', arabic: 'تم النشر', icon: Check },
  ];
  return (
    <div className="mt-5 grid grid-cols-3 gap-2 rounded-2xl border border-[#DED4E3] bg-white/55 p-4">
      {items.map(({ label, arabic, icon: Icon }, index) => (
        <div key={label} className="relative flex flex-col items-center text-center">
          <div
            className={
              'flex h-11 w-11 items-center justify-center rounded-full ' +
              (step > index ? 'bg-[#23865A] text-white' : step === index + 1 ? 'bg-[#4B267D] text-white' : 'bg-[#F0EAF7] text-[#B1A5B8]')
            }
          >
            {step > index + 1 ? <Check size={18} /> : <Icon size={18} />}
          </div>
          <div className="mt-2 text-[10px] font-bold text-[#4B267D]">{index + 1}. {arabic}</div>
          <div className="mt-1 hidden text-[9px] text-[#95899D] sm:block">{label}</div>
          {index < 2 && <span className={'absolute left-[70%] top-5 h-px w-[60%] ' + (step > index + 1 ? 'bg-[#23865A]' : 'bg-[#DDD4E2]')} />}
        </div>
      ))}
    </div>
  );
}

function AnalyticsPanel({
  analytics,
  loading,
  general,
  excellence,
  filters,
  gradeData,
  subjectData,
  subjectHierarchy,
  classData,
  historical,
  insights,
  classFilter,
  subjectFilter,
  onClassChange,
  onSubjectChange,
  onExport,
}: {
  analytics: JsonRecord | null;
  loading: boolean;
  general: JsonRecord;
  excellence: JsonRecord;
  filters: JsonRecord;
  gradeData: ChartRow[];
  subjectData: ChartRow[];
  subjectHierarchy: SubjectHierarchySection[];
  classData: ChartRow[];
  historical: ChartRow[];
  insights: unknown[];
  classFilter: string;
  subjectFilter: string;
  onClassChange: (value: string) => void;
  onSubjectChange: (value: string) => void;
  onExport: (format: 'excel' | 'pdf') => void;
}) {
  const classes = readArray(filters, 'classes').map((item: unknown) => String(item));
  const subjects = readArray(filters, 'subjects').map((item: unknown) => String(item));

  return (
    <section className="mt-12">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <SectionKicker>Six-axis school analytics</SectionKicker>
          <h2 className="font-serif text-4xl text-[#30174D]">An informed view of care</h2>
        </div>
        <div className="flex flex-wrap gap-2">
          <select
            value={classFilter}
            onChange={(event) => onClassChange(event.target.value)}
            className="h-10 rounded-full border border-[#D7CDE4] bg-white px-4 text-xs font-semibold text-[#4B267D] outline-none"
          >
            <option value="all">All classes</option>
            {classes.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
          <select
            value={subjectFilter}
            onChange={(event) => onSubjectChange(event.target.value)}
            className="h-10 rounded-full border border-[#D7CDE4] bg-white px-4 text-xs font-semibold text-[#4B267D] outline-none"
          >
            <option value="all">All subjects</option>
            {subjects.map((item) => (
              <option key={item} value={item}>{item}</option>
            ))}
          </select>
          <button
            onClick={() => onExport('excel')}
            className="inline-flex h-10 items-center gap-2 rounded-full border border-[#C6A15B]/70 bg-white px-4 text-xs font-bold text-[#4B267D]"
          >
            <Download size={14} /> Export Excel
          </button>
          <button
            onClick={() => onExport('pdf')}
            className="inline-flex h-10 items-center gap-2 rounded-full bg-[#4B267D] px-4 text-xs font-bold text-white"
          >
            <Download size={14} /> Export PDF
          </button>
        </div>
      </div>

      {loading && (
        <div className="mt-5 flex items-center gap-2 text-xs font-semibold text-[#6F6179]">
          <LoaderCircle size={16} className="animate-spin text-[#4B267D]" /> Refreshing analytics…
        </div>
      )}

      {!loading && !analytics && (
        <div className="mt-5 rounded-2xl border border-[#DED4E3] bg-white/60 p-8 text-sm text-[#756A80]">
          Publish a results file to see the school analytics for the selected year.
        </div>
      )}

      <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-6">
        {[
          ['Total students', readNumber(general, 'count')],
          ['Pass rate', readNumber(general, 'pass_rate'), '%'],
          ['Average score', readNumber(general, 'average'), '%'],
          ['Excelling 90%+', readNumber(excellence, 'excelling_count')],
          ['Full marks', readNumber(general, 'full_mark_count')],
          ['Absent', readNumber(general, 'absent_count')],
        ].map(([label, value, suffix], index) => (
          <Kpi key={String(label)} label={String(label)} value={Number(value)} suffix={typeof suffix === 'string' ? suffix : ''} delay={index * 0.05} />
        ))}
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-[1.1fr_.9fr]">
        <ChartCard title="Grade distribution">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={gradeData}>
              <CartesianGrid stroke="#EEE8F0" vertical={false} />
              <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: '#8E8294', fontSize: 11 }} />
              <YAxis axisLine={false} tickLine={false} tick={{ fill: '#8E8294', fontSize: 11 }} />
              <Tooltip cursor={{ fill: '#F6F1F8' }} />
              <Bar dataKey="score" radius={[6, 6, 0, 0]} fill="#4B267D" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Subjects performance">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={subjectData} layout="vertical" margin={{ left: 20, right: 12 }}>
              <CartesianGrid stroke="#EEE8F0" horizontal={false} />
              <XAxis type="number" domain={[0, 100]} axisLine={false} tickLine={false} tick={{ fill: '#8E8294', fontSize: 10 }} />
              <YAxis type="category" dataKey="name" width={110} axisLine={false} tickLine={false} tick={{ fill: '#8E8294', fontSize: 10 }} />
              <Tooltip cursor={{ fill: '#F6F1F8' }} />
              <Bar dataKey="score" radius={[0, 6, 6, 0]} fill="#C6A15B" />
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      {subjectHierarchy.length > 0 && (
        <div className="mt-5">
          <ChartCard title="Subjects hierarchy & breakdown">
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {subjectHierarchy.map((section, idx) => {
                if (section.group) {
                  return (
                    <div
                      key={'admin-grp-' + idx}
                      className="rounded-xl border border-[#C6A15B]/45 bg-[#FCFBFD] p-4"
                    >
                      <div className="mb-3 flex items-center justify-between gap-2 border-b border-[#E7E0E7] pb-2 text-xs font-bold text-[#4B267D]">
                        <div className="flex items-center gap-2">
                          <Layers size={14} className="text-[#C6A15B]" />
                          <span>{section.group}</span>
                        </div>
                        {typeof section.avgScore === 'number' && (
                          <span className="rounded-full bg-[#F0EAF7] px-2 py-0.5 text-[10px] tabular-nums text-[#4B267D]">
                            Avg: {section.avgScore}%
                          </span>
                        )}
                      </div>
                      <div className="space-y-2">
                        {section.items.map((item, itemIdx) => (
                          <div
                            key={'admin-grp-' + idx + '-sub-' + itemIdx}
                            className="flex items-center justify-between rounded-lg bg-white px-3 py-2 text-xs shadow-[0_1px_4px_rgba(48,23,77,0.04)]"
                          >
                            <span className="font-semibold text-[#30174D]">{item.name}</span>
                            <div className="flex items-center gap-3 tabular-nums">
                              <span className="text-[#756A80]">Avg: {item.score}%</span>
                              <span className="rounded-full bg-[#F0EAF7] px-2 py-0.5 text-[10px] font-bold text-[#4B267D]">
                                Pass: {item.passRate}%
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  );
                }

                const single = section.items[0];
                return (
                  <div
                    key={'admin-indep-' + idx}
                    className="flex items-center justify-between rounded-xl border border-[#DED4E3] bg-white px-4 py-3 text-xs"
                  >
                    <span className="font-bold text-[#30174D]">{single.name}</span>
                    <div className="flex items-center gap-3 tabular-nums">
                      <span className="text-[#756A80]">Avg: {single.score}%</span>
                      <span className="rounded-full bg-[#F0EAF7] px-2.5 py-0.5 text-[10px] font-bold text-[#4B267D]">
                        Pass: {single.passRate}%
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </ChartCard>
        </div>
      )}

      <div className="mt-5 grid gap-5 lg:grid-cols-3">
        <ChartCard title="Classes ranking">
          <RankingList data={classData} />
        </ChartCard>

        <ChartCard title="Historical comparison">
          <ResponsiveContainer width="100%" height={210}>
            <LineChart data={historical}>
              <CartesianGrid stroke="#EEE8F0" vertical={false} />
              <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: '#8E8294', fontSize: 10 }} />
              <YAxis axisLine={false} tickLine={false} tick={{ fill: '#8E8294', fontSize: 10 }} />
              <Tooltip />
              <Line type="monotone" dataKey="score" stroke="#4B267D" strokeWidth={3} dot={{ fill: '#C6A15B', strokeWidth: 2, r: 4 }} />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="AI executive insights">
          <div className="space-y-3">
            {insights.length ? (
              insights.map((item: unknown, index: number) => (
                <div key={index} className="rounded-xl border border-[#C6A15B]/40 bg-[#FBF7ED] p-3 text-xs leading-5 text-[#675B76]">
                  {isRecord(item) ? readString(item, 'message', readString(item, 'recommendation', JSON.stringify(item))) : String(item)}
                </div>
              ))
            ) : (
              <div className="flex h-[190px] flex-col items-center justify-center text-center text-xs leading-5 text-[#95899D]">
                <Sparkles className="mb-3 text-[#C6A15B]" size={24} />
                Insights will appear with published analytics.
              </div>
            )}
          </div>
        </ChartCard>
      </div>
    </section>
  );
}

function Kpi({ label, value, suffix, delay }: { label: string; value: number; suffix: string; delay: number }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay }}
      whileHover={{ y: -4 }}
      className="rounded-2xl border border-[#DED4E3] bg-white p-5 shadow-[0_8px_28px_rgba(75,38,125,0.05)]"
    >
      <div className="flex items-center justify-between">
        <div className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#93859A]">{label}</div>
        <BarChart3 size={16} className="text-[#C6A15B]" />
      </div>
      <div className="mt-4 font-serif text-3xl tabular-nums text-[#4B267D]">
        {value.toLocaleString()}{suffix}
      </div>
    </motion.div>
  );
}

function ChartCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-[#DED4E3] bg-white p-5 shadow-[0_8px_28px_rgba(75,38,125,0.04)]">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="font-serif text-xl text-[#30174D]">{title}</h3>
        <Filter size={15} className="text-[#C6A15B]" />
      </div>
      {children}
    </div>
  );
}

function RankingList({ data }: { data: ChartRow[] }) {
  return data.length ? (
    <div className="space-y-3">
      {data.slice(0, 6).map((item, index) => (
        <div key={item.name} className="flex items-center gap-3">
          <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#F0EAF7] text-[10px] font-bold text-[#4B267D]">{index + 1}</span>
          <span className="flex-1 text-xs font-semibold text-[#675B76]">{item.name}</span>
          <span className="text-xs font-bold tabular-nums text-[#4B267D]">{item.score}%</span>
        </div>
      ))}
    </div>
  ) : (
    <div className="flex h-[210px] items-center justify-center text-xs text-[#95899D]">No class ranking returned.</div>
  );
}

type ChartRow = { name: string; score: number };

const GRADE_LABELS: Record<string, string> = {
  '90_to_100': '90-100% (ممتاز)',
  '80_to_89': '80-89% (جيد جداً)',
  '70_to_79': '70-79% (جيد)',
  '50_to_69': '50-69% (مقبول)',
  'below_50': '<50% (راسب)',
};

function toChartData(value: unknown): ChartRow[] {
  if (Array.isArray(value)) {
    return value.map((item: unknown) => {
      const record = asRecord(item);
      return {
        name: readString(record, 'name', readString(record, 'grade', 'Grade')),
        score: readNumber(record, 'count', readNumber(record, 'value', readNumber(record, 'score'))),
      };
    });
  }
  if (value && typeof value === 'object') {
    return Object.entries(value as Record<string, unknown>).map(([key, score]) => ({
      name: GRADE_LABELS[key] || key,
      score: typeof score === 'number' ? score : Number(score) || 0,
    }));
  }
  return [];
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024 * 1024) return Math.max(1, Math.round(bytes / 1024)) + ' KB';
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}