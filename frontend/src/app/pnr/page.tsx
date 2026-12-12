"use client";

import { useState } from "react";
import { Ticket, AlertCircle, Info, User } from "lucide-react";

interface Passenger {
  passengerNumber?: number;
  bookingStatus?: string;
  currentStatus?: string;
  coach?: string;
  berthNumber?: number | string;
  berthCode?: string;
  isConfirmed?: boolean;
  isWaitlisted?: boolean;
  isCancelled?: boolean;
}

interface PnrData {
  pnrNumber?: string;
  train?: {
    number?: string;
    name?: string;
    source?: { code?: string; name?: string };
    destination?: { code?: string; name?: string };
    boardingPoint?: { code?: string; name?: string };
  };
  journey?: { date?: string; class?: string; quota?: string; bookingFare?: string };
  charting?: { status?: string; isPrepared?: boolean; chartUrl?: string };
  passengers?: Passenger[];
  [key: string]: unknown;
}

interface PnrResult {
  pnr: string;
  source: string;
  message?: string;
  data: PnrData | null;
}

function statusTone(passenger: Passenger) {
  if (passenger.isCancelled) return "text-rose-300";
  if (passenger.isConfirmed) return "text-emerald-300";
  if (passenger.isWaitlisted) return "text-amber-300";
  return "text-slate-200";
}

export default function PnrPage() {
  const [pnr, setPnr] = useState("");
  const [result, setResult] = useState<PnrResult | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setResult(null);
    if (!/^\d{10}$/.test(pnr)) {
      setError("A PNR is exactly 10 digits.");
      return;
    }
    setLoading(true);
    try {
      const res = await fetch(`/api/v1/pnr/${pnr}`);
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(typeof body.detail === "string" ? body.detail : "PNR enquiry failed.");
        return;
      }
      setResult(body);
    } catch {
      setError("The server could not be reached. Try again.");
    } finally {
      setLoading(false);
    }
  };

  const data = result?.data;
  const train = data?.train;
  const journey = data?.journey;
  const passengers = data?.passengers ?? [];

  return (
    <div className="mx-auto max-w-3xl px-4 sm:px-6 py-10">
      <div className="flex items-center gap-3">
        <Ticket className="h-6 w-6 text-cyan-400" />
        <h1 className="font-display text-3xl font-bold text-white">PNR Status</h1>
      </div>
      <p className="mt-2 text-slate-400">
        Check a booking with its 10 digit PNR. Results come only from a configured
        railway data provider.
      </p>

      <form onSubmit={submit} className="mt-8 flex flex-col sm:flex-row gap-3">
        <input
          type="text"
          inputMode="numeric"
          value={pnr}
          onChange={(e) => setPnr(e.target.value.replace(/\D/g, "").slice(0, 10))}
          placeholder="e.g. 1234567890"
          aria-label="PNR number"
          className="flex-1 rounded-lg border border-midnight-600 bg-midnight-800 px-4 py-3 font-mono text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading || pnr.length !== 10}
          className="rounded-lg bg-cyan-500 px-6 py-3 font-semibold text-midnight-900 hover:bg-cyan-400 disabled:opacity-50 transition"
        >
          {loading ? "Checking…" : "Check PNR"}
        </button>
      </form>

      {error && (
        <div className="mt-6 flex items-start gap-2 rounded-lg border border-amber-500/20 bg-amber-500/10 px-4 py-3 text-sm text-amber-300">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {result && (
        <div className="mt-6 space-y-4">
          <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-mono text-sm text-white">
                PNR {data?.pnrNumber || result.pnr}
              </div>
              <div className="text-xs uppercase tracking-wide text-slate-500">
                Source: {result.source}
              </div>
            </div>
            {train && (
              <div className="mt-3">
                <div className="font-display text-lg text-white">
                  {train.number} {train.name}
                </div>
                <div className="mt-1 text-sm text-slate-400">
                  {train.source?.name} ({train.source?.code}) → {train.destination?.name} (
                  {train.destination?.code})
                </div>
              </div>
            )}
            <div className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                { label: "Journey date", value: journey?.date ?? "—" },
                { label: "Class", value: journey?.class ?? "—" },
                { label: "Quota", value: journey?.quota ?? "—" },
                { label: "Chart", value: data?.charting?.status ?? "—" },
              ].map((item) => (
                <div key={item.label} className="rounded-lg bg-midnight-700/40 p-3">
                  <div className="text-[11px] uppercase tracking-wide text-slate-500">
                    {item.label}
                  </div>
                  <div className="mt-1 font-mono text-sm text-white">{item.value}</div>
                </div>
              ))}
            </div>
          </div>

          {passengers.length > 0 && (
            <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-5">
              <h2 className="mb-3 flex items-center gap-2 font-display text-base font-semibold text-white">
                <User className="h-4 w-4 text-cyan-400" /> Passengers
              </h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-[11px] uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="pb-2 pr-3">#</th>
                      <th className="pb-2 pr-3">Booking</th>
                      <th className="pb-2 pr-3">Current</th>
                      <th className="pb-2 pr-3">Coach</th>
                      <th className="pb-2">Berth</th>
                    </tr>
                  </thead>
                  <tbody className="text-slate-300">
                    {passengers.map((p, i) => (
                      <tr key={p.passengerNumber ?? i} className="border-t border-midnight-600/60">
                        <td className="py-2 pr-3 font-mono">{p.passengerNumber ?? i + 1}</td>
                        <td className="py-2 pr-3 font-mono">{p.bookingStatus ?? "—"}</td>
                        <td className={`py-2 pr-3 font-mono ${statusTone(p)}`}>
                          {p.currentStatus ?? "—"}
                        </td>
                        <td className="py-2 pr-3">{p.coach ?? "—"}</td>
                        <td className="py-2">
                          {p.berthNumber ?? "—"}
                          {p.berthCode ? ` / ${p.berthCode}` : ""}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {passengers.length === 0 && (
            <pre className="max-h-80 overflow-auto rounded-lg bg-midnight-900/70 p-4 text-xs text-slate-300">
              {JSON.stringify(data, null, 2)}
            </pre>
          )}
        </div>
      )}

      <div className="mt-8 flex items-start gap-2 rounded-lg bg-midnight-800/60 p-4 text-xs leading-relaxed text-slate-400">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" />
        <span>
          PNR data is personal. RAILSETU shows a result only when the server has a
          provider configured, and never stores the response. Confirm critical
          details on IRCTC.
        </span>
      </div>
    </div>
  );
}
