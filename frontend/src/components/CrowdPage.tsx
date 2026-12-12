"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/lib/auth";
import { useRouter } from "next/navigation";
import { Search, Users, MapPin, TrendingUp, AlertTriangle, Info, Flame } from "lucide-react";

interface CrowdEstimate {
  entity_type: string;
  entity_id: string;
  entity_name: string;
  crowd_level: string;
  crowd_score: number;
  occupancy_percentage: number | null;
  is_verified: boolean;
  is_estimated: boolean;
  is_simulated: boolean;
  time_window: string | null;
  peak_hour: string | null;
  historical_avg: number | null;
  trend: string;
  data_source: string;
  confidence: number;
  generated_at: string;
  methodology: string;
}

interface CrowdHotspot {
  station_code: string;
  station_name: string;
  crowd_level: string;
  crowd_score: number;
  affected_trains: number;
  time_window: string;
  latitude: number;
  longitude: number;
}

interface CrowdReport {
  id: number;
  author_username: string;
  train_number: string | null;
  station_code: string | null;
  category: string;
  title: string;
  description: string | null;
  upvotes: number;
  is_confirmed: boolean;
  trust_score: number;
  created_at: string;
}

interface CrowdAlert {
  id: number;
  type: string;
  title: string;
  message: string;
  entity_type: string;
  entity_id: string;
  severity: string;
  crowd_level: string | null;
  created_at: string;
}

const levelLabel: Record<string, string> = {
  low: "Low",
  moderate: "Moderate",
  high: "High",
  very_high: "Very High",
  unknown: "Unknown",
};

