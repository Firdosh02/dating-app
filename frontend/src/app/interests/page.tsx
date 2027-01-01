"use client";
import { useEffect, useState } from "react";
import { AppNav } from "@/components/AppNav";
import { Button, Card, ErrorText, Spinner } from "@/components/Ui";
import { getMe, updateInterests } from "@/lib/api/users";
import type { User } from "@/types/api";
const choices = ["movies", "music", "travel", "food", "sports", "adventure", "photography"];
export default function InterestsPage() {
  const [user, setUser] = useState<User | null>(null); const [selected, setSelected] = useState<string[]>([]); const [busy, setBusy] = useState(false); const [message, setMessage] = useState(""); const [error, setError] = useState("");
  useEffect(() => { getMe().then(me => { setUser(me); setSelected(me.interests.map(i => i.slug)); }).catch(e => setError(e instanceof Error ? e.message : "Could not load interests.")); }, []);
  async function save() { setBusy(true); setError(""); setMessage(""); try { const me = await updateInterests(selected); setUser(me); setMessage("Your interests are updated. Your next game will take note."); } catch (e) { setError(e instanceof Error ? e.message : "Could not save interests."); } finally { setBusy(false); } }
  return <><AppNav /><main className="mx-auto max-w-3xl px-5 py-10"><p className="text-sm text-coral">A little about what you love</p><h1 className="mt-2 font-display text-4xl font-semibold text-ink">Your interests.</h1><p className="mt-3 text-muted">Choose the things that make your kind of fun.</p>{!user && !error ? <div className="mt-8"><Spinner /></div> : error && !user ? <div className="mt-8"><ErrorText>{error}</ErrorText></div> : <Card className="mt-8"><div className="grid grid-cols-2 gap-3 sm:grid-cols-3">{choices.map(slug => <button key={slug} type="button" aria-pressed={selected.includes(slug)} onClick={() => setSelected(old => old.includes(slug) ? old.filter(i => i !== slug) : [...old, slug])} className={`rounded-2xl border p-4 text-left text-sm font-semibold capitalize ${selected.includes(slug) ? "border-coral bg-[#fbede8] text-[#a34d43]" : "border-rose-100 hover:bg-[#fcf8f5]"}`}><span className="mr-2">{selected.includes(slug) ? "♥" : "♡"}</span>{slug}</button>)}</div>{error && <div className="mt-5"><ErrorText>{error}</ErrorText></div>}{message && <p role="status" className="mt-5 text-sm text-green-800">{message}</p>}<Button disabled={busy} onClick={save} className="mt-6">{busy ? "Saving…" : "Save my interests"}</Button></Card>}</main></>;
}
