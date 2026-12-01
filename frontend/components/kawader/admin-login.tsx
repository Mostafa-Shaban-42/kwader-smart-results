"use client";

import { useState, type FormEvent } from 'react';
import { Eye, EyeOff, LockKeyhole, Mail, LoaderCircle } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { motion } from 'framer-motion';
import { apiRequest, Crest, Field, PageFrame, SiteHeader, Toast, responseData } from './shared';

export default function AdminLoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState('');

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setMessage(''); setLoading(true);
    try {
      const payload = await apiRequest('/api/v1/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }) });
      const data = responseData(payload); const token = typeof data.token === 'string' ? data.token : typeof payload.token === 'string' ? payload.token : '';
      if (!token) throw new Error('The service did not return an access token.');
      window.localStorage.setItem('kawader_admin_token', token); router.push('/admin/dashboard');
    } catch (reason: unknown) { setMessage(reason instanceof Error ? reason.message : 'Sign in could not be completed.'); } finally { setLoading(false); }
  }

  return <PageFrame header={<SiteHeader />}>
    <section className="relative z-10 mx-auto flex min-h-[calc(100vh-76px)] max-w-[1180px] items-center justify-center px-6 py-12"><motion.div initial={{ opacity: 0, y: 25 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .65 }} className="w-full max-w-md rounded-2xl border-t-4 border-[#4B267D] bg-white p-7 shadow-[0_18px_50px_rgba(75,38,125,0.1)] sm:p-9"><div className="flex flex-col items-center text-center"><Crest size="lg" /><h1 className="mt-5 font-serif text-3xl tracking-wide text-[#30174D]">KAWADER</h1><div className="mt-1 text-[10px] font-bold uppercase tracking-[0.28em] text-[#8D7F90]">Nursing School</div><div className="mt-5 h-px w-12 bg-[#C6A15B]" /><div className="mt-3 text-[9px] font-bold uppercase tracking-[0.25em] text-[#A296A6]">Admin portal · Secure access</div></div><form onSubmit={handleSubmit} className="mt-8 space-y-5"><Field label="Email" icon={<Mail size={18} />}><input required type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="admin@kawader.edu.eg" className="h-14 w-full rounded-xl border border-[#E2DCE6] bg-[#FCFBFD] pl-12 pr-4 text-sm outline-none transition placeholder:text-[#A69BAA] focus:border-[#4B267D] focus:ring-4 focus:ring-[#4B267D]/10" /></Field><Field label="Password" icon={<LockKeyhole size={18} />}><div className="relative"><input required type={showPassword ? 'text' : 'password'} value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" className="h-14 w-full rounded-xl border border-[#E2DCE6] bg-[#FCFBFD] pl-12 pr-12 text-sm outline-none transition placeholder:text-[#A69BAA] focus:border-[#4B267D] focus:ring-4 focus:ring-[#4B267D]/10" /><button type="button" onClick={() => setShowPassword((value) => !value)} className="absolute right-4 top-1/2 -translate-y-1/2 text-[#8D779E]" aria-label={showPassword ? 'Hide password' : 'Show password'}>{showPassword ? <EyeOff size={18} /> : <Eye size={18} />}</button></div></Field>{message && <div className="rounded-xl border border-[#C44747]/20 bg-[#FFF5F5] px-4 py-3 text-center text-xs font-semibold text-[#A32F2F]">{message}</div>}<button disabled={loading} className="flex h-14 w-full items-center justify-center rounded-xl bg-[#4B267D] text-sm font-bold text-white shadow-[0_10px_22px_rgba(75,38,125,0.22)] transition hover:-translate-y-0.5 hover:bg-[#3D1F68] disabled:opacity-60">{loading ? <LoaderCircle size={20} className="animate-spin" /> : <>Sign In <span className="ml-3 text-lg">→</span></>}</button></form><div className="mt-7 flex items-center gap-3 text-[9px] font-bold uppercase tracking-[0.22em] text-[#B0A5B2]"><span className="h-px flex-1 bg-[#E7E0E7]" />Secure access<span className="h-px flex-1 bg-[#E7E0E7]" /></div></motion.div></section>{message && <Toast message={message} onClose={() => setMessage('')} />}</PageFrame>;
}
