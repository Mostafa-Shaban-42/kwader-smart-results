"use client";

import Link from 'next/link';
import { useState } from 'react';
import { ArrowRight, BookOpen, GraduationCap, Heart, ShieldCheck, Sprout } from 'lucide-react';
import { motion } from 'framer-motion';
import { Crest, PageFrame, SiteHeader } from './shared';

const pillars = [
  { icon: Heart, title: 'Compassion in action', copy: 'Care with a human touch' },
  { icon: BookOpen, title: 'Knowledge for change', copy: 'Learning that moves lives forward' },
  { icon: Sprout, title: 'Healthier tomorrows', copy: 'A brighter future for every family' },
];

export default function LandingPage() {
  const [arabic, setArabic] = useState(false);
  return (
    <PageFrame header={<SiteHeader arabic={arabic} onLanguageToggle={() => setArabic((value) => !value)} />} arabic={arabic}>
      <section className="relative z-10 mx-auto flex min-h-[calc(100vh-76px)] max-w-[1180px] flex-col items-center px-6 pb-10 pt-12 text-center sm:pt-16">
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .7 }} className="flex flex-col items-center">
          <Crest size="lg" />
          <div className="mt-5 flex items-center gap-3 text-[10px] font-semibold uppercase tracking-[0.42em] text-[#75657D] sm:text-xs"><span className="h-px w-10 bg-[#C6A15B]" />{arabic ? 'مدرسة كوادر للتمريض' : 'Kawader — Nursing School'}<span className="h-px w-10 bg-[#C6A15B]" /></div>
          <div className="mt-3 text-[9px] font-bold uppercase tracking-[0.32em] text-[#A397A9]">People · Care · Knowledge · A Brighter Tomorrow</div>
        </motion.div>
        <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: .15, duration: .75 }} className="mt-10 max-w-3xl">
          <h1 className="font-serif text-5xl leading-[.96] tracking-[-0.035em] text-[#30174D] sm:text-7xl">{arabic ? 'غدٌ ألطف وأكثر صحة' : 'A Kinder, Healthier Tomorrow'}</h1>
          <p className="mt-5 text-sm tracking-[0.18em] text-[#75657D] sm:text-base">{arabic ? 'تعليم رحيم. تميز في الرعاية.' : 'Compassionate Education. Excellence in Care.'}</p>
        </motion.div>
        <div className="mt-12 grid w-full max-w-[760px] gap-5 sm:grid-cols-2">
          <PortalCard type="student" arabic={arabic} />
          <PortalCard type="admin" arabic={arabic} />
        </div>
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: .55 }} className="mt-auto grid w-full max-w-4xl border-t border-[#D8CEDB] pt-8 sm:grid-cols-3">
          {pillars.map(({ icon: Icon, title, copy }, index) => <div key={title} className={'flex items-center justify-center gap-3 py-3 sm:flex-col sm:border-r sm:border-[#D8CEDB] ' + (index === pillars.length - 1 ? 'sm:border-r-0' : '')}><Icon size={24} strokeWidth={1.3} className="text-[#4B267D]" /><div className="text-left sm:text-center"><div className="text-[10px] font-bold uppercase tracking-[0.18em] text-[#4B267D]">{title}</div><div className="mt-1 text-xs text-[#938898]">{copy}</div></div></div>)}
        </motion.div>
      </section>
    </PageFrame>
  );
}

function PortalCard({ type, arabic }: { type: 'student' | 'admin'; arabic: boolean }) {
  const student = type === 'student';
  const Icon = student ? GraduationCap : ShieldCheck;
  return <motion.article initial={{ opacity: 0, y: 25 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: student ? .3 : .4, duration: .6 }} whileHover={{ y: -7, rotateX: 1.5, rotateY: student ? -1 : 1 }} className="group rounded-2xl border border-[#C6A15B]/25 bg-white/85 p-7 text-center shadow-[0_12px_40px_rgba(75,38,125,0.07)] transition-shadow hover:shadow-[0_20px_45px_rgba(75,38,125,0.14)] sm:p-9">
    <div className={'mx-auto flex h-16 w-16 items-center justify-center rounded-full ' + (student ? 'bg-[#F0EAF7] text-[#4B267D]' : 'border border-[#C6A15B]/65 bg-[#FCFAF5] text-[#A5833D]')}><Icon size={31} strokeWidth={1.4} /></div>
    <h2 className="mt-6 font-serif text-3xl text-[#30174D]">{student ? (arabic ? 'بوابة الطالب' : 'Student Portal') : (arabic ? 'بوابة الإدارة' : 'Admin Portal')}</h2>
    <p className="mx-auto mt-3 max-w-[245px] text-sm leading-6 text-[#756A80]">{student ? (arabic ? 'راجع النتائج والسجلات الأكاديمية والترتيب' : 'Check results, academic records, and rankings') : (arabic ? 'إدارة النتائج ورفع ملفات Excel والتحليلات' : 'Manage results, upload Excel, and view analytics')}</p>
    <Link href={student ? '/student' : '/admin'} className={'mx-auto mt-7 inline-flex items-center rounded-full px-6 py-3 text-xs font-bold transition hover:-translate-y-0.5 ' + (student ? 'bg-[#4B267D] text-white shadow-[0_9px_18px_rgba(75,38,125,0.2)]' : 'border border-[#C6A15B] text-[#4B267D] hover:bg-[#FBF7ED]')}>
      {student ? (arabic ? 'دخول بوابة الطالب' : 'Enter Student Portal') : (arabic ? 'دخول بوابة الإدارة' : 'Enter Admin Portal')} <ArrowRight size={15} className="ml-2" />
    </Link>
  </motion.article>;
}
