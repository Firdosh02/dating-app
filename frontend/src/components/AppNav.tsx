"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { clearToken } from "@/lib/api/client";
import { useCall } from "@/features/calls/CallProvider";

const links = [["Today", "/dashboard"], ["Our games", "/games"], ["Calls", "/calls"], ["History", "/history"], ["Insights", "/analytics"], ["Profile", "/profile"], ["Interests", "/interests"]];
export function AppNav() {
  const path = usePathname();
  const router = useRouter();
  const { cleanupOnLogout } = useCall();
  return <header className="sticky top-0 z-20 border-b border-rose-100/80 bg-[#fffaf7]/90 backdrop-blur">
    <nav className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4" aria-label="Main navigation">
      <Link href="/dashboard" className="font-display text-xl font-bold tracking-tight text-ink"><span className="mr-2 text-coral">♥</span>together</Link>
      <div className="hidden items-center gap-1 sm:flex">{links.map(([label, href]) => <Link key={href} href={href} className={`rounded-full px-3 py-2 text-sm ${path === href || path.startsWith(`${href}/`) ? "bg-white font-semibold text-ink shadow-sm" : "text-muted hover:text-ink"}`}>{label}</Link>)}</div>
      <button className="text-sm font-medium text-muted hover:text-ink" onClick={() => { cleanupOnLogout(); clearToken(); router.push("/"); }}>Log out</button>
    </nav>
    <div className="flex justify-around overflow-x-auto border-t border-rose-100/70 px-2 py-2 sm:hidden">{links.map(([label, href]) => <Link key={href} href={href} className={`shrink-0 rounded-xl px-2.5 py-2 text-xs ${path === href || path.startsWith(`${href}/`) ? "bg-white font-semibold text-ink shadow-sm" : "text-muted"}`}>{label}</Link>)}</div>
  </header>;
}
