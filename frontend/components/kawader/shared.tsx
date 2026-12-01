"use client";

import Image from 'next/image';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useState, type ReactNode } from 'react';
import { ArrowRight, Check, ChevronDown, Flower2, HeartPulse, Landmark, Menu, Stethoscope } from 'lucide-react';
import { motion } from 'framer-motion';

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'https://kwader-smart-results-production.up.railway.app';
export type JsonRecord = Record<string, unknown>;

export function isRecord(value: unknown): value is JsonRecord {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
export function asRecord(value: unknown): JsonRecord { return isRecord(value) ? value : {}; }
export function readString(record: JsonRecord, key: string, fallback = ''): string {
  const value = record[key];
  return typeof value === 'string' || typeof value === 'number' ? String(value) : fallback;
}
export function readNumber(record: JsonRecord, key: string, fallback = 0): number {
  const value = record[key];
  return typeof value === 'number' ? value : typeof value === 'string' && value.trim() ? Number(value) || fallback : fallback;
}
export function readBoolean(record: JsonRecord, key: string, fallback = false): boolean {
  return typeof record[key] === 'boolean' ? Boolean(record[key]) : fallback;
}
export function readArray(record: JsonRecord, key: string): unknown[] { return Array.isArray(record[key]) ? record[key] as unknown[] : []; }

export async function apiRequest(path: string, init?: RequestInit): Promise<JsonRecord> {
  const response = await fetch(API_BASE + path, init);
  const payload: unknown = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = isRecord(payload)
      ? readString(payload, 'message', readString(payload, 'detail', 'The request could not be completed.'))
      : 'The request could not be completed.';
    throw new Error(message);
  }
  if (!isRecord(payload)) throw new Error('The service returned an unexpected response.');
  return payload;
}
export function responseData(payload: JsonRecord): JsonRecord { return asRecord(payload.data ?? payload); }
export function getYears(payload: JsonRecord): string[] {
  const data = responseData(payload);
  return readArray(data, 'years')
    .map((year: unknown) => {
      if (isRecord(year)) {
        return readString(year, 'id', readString(year, 'code', readString(year, 'value', readString(year, 'year', ''))));
      }
      return String(year);
    })
    .filter(Boolean);
}

export function Crest({ size = 'md', light = false }: { size?: 'sm' | 'md' | 'lg'; light?: boolean }) {
  const dimensions = size === 'lg' ? 'h-28 w-28' : size === 'sm' ? 'h-12 w-12' : 'h-20 w-20';
  return (
    <motion.div animate={{ y: [0, -4, 0] }} transition={{ duration: 5, repeat: Infinity, ease: 'easeInOut' }} className={'relative flex ' + dimensions + ' shrink-0 items-center justify-center'}>
      <div className={'absolute inset-1 rotate-45 rounded-[38%] border ' + (light ? 'border-[#E6CA88]/80' : 'border-[#C6A15B]/80') + ' bg-[#4B267D] shadow-[0_8px_22px_rgba(75,38,125,0.18)]'} />
      <div className={'absolute inset-3 rounded-full border ' + (light ? 'border-white/55' : 'border-[#E8D4A2]/70')} />
      <Image src="/logo.jpg" alt="Kawader Nursing School emblem" fill className="relative z-10 rounded-full object-cover p-2" sizes="112px" priority={size !== 'sm'} />
      <div className="pointer-events-none absolute -bottom-1 left-1/2 z-20 h-2 w-10 -translate-x-1/2 rounded-full bg-[#C6A15B]/80 blur-[3px]" />
    </motion.div>
  );
}

export function StatusIndicator() {
  const [online, setOnline] = useState<boolean | null>(null);
  useEffect(() => {
    let active = true;
    apiRequest('/api/v1/health').then(() => { if (active) setOnline(true); }).catch(() => { if (active) setOnline(false); });
    return () => { active = false; };
  }, []);
  const label = online === false ? 'System unavailable' : online === null ? 'Checking system' : 'System online';
  return (
    <div className="hidden items-center gap-2 rounded-full border border-[#D7CDE4] bg-white/70 px-3 py-1.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-[#675B76] md:flex">
      <span className={'relative flex h-2 w-2 rounded-full ' + (online === false ? 'bg-[#C44747]' : 'bg-[#23865A]')}>
        {online !== false && <span className="absolute inset-0 animate-ping rounded-full bg-[#23865A]/70" />}
      </span>
      <span>{label}</span>
      <span className="hidden font-normal normal-case tracking-normal text-[#9C91A8] lg:inline">النظام متصل</span>
    </div>
  );
}

