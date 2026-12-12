"use client";

import { useEffect, useState } from "react";
import {
  Search, Train, MapPin, Clock, Navigation, AlertCircle, RefreshCw, Info, Route,
} from "lucide-react";
import { formatTime } from "@/lib/utils";

interface RouteStop {
  id: number;
  station_code: string;
  station_name: string;
  sequence: number;
  arrival_time: string | null;
  departure_time: string | null;
  platform: string | null;
  distance_km: number | null;
}

interface TrainResult {
  id: number;
  number: string;
  name: string;
  train_type: string | null;
  source_station: { code: string; name: string } | null;
  destination_station: { code: string; name: string } | null;
  route_stops: RouteStop[];
}

interface TrackingTimeline {
  train_number: string;
  train_name: string;
  current_status: string;
  delay_minutes: number;
  route_progress: number;
  stations_passed: number;
  stations_remaining: number;
  next_station: { code: string; name: string } | null;
  total_stops: number;
  data_status: "live" | "unavailable";
  notice: string | null;
}

const pulseClass: Record<string, string> = {
  live: "bg-emerald-500/10 text-emerald-400 border-emerald-500/30",
  unavailable: "bg-amber-500/10 text-amber-400 border-amber-500/30",
};

export default function TrackingPage() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<TrainResult[]>([]);
  const [selected, setSelected] = useState<TrainResult | null>(null);
  const [timeline, setTimeline] = useState<TrackingTimeline | null>(null);
  const [searching, setSearching] = useState(false);
  const [loadingTrack, setLoadingTrack] = useState(false);
  const [error, setError] = useState("");
  const [searched, setSearched] = useState(false);
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null);

  const search = async () => {
    if (!query.trim()) return;
    setSearching(true);
    setError("");
    setSearched(true);
    try {
      const res = await fetch(`/api/v1/railway/trains?q=${encodeURIComponent(query.trim())}`);
      if (!res.ok) throw new Error("Train search failed. Try again.");
      const data = await res.json();
      setResults(data.results || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Train search failed.");
      setResults([]);
    } finally {
      setSearching(false);
    }
  };

  const loadTracking = async (train: TrainResult) => {
    setSelected(train);
    setTimeline(null);
    setLoadingTrack(true);
    setError("");
    try {
      const res = await fetch(`/api/v1/tracking/${train.number}`);
      if (!res.ok) throw new Error("Tracking data could not be loaded.");
      setTimeline(await res.json());
      setUpdatedAt(new Date());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Tracking data could not be loaded.");
    } finally {
      setLoadingTrack(false);
    }
  };

  useEffect(() => {
    if (!selected) return;
    const id = setInterval(() => loadTracking(selected), 60000);
    return () => clearInterval(id);
  }, [selected]);

  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6 py-8">
      <div className="mb-8">
        <h1 className="font-display text-3xl font-bold text-white">Train Tracking</h1>
        <p className="mt-1 text-slate-400">
          Search a train to see its timetable route and, when available, its live running status.
        </p>
      </div>

      <div className="mb-6 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && search()}
            placeholder="Enter train number (e.g. 12301) or name"
            aria-label="Train number or name"
            className="w-full rounded-lg border border-midnight-600 bg-midnight-800 py-3 pl-10 pr-4 text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
          />
        </div>
        <button
          onClick={search}
          disabled={searching || !query.trim()}
          className="rounded-lg bg-cyan-500 px-6 py-3 font-semibold text-midnight-900 hover:bg-cyan-400 disabled:opacity-50 transition"
        >
          {searching ? <RefreshCw className="h-5 w-5 animate-spin" /> : "Search"}
        </button>
      </div>

      {error && (
        <div className="mb-6 flex items-center gap-2 rounded-lg border border-rose-500/20 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          <AlertCircle className="h-4 w-4 shrink-0" /> {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-1 rounded-2xl border border-midnight-600 bg-midnight-800 p-5">
          <h2 className="font-display text-base font-semibold text-white mb-4">Results</h2>
          {results.length === 0 ? (
            <div className="text-center py-10 text-sm text-slate-500">
              <Train className="h-8 w-8 mx-auto mb-2 opacity-30" />
              {searched && !searching
                ? "No train matches that number or name."
                : "Search for a train to begin."}
            </div>
          ) : (
            <ul className="space-y-2">
              {results.map((t) => (
                <li key={t.id}>
                  <button
                    onClick={() => loadTracking(t)}
                    className={`w-full text-left rounded-lg p-3 transition border ${
                      selected?.id === t.id
                        ? "bg-cyan-500/10 border-cyan-500/30"
                        : "bg-midnight-700/40 border-transparent hover:bg-midnight-700"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-sm text-cyan-400 font-semibold">{t.number}</span>
                      {t.train_type && (
                        <span className="text-[10px] uppercase tracking-wide text-slate-500">
                          {t.train_type}
                        </span>
                      )}
                    </div>
                    <div className="text-sm text-white">{t.name}</div>
                    <div className="text-xs text-slate-500 mt-1">
                      {t.source_station?.code} → {t.destination_station?.code}
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="lg:col-span-2 rounded-2xl border border-midnight-600 bg-midnight-800 p-5">
          {!selected ? (
            <div className="flex flex-col items-center justify-center py-24 text-slate-500">
              <Train className="h-14 w-14 mb-4 opacity-20" />
              <p className="text-sm">Select a train to see its route and status.</p>
            </div>
          ) : loadingTrack && !timeline ? (
            <div className="animate-pulse space-y-4 py-4">
              <div className="h-8 w-2/3 rounded bg-midnight-700" />
              <div className="h-20 rounded-xl bg-midnight-700" />
              <div className="h-40 rounded-xl bg-midnight-700" />
            </div>
          ) : (
            <>
              <div className="flex flex-wrap items-start justify-between gap-3 mb-5">
                <div>
                  <div className="flex items-center gap-2">
                    <Train className="h-5 w-5 text-cyan-400" />
                    <h2 className="font-display text-2xl font-bold text-white">{selected.number}</h2>
                    <span className="rounded-full bg-midnight-700 px-2.5 py-0.5 text-xs text-slate-300">
                      {selected.name}
                    </span>
                  </div>
                  <p className="mt-1 text-sm text-slate-400">
                    {selected.source_station?.name} ({selected.source_station?.code}) →{" "}
                    {selected.destination_station?.name} ({selected.destination_station?.code})
                  </p>
                </div>
                <button
                  onClick={() => loadTracking(selected)}
                  className="inline-flex items-center gap-2 rounded-lg border border-midnight-600 bg-midnight-700 px-3 py-1.5 text-xs text-slate-300 hover:text-white transition"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${loadingTrack ? "animate-spin" : ""}`} />
                  Refresh
                </button>
              </div>

              {timeline && (
                <>
                  <div
                    className={`mb-5 rounded-xl border px-4 py-3 ${
                      pulseClass[timeline.data_status] ?? pulseClass.unavailable
                    }`}
                  >
                    <div className="flex items-center gap-2 text-sm font-semibold">
                      <Navigation className="h-4 w-4" />
                      {timeline.data_status === "live" ? "Live status" : "Live status unavailable"}
                      <span className="ml-auto text-xs font-normal">
                        Updated {updatedAt ? updatedAt.toLocaleTimeString("en-IN", { hour12: false }) : "—"}
                      </span>
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed opacity-90">
                      {timeline.data_status === "live"
                        ? `Status: ${timeline.current_status} · Delay: ${timeline.delay_minutes} min`
                        : timeline.notice ||
                          "No live data source is configured. Timetable data is shown below."}
                    </p>
                  </div>

                  <div className="grid grid-cols-3 gap-3 mb-6">
                    {[
                      { label: "Stops passed", value: timeline.stations_passed },
                      { label: "Stops remaining", value: timeline.stations_remaining },
                      { label: "Next stop", value: timeline.next_station?.code ?? "—" },
                    ].map((s) => (
                      <div key={s.label} className="rounded-lg bg-midnight-700/40 p-3">
                        <div className="text-[11px] uppercase tracking-wide text-slate-500">{s.label}</div>
                        <div className="mt-1 font-mono text-sm text-white">{s.value}</div>
                      </div>
                    ))}
                  </div>
                </>
              )}

              <h3 className="mb-4 flex items-center gap-2 font-display text-base font-semibold text-white">
                <Route className="h-4 w-4 text-violet-400" /> Timetable route
              </h3>
              {selected.route_stops.length === 0 ? (
                <p className="text-sm text-slate-500">No route stops are stored for this train.</p>
              ) : (
                <div className="relative">
                  <div className="absolute left-[5px] top-2 bottom-2 w-px bg-midnight-600" />
                  <ol className="space-y-3">
                    {selected.route_stops.map((stop, i) => (
                      <li key={stop.id} className="relative flex items-start gap-3">
                        <div
                          className={`relative z-10 mt-1.5 h-2.5 w-2.5 rounded-full ${
                            i === 0
                              ? "bg-cyan-400"
                              : i === selected.route_stops.length - 1
                              ? "bg-violet-400"
                              : "bg-midnight-600 ring-1 ring-slate-600"
                          }`}
                        />
                        <div className="flex-1 rounded-lg bg-midnight-700/40 px-3 py-2">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <span className="font-mono text-xs text-cyan-400">{stop.station_code}</span>
                              <span className="ml-2 text-sm text-white">{stop.station_name}</span>
                            </div>
                            <div className="text-right text-xs text-slate-400">
                              <Clock className="mr-1 inline h-3 w-3" />
                              {i === 0
                                ? `Dep ${formatTime(stop.departure_time)}`
                                : i === selected.route_stops.length - 1
                                ? `Arr ${formatTime(stop.arrival_time)}`
                                : `Arr ${formatTime(stop.arrival_time)} · Dep ${formatTime(stop.departure_time)}`}
                              {stop.platform ? ` · PF ${stop.platform}` : ""}
                            </div>
                          </div>
                        </div>
                      </li>
                    ))}
                  </ol>
                </div>
              )}

              <div className="mt-5 flex items-start gap-2 rounded-lg bg-midnight-700/30 p-3 text-xs text-slate-400">
                <Info className="h-4 w-4 shrink-0 text-cyan-400" />
                <span>
                  Route times are scheduled timetable data, not live positions. A live
                  status card appears only when the railway provider returns data.
                </span>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