function formatLevel(level: string | null): string {
  if (!level) return "Unknown";
  return levelLabel[level] ?? level.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

const levelColor: Record<string, string> = {
  low: "bg-emerald-500/20 text-emerald-300",
  moderate: "bg-yellow-500/20 text-yellow-300",
  high: "bg-amber-500/20 text-amber-300",
  very_high: "bg-rose-500/20 text-rose-300",
  unknown: "bg-slate-500/20 text-slate-300",
};

const levelDot: Record<string, string> = {
  low: "bg-emerald-400",
  moderate: "bg-yellow-400",
  high: "bg-amber-400",
  very_high: "bg-rose-400",
  unknown: "bg-slate-400",
};

export default function CrowdPage() {
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [trainResults, setTrainResults] = useState<any[]>([]);
  const [selectedEntity, setSelectedEntity] = useState<{ type: string; id: string; name: string } | null>(null);
  const [estimate, setEstimate] = useState<CrowdEstimate | null>(null);
  const [hotspots, setHotspots] = useState<CrowdHotspot[]>([]);
  const [alerts, setAlerts] = useState<CrowdAlert[]>([]);
  const [reports, setReports] = useState<CrowdReport[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    // Wait for the stored session to load, or a signed-in user is sent to /auth.
    if (!authLoading && !user) {
      router.push("/auth");
      return;
    }
    loadHotspots();
    loadAlerts();
  }, [user, router, authLoading]);

  const search = async () => {
    if (query.length < 2) return;
    try {
      const res = await fetch(`/api/v1/railway/trains?q=${encodeURIComponent(query)}&limit=5`);
      if (res.ok) {
        const data = await res.json();
        setTrainResults(data.results || []);
      }
    } catch {
      // ignore
    }
  };

  const loadCrowdForEntity = async (type: string, id: string, name: string) => {
    setSelectedEntity({ type, id, name });
    setLoading(true);
    setEstimate(null);
    try {
      const endpoint = type === "train"
        ? `/api/v1/crowd/train/${id}`
        : `/api/v1/crowd/station/${id}`;
      const res = await fetch(endpoint);
      if (res.ok) {
        setEstimate(await res.json());
      }
    } catch {
      // ignore
    }
    setLoading(false);
  };

  const loadHotspots = async () => {
    try {
      const res = await fetch("/api/v1/crowd/hotspots?limit=8");
      if (res.ok) {
        const data = await res.json();
        setHotspots(data.hotspots || []);
      }
    } catch {
      // ignore
    }
  };

  const loadAlerts = async () => {
    try {
      const res = await fetch("/api/v1/crowd/alerts?limit=5");
      if (res.ok) {
        const data = await res.json();
        setAlerts(data.alerts || []);
      }
    } catch {
      // ignore
    }
  };

  const loadReports = async (entity?: { type: string; id: string }) => {
    let url = "/api/v1/crowd/reports";
    if (entity) {
      url += `?${entity.type === "train" ? "train_number" : "station_code"}=${entity.id}`;
    }
    try {
      const res = await fetch(url);
      if (res.ok) {
        const data = await res.json();
        setReports(data.reports || []);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    if (selectedEntity) {
      loadReports(selectedEntity);
    }
  }, [selectedEntity]);

  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-6 py-8">
      <div className="mb-7 flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.28em] text-cyan-500">
            <Users className="h-3.5 w-3.5" /> Passenger demand
          </div>
          <h1 className="mt-1.5 bg-gradient-to-r from-white via-cyan-100 to-cyan-400 bg-clip-text font-display text-3xl font-bold text-transparent">
            CrowdSense
          </h1>
          <p className="mt-2 text-slate-400">Passenger demand and crowd intelligence for trains and stations</p>
        </div>
        <span className="rounded-full border border-midnight-600 bg-midnight-800/60 px-3 py-1.5 font-mono text-[10px] uppercase tracking-[0.18em] text-slate-400">
          Estimated from bookings &amp; reports
        </span>
      </div>

      {/* Alerts */}
      {alerts.length > 0 && (
        <div className="mb-6">
          <div className="mb-2 flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.2em] text-slate-500">
            <AlertTriangle className="h-3 w-3 text-amber-400" /> Crowd alerts
            <span className="text-slate-600">{alerts.length}</span>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {alerts.map((a) => (
              <div
                key={a.id}
                className={`flex min-w-0 items-start gap-3 rounded-xl border p-3 ${
                  a.severity === "high"
                    ? "border-rose-500/25 bg-rose-500/[0.07]"
                    : "border-amber-500/25 bg-amber-500/[0.07]"
                }`}
              >
                <AlertTriangle
                  className={`mt-0.5 h-4 w-4 shrink-0 ${
                    a.severity === "high" ? "text-rose-400" : "text-amber-400"
                  }`}
                />
                <div className="min-w-0">
                  <div className="truncate text-sm font-semibold text-white">{a.title}</div>
                  <div className="mt-0.5 line-clamp-2 text-xs text-slate-400">{a.message}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Search */}
        <div className="lg:col-span-1 rounded-2xl border border-midnight-600 bg-midnight-800 p-6">
          <h2 className="font-display text-lg font-semibold text-white mb-4">Search Train/Station</h2>
          <div className="relative mb-4">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && search()}
              placeholder="Train number or name"
              className="w-full rounded-lg border border-midnight-600 bg-midnight-700 py-2.5 pl-9 pr-3 text-sm text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </div>
          <div className="space-y-2 max-h-48 overflow-y-auto mb-6">
            {trainResults.map((t) => (
              <button
                key={t.id}
                onClick={() => loadCrowdForEntity("train", t.number, t.name)}
                className={`w-full text-left rounded-lg p-3 transition ${
                  selectedEntity?.type === "train" && selectedEntity?.id === t.number
                    ? "bg-cyan-500/10 border border-cyan-500/30"
                    : "bg-midnight-700/50 hover:bg-midnight-700 border border-transparent"
                }`}
              >
                <div className="font-mono text-sm text-cyan-400 font-semibold">{t.number}</div>
                <div className="text-xs text-white">{t.name}</div>
              </button>
            ))}
          </div>

          {/* Hotspots */}
          <h3 className="font-display text-sm font-semibold text-slate-300 mb-3 flex items-center gap-2">
            <Flame className="h-4 w-4 text-rose-400" /> Crowd Hotspots
          </h3>
          <div className="space-y-2 max-h-80 overflow-y-auto">
            {hotspots.length === 0 ? (
              <p className="text-sm text-slate-500 text-center py-4">No hotspots detected</p>
            ) : (
              hotspots.map((h) => (
                <button
                  key={h.station_code}
                  onClick={() => loadCrowdForEntity("station", h.station_code, h.station_name)}
                  className={`w-full text-left rounded-lg p-3 transition ${
                    selectedEntity?.type === "station" && selectedEntity?.id === h.station_code
                      ? "bg-cyan-500/10 border border-cyan-500/30"
                      : "bg-midnight-700/50 hover:bg-midnight-700 border border-transparent"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="font-mono text-xs text-cyan-400 font-semibold">{h.station_code}</div>
                      <div className="text-xs text-slate-300">{h.station_name}</div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <div className={`h-2.5 w-2.5 rounded-full ${levelDot[h.crowd_level]}`} />
                      <span className="text-xs text-slate-400">{formatLevel(h.crowd_level)}</span>
                    </div>
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        {/* Crowd Detail */}
        <div className="lg:col-span-2 space-y-6">
          {loading && (
            <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-8 text-center">
              <div className="inline-block h-6 w-6 animate-spin rounded-full border-2 border-cyan-400 border-t-transparent" />
              <p className="mt-3 text-slate-400">Loading crowd data...</p>
            </div>
          )}

          {estimate && (
            <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-6">
              <div className="flex items-start justify-between mb-6">
                <div>
                  <h2 className="font-display text-2xl font-bold text-white">
                    {estimate.entity_name}
                  </h2>
                  <p className="text-sm text-slate-400 mt-1">
                    {estimate.entity_type === "train" ? "Train" : "Station"} • {estimate.entity_id}
                  </p>
                </div>
                <div className="text-right">
                  <div className={`inline-flex items-center gap-2 rounded-full px-3 py-1 ${levelColor[estimate.crowd_level]}`}>
                    <div className={`h-2.5 w-2.5 rounded-full ${levelDot[estimate.crowd_level]}`} />
                    <span className="text-sm font-semibold">{formatLevel(estimate.crowd_level)}</span>
                  </div>
                  <div className="text-xs text-slate-500 mt-1">Score: {estimate.crowd_score}/100</div>
                </div>
              </div>

              {/* Score Bar */}
              <div className="mb-6">
                <div className="flex justify-between text-xs text-slate-400 mb-1.5">
                  <span>Low</span>
                  <span>Very High</span>
                </div>
                <div className="h-3 rounded-full bg-midnight-700 overflow-hidden">
                  <div
                    className={`h-full transition-all ${
                      estimate.crowd_score < 25 ? "bg-emerald-500" :
                      estimate.crowd_score < 50 ? "bg-yellow-500" :
                      estimate.crowd_score < 75 ? "bg-amber-500" : "bg-rose-500"
                    }`}
                    style={{ width: `${estimate.crowd_score}%` }}
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
                <div>
                  <div className="text-xs text-slate-400">Time Window</div>
                  <div className="text-sm font-medium text-white mt-0.5">{estimate.time_window || "—"}</div>
                </div>
                <div>
                  <div className="text-xs text-slate-400">Peak Hour</div>
                  <div className="text-sm font-medium text-white mt-0.5">{estimate.peak_hour || "—"}</div>
                </div>
                <div>
                  <div className="text-xs text-slate-400">Historical Avg</div>
                  <div className="text-sm font-medium text-white mt-0.5">
                    {estimate.historical_avg ?? "—"}%
                  </div>
                </div>
                <div>
                  <div className="text-xs text-slate-400">Confidence</div>
                  <div className="text-sm font-medium text-white mt-0.5">
                    {(estimate.confidence * 100).toFixed(0)}%
                  </div>
                </div>
              </div>

              {/* Provenance */}
              <div className="rounded-xl bg-midnight-700/30 p-4 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Data Source</span>
                  <span className="text-slate-200">{estimate.data_source}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Verified</span>
                  <span className={estimate.is_verified ? "text-emerald-400" : "text-slate-500"}>
                    {estimate.is_verified ? "Yes" : "No"}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Estimated</span>
                  <span className={estimate.is_estimated ? "text-cyan-400" : "text-slate-500"}>
                    {estimate.is_estimated ? "Yes" : "No"}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-slate-400">Simulated</span>
                  <span className={estimate.is_simulated ? "text-violet-400" : "text-slate-500"}>
                    {estimate.is_simulated ? "Yes" : "No"}
                  </span>
                </div>
              </div>

              <div className="mt-4 flex items-start gap-2 rounded-lg bg-midnight-700/30 p-3 text-xs text-slate-400">
                <Info className="h-4 w-4 shrink-0 text-cyan-400 mt-0.5" />
                <p>{estimate.methodology}</p>
              </div>
            </div>
          )}

          {/* Community Reports */}
          {reports.length > 0 && (
            <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-6">
              <h3 className="font-display text-lg font-semibold text-white mb-4 flex items-center gap-2">
                <Users className="h-5 w-5 text-violet-400" /> Community Reports
              </h3>
              <div className="space-y-3">
                {reports.map((r) => (
                  <div key={r.id} className="rounded-xl bg-midnight-700/50 p-4">
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="font-medium text-white">{r.title}</div>
                        <div className="text-xs text-slate-500 mt-0.5">
                          by {r.author_username} • {new Date(r.created_at).toLocaleDateString()}
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="text-xs text-cyan-400">▲ {r.upvotes}</div>
                        {r.is_confirmed && (
                          <div className="text-xs text-emerald-400 mt-0.5">✓ Confirmed</div>
                        )}
                      </div>
                    </div>
                    {r.description && (
                      <p className="text-sm text-slate-400 mt-2">{r.description}</p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {!loading && !estimate && (
            <div className="rounded-2xl border border-midnight-600 bg-midnight-800/50 p-12 text-center">
              <Users className="mx-auto h-12 w-12 text-slate-600" />
              <p className="mt-4 text-slate-400">Search for a train or station to view crowd intelligence</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