export function SiteHeader({ portal, onLanguageToggle, arabic = false }: { portal?: 'student' | 'admin'; onLanguageToggle?: () => void; arabic?: boolean }) {
  const pathname = usePathname();
  return (
    <header className="relative z-40 border-b border-[#E7E0E7]/80 bg-[#FAF8F6]/85 backdrop-blur-xl print:hidden">
      <div className="mx-auto flex h-[76px] max-w-[1400px] items-center justify-between gap-6 px-5 sm:px-8 lg:px-12">
        <Link href="/" className="flex items-center gap-3"><Crest size="sm" /><div className="hidden sm:block"><div className="font-serif text-lg tracking-[0.18em] text-[#281943]">KAWADER</div><div className="text-[9px] font-semibold uppercase tracking-[0.28em] text-[#897E91]">Nursing School</div></div></Link>
        <nav className="hidden items-center gap-7 text-[11px] font-semibold uppercase tracking-[0.14em] text-[#766B80] lg:flex"><Link className={pathname === '/' ? 'text-[#4B267D]' : 'hover:text-[#4B267D]'} href="/">Home</Link><Link className={pathname.startsWith('/student') ? 'text-[#4B267D]' : 'hover:text-[#4B267D]'} href="/student">Student Portal</Link><Link className={pathname.startsWith('/admin') ? 'text-[#4B267D]' : 'hover:text-[#4B267D]'} href="/admin">Admin Portal</Link></nav>
        <div className="flex items-center gap-3"><StatusIndicator />{onLanguageToggle && <button onClick={onLanguageToggle} className="inline-flex items-center gap-1 rounded-full border border-[#D7CDE4] px-3 py-2 text-[11px] font-semibold tracking-[0.12em] text-[#4B267D] transition hover:border-[#4B267D]" aria-label="Switch language">{arabic ? 'عربي' : 'EN'} <ChevronDown size={13} /></button>}{portal && <Link href={portal === 'student' ? '/student' : '/admin'} className="hidden rounded-full bg-[#4B267D] px-4 py-2 text-[11px] font-semibold text-white shadow-[0_8px_18px_rgba(75,38,125,0.2)] transition hover:-translate-y-0.5 sm:inline-flex">{portal === 'student' ? 'Student Portal' : 'Admin Portal'} <ArrowRight size={13} className="ml-2" /></Link>}<button className="lg:hidden" aria-label="Open menu"><Menu size={21} className="text-[#4B267D]" /></button></div>
      </div>
    </header>
  );
}

export function PageFrame({ children, className = '', header, arabic = false }: { children: ReactNode; className?: string; header?: ReactNode; arabic?: boolean }) {
  return (
    <main dir={arabic ? 'rtl' : 'ltr'} className={'relative min-h-screen overflow-hidden bg-[linear-gradient(135deg,#FAF8F6_0%,#F8F4F8_56%,#F1EDF7_100%)] text-[#281943] ' + className}>
      <div className="pointer-events-none absolute -left-14 top-28 hidden h-[620px] w-[230px] opacity-[0.10] lg:block"><Landmark className="h-full w-full stroke-[#78618E] stroke-[0.65]" /><div className="absolute left-12 top-10 h-28 w-24 rounded-[50%_50%_45%_45%] border border-[#78618E]/60" /><Flower2 className="absolute bottom-5 left-2 h-40 w-40 stroke-[#78618E] stroke-[0.7]" /></div>
      <div className="pointer-events-none absolute -right-20 top-44 hidden h-[520px] w-[300px] opacity-[0.10] lg:block"><Stethoscope className="absolute right-4 top-0 h-64 w-64 stroke-[#78618E] stroke-[0.7]" /><HeartPulse className="absolute bottom-20 left-0 h-52 w-72 stroke-[#78618E] stroke-[0.7]" /><Flower2 className="absolute -bottom-10 right-6 h-36 w-36 stroke-[#78618E] stroke-[0.7]" /></div>
      <div className="pointer-events-none absolute bottom-0 left-1/2 hidden -translate-x-1/2 text-[9px] font-semibold uppercase tracking-[0.38em] text-[#95899D]/55 xl:block">People · Care · Knowledge · A Brighter Tomorrow</div>
      {header}{children}
    </main>
  );
}

export function Toast({ message, tone = 'error', onClose }: { message: string; tone?: 'success' | 'error'; onClose: () => void }) {
  return <motion.div initial={{ opacity: 0, y: 20, x: 20 }} animate={{ opacity: 1, y: 0, x: 0 }} exit={{ opacity: 0, y: 20, x: 20 }} className={'fixed bottom-6 right-6 z-[80] flex max-w-sm items-center gap-3 rounded-2xl border px-4 py-3 text-sm font-semibold shadow-[0_16px_40px_rgba(40,25,67,0.18)] ' + (tone === 'success' ? 'border-[#23865A]/25 bg-[#F0FBF5] text-[#176B47]' : 'border-[#C44747]/25 bg-[#FFF5F5] text-[#A32F2F]')}><span className={'flex h-7 w-7 items-center justify-center rounded-full ' + (tone === 'success' ? 'bg-[#23865A]' : 'bg-[#C44747]') + ' text-white'}><Check size={15} /></span><span className="flex-1">{message}</span><button onClick={onClose} aria-label="Close notification" className="text-current/55 hover:text-current">×</button></motion.div>;
}

export function Field({ icon, label, children }: { icon: ReactNode; label?: string; children: ReactNode }) {
  return <label className="block">{label && <span className="mb-2 block text-[10px] font-bold uppercase tracking-[0.18em] text-[#897E91]">{label}</span>}<span className="relative block"><span className="pointer-events-none absolute left-4 top-1/2 z-10 -translate-y-1/2 text-[#8D779E]">{icon}</span>{children}</span></label>;
}
export function SectionKicker({ children }: { children: ReactNode }) { return <div className="mb-4 flex items-center gap-3 text-[10px] font-bold uppercase tracking-[0.25em] text-[#9B8A66]"><span className="h-px w-8 bg-[#C6A15B]" />{children}</div>; }