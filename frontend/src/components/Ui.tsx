import type { ButtonHTMLAttributes, ReactNode } from "react";
export function Button({ children, className = "", ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button {...props} className={`inline-flex min-h-12 items-center justify-center rounded-full bg-coral px-6 py-3 font-semibold text-white shadow-sm transition hover:bg-[#df5d51] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-coral disabled:cursor-not-allowed disabled:opacity-55 ${className}`}>{children}</button>;
}
export function Card({ children, className = "" }: { children: ReactNode; className?: string }) { return <section className={`rounded-[1.6rem] border border-rose-100/80 bg-white p-6 shadow-card sm:p-8 ${className}`}>{children}</section>; }
export function ErrorText({ children }: { children: ReactNode }) { return <p role="alert" className="rounded-2xl bg-red-50 px-4 py-3 text-sm text-red-800">{children}</p>; }
export function Spinner({ label = "Loading" }: { label?: string }) { return <div role="status" className="flex items-center gap-3 text-sm text-muted"><span className="h-5 w-5 animate-spin rounded-full border-2 border-rose-200 border-t-coral" />{label}</div>; }
