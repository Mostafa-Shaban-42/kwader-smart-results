import './globals.css';
import type { Metadata } from 'next';

export const metadata: Metadata = { title: 'Kawader Nursing School', description: 'People, care, knowledge, and a brighter tomorrow.' };

export default function RootLayout({ children }: { children: React.ReactNode }) { return <html lang="en"><body>{children}</body></html>; }
