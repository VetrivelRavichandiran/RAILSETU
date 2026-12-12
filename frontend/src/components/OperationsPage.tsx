"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import {
  Activity, Train, AlertTriangle, TrendingUp, Clock,
  BarChart3, MapPin, Users, Shield, Database,
} from "lucide-react";
import { useAuth } from "@/lib/auth";

const API = "/api/v1";

export default function AdminPage() {
  const { user, token, isLoading } = useAuth();
  const router = useRouter();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeTab, setActiveTab] = useState("overview");

  useEffect(() => {
    if (isLoading) return;
    if (!user) {
      router.push("/auth");
      return;
    }
    // The admin page is for administrators only. Data access stays on the server.
    if (user.role !== "admin") return;
    void fetchOperations();
  }, [user, token, isLoading]);

  async function fetchOperations() {
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API}/operations/full`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (res.ok) {
        setData(await res.json());
      } else {
        setData(null);
        setError(
          res.status === 401 || res.status === 403
            ? "Sign in again to view operations data."
            : `Could not load operations data (error ${res.status}).`
        );
      }
    } catch {
      setData(null);
      setError("Could not reach the API. Is the backend running?");
    }
    setLoading(false);
  }

  if (!isLoading && user && user.role !== "admin") {
    return (
      <div className="min-h-screen bg-midnight-950 px-4 py-16">
        <div className="mx-auto max-w-md rounded-2xl border border-midnight-600 bg-midnight-800 p-8 text-center">
          <Shield className="mx-auto h-10 w-10 text-amber-400" />
          <h1 className="mt-4 font-display text-xl font-semibold text-white">
            Admin access only
          </h1>
          <p className="mt-2 text-sm text-slate-400">
            The Operations Centre shows network-wide analytics for administrators.
            Your account does not have the admin role.
          </p>
          <button
            onClick={() => router.push("/passenger")}
            className="mt-6 rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-midnight-950 transition hover:bg-cyan-400"
          >
            Back to dashboard
          </button>
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-midnight-950 flex items-center justify-center">
        <div className="text-slate-400">Loading Operations Centre...</div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="min-h-screen bg-midnight-950 flex flex-col items-center justify-center gap-3">
        <div className="text-rose-400">{error || "Failed to load operations data"}</div>
        <button
          onClick={fetchOperations}
          className="rounded-lg border border-midnight-600 px-4 py-2 text-sm text-slate-300 transition hover:text-white"
        >
          Try again
        </button>
      </div>
    );
  }

  const overview = data.overview;
  const freshness = data.data_freshness;

  return (
    <div className="min-h-screen bg-midnight-950">
      <div className="mx-auto max-w-7xl px-4 py-8">
        {/* Header */}
        <div className="mb-8 flex items-center justify-between">
          <div>
            <h1 className="font-display text-3xl font-bold text-white">Operations Intelligence Centre</h1>
            <p className="mt-2 text-slate-400">
              Railway network analytics and monitoring
            </p>
          </div>
          <button
            onClick={fetchOperations}
            className="rounded-lg border border-midnight-600 px-4 py-2 text-sm text-slate-300 hover:text-white transition"
          >
            Refresh
          </button>
        </div>

        {/* Data Freshness Banner */}
        <div className="mb-6 rounded-lg border border-midnight-600 bg-midnight-800/50 p-4">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-sm">
            <Database className="h-4 w-4 text-slate-400" />
            <span className="text-slate-400">Data Freshness:</span>
            {Object.entries(freshness).map(([source, info]: [string, any]) => (
              <span key={source} className="flex items-center gap-1">
                <span className="capitalize text-slate-300">{source}:</span>
                <span className={`px-2 py-0.5 rounded-full text-xs ${
                  info.freshness === "live" ? "bg-emerald-500/10 text-emerald-400" :
                  info.freshness === "recent" ? "bg-cyan-500/10 text-cyan-400" :
                  info.freshness === "stale" ? "bg-amber-500/10 text-amber-400" :
                  "bg-slate-500/10 text-slate-400"
                }`}>
                  {info.freshness}
                </span>
              </span>
            ))}
          </div>
        </div>

        {/* KPI Cards */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8">
          <KPICard
            icon={Train}
            label="Total Trains"
            value={overview.total_trains}
            sub={`Active: ${overview.active_trains}`}
            color="cyan"
          />
          <KPICard
            icon={MapPin}
            label="Stations"
            value={overview.total_stations}
            sub="Major hubs tracked"
            color="blue"
          />
          <KPICard
            icon={Activity}
            label="On-Time Rate"
            value={`${overview.on_time_percentage}%`}
            sub={`${overview.delayed_trains} delayed`}
            color={overview.on_time_percentage >= 70 ? "emerald" : "amber"}
          />
          <KPICard
            icon={AlertTriangle}
            label="Avg Delay"
            value={`${overview.avg_delay_minutes}m`}
            sub="Network average"
            color="rose"
          />
        </div>

        {/* Tabs */}
        <div className="mb-6 flex flex-wrap gap-2 border-b border-midnight-600">
          {["overview", "delays", "stations", "community", "alerts"].map(tab => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`whitespace-nowrap px-4 py-2 text-sm capitalize transition ${
                activeTab === tab
                  ? "border-b-2 border-cyan-400 text-cyan-400"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>

        {/* Tab Content */}
        {activeTab === "overview" && (
          <div className="space-y-6">
            {/* Delay Distribution */}
            <div className="rounded-xl border border-midnight-600 bg-midnight-800 p-6">
              <h2 className="mb-4 font-display text-lg font-semibold text-white flex items-center gap-2">
                <BarChart3 className="h-5 w-5 text-cyan-400" />
                Delay Distribution
              </h2>
              <div className="space-y-3">
                {data.delay_distribution.map((d: any, i: number) => (
                  <div key={i} className="flex items-center gap-4">
                    <span className="w-20 text-sm text-slate-400">{d.range_label}</span>
                    <div className="flex-1 h-6 bg-midnight-700 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-cyan-500 to-blue-500 rounded-full transition-all"
                        style={{ width: `${d.percentage}%` }}
                      />
                    </div>
                    <span className="w-16 text-right text-sm text-slate-300">{d.count}</span>
                    <span className="w-12 text-right text-sm text-slate-500">{d.percentage}%</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Punctuality Trends */}
            <div className="rounded-xl border border-midnight-600 bg-midnight-800 p-6">
              <h2 className="mb-4 font-display text-lg font-semibold text-white flex items-center gap-2">
                <TrendingUp className="h-5 w-5 text-cyan-400" />
                Punctuality Trends (7 days)
              </h2>
              <div className="grid grid-cols-7 gap-2">
                {data.punctuality_trends.map((t: any, i: number) => (
                  <div key={i} className="text-center rounded-lg bg-midnight-700 p-3">
                    <div className="text-xs text-slate-500 mb-1">{t.date.slice(5)}</div>
                    <div className="text-lg font-bold text-white">{t.on_time_percentage}%</div>
                    <div className="text-xs text-slate-400">avg {t.avg_delay_minutes}m</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Provider Health */}
            <div className="rounded-xl border border-midnight-600 bg-midnight-800 p-6">
              <h2 className="mb-4 font-display text-lg font-semibold text-white flex items-center gap-2">
                <Shield className="h-5 w-5 text-cyan-400" />
                Provider Health
              </h2>
              <div className="space-y-3">
                {data.provider_health.map((p: any, i: number) => (
                  <div key={i} className="flex items-center justify-between rounded-lg bg-midnight-700 p-3">
                    <span className="text-slate-200">{p.name}</span>
                    <span className={`px-2 py-1 rounded-full text-xs ${
                      p.status === "active" || p.status === "configured"
                        ? "bg-emerald-500/10 text-emerald-400"
                        : "bg-slate-500/10 text-slate-400"
                    }`}>
                      {p.status}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {activeTab === "delays" && (
          <div className="rounded-xl border border-midnight-600 bg-midnight-800 p-6">
            <h2 className="mb-4 font-display text-lg font-semibold text-white">Delayed Trains</h2>
            {data.delayed_trains.length === 0 ? (
              <p className="text-slate-400">No delayed trains in current data.</p>
            ) : (
              <div className="space-y-3">
                {data.delayed_trains.map((t: any, i: number) => (
                  <div key={i} className="flex items-center justify-between rounded-lg bg-midnight-700 p-4">
                    <div>
                      <div className="font-medium text-white">{t.train_number} — {t.train_name}</div>
                      <div className="text-sm text-slate-400">
                        {t.current_station ? `At ${t.current_station}` : "Location unknown"}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className={`text-lg font-bold ${
                        t.delay_minutes > 30 ? "text-rose-400" : "text-amber-400"
                      }`}>
                        +{t.delay_minutes}m
                      </div>
                      <div className="text-xs text-slate-500">{t.status}</div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {activeTab === "stations" && (
          <div className="rounded-xl border border-midnight-600 bg-midnight-800 p-6">
            <h2 className="mb-4 font-display text-lg font-semibold text-white">Station Activity</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-midnight-600 text-slate-400">
                    <th className="text-left py-2">Station</th>
                    <th className="text-right py-2">Trains</th>
                    <th className="text-right py-2">Avg Delay</th>
                    <th className="text-right py-2">Reports</th>
                    <th className="text-right py-2">Crowd</th>
                  </tr>
                </thead>
                <tbody>
                  {data.station_activity.map((s: any, i: number) => (
                    <tr key={i} className="border-b border-midnight-700">
                      <td className="py-3">
                        <div className="font-medium text-white">{s.station_code}</div>
                        <div className="text-xs text-slate-500">{s.station_name}</div>
                      </td>
                      <td className="text-right text-slate-300">{s.trains_passing}</td>
                      <td className="text-right text-slate-300">{s.avg_delay_minutes}m</td>
                      <td className="text-right text-slate-300">{s.reports_count}</td>
                      <td className="text-right">
                        <span className={`px-2 py-0.5 rounded-full text-xs ${
                          s.crowd_level === "high" ? "bg-rose-500/10 text-rose-400" :
                          s.crowd_level === "moderate" ? "bg-amber-500/10 text-amber-400" :
                          "bg-emerald-500/10 text-emerald-400"
                        }`}>
                          {s.crowd_level}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {activeTab === "community" && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="rounded-xl border border-midnight-600 bg-midnight-800 p-6">
              <h2 className="mb-4 font-display text-lg font-semibold text-white">Community Analytics</h2>
              <div className="space-y-3">
                <StatRow label="Total Reports" value={data.community_analytics.total_reports} />
                <StatRow label="Active Reports" value={data.community_analytics.active_reports} />
                <StatRow label="Confirmed" value={data.community_analytics.confirmed_reports} />
                <StatRow label="Confirmation Rate" value={`${data.community_analytics.confirmation_rate}%`} />
              </div>
            </div>
            <div className="rounded-xl border border-midnight-600 bg-midnight-800 p-6">
              <h2 className="mb-4 font-display text-lg font-semibold text-white">Incident Distribution</h2>
              <div className="space-y-2">
                {data.incident_distribution.map((inc: any, i: number) => (
                  <div key={i} className="flex items-center justify-between">
                    <span className="capitalize text-slate-300">{inc.category}</span>
                    <span className="text-slate-400">{inc.count}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {activeTab === "alerts" && (
          <div className="rounded-xl border border-midnight-600 bg-midnight-800 p-6">
            <h2 className="mb-4 font-display text-lg font-semibold text-white">Operational Alerts</h2>
            {data.operational_alerts.length === 0 ? (
              <p className="text-slate-400">No active alerts.</p>
            ) : (
              <div className="space-y-3">
                {data.operational_alerts.map((a: any, i: number) => (
                  <div
                    key={i}
                    className={`rounded-lg p-4 border ${
                      a.severity === "high"
                        ? "bg-rose-500/5 border-rose-500/30"
                        : "bg-amber-500/5 border-amber-500/30"
                    }`}
                  >
                    <div className="flex items-center gap-2 mb-1">
                      <AlertTriangle className={`h-4 w-4 ${
                        a.severity === "high" ? "text-rose-400" : "text-amber-400"
                      }`} />
                      <span className="font-medium text-white">{a.title}</span>
                    </div>
                    <p className="text-sm text-slate-400">{a.message}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Data Limitations */}
        <div className="mt-8 rounded-lg border border-midnight-700 bg-midnight-900 p-4">
          <p className="text-xs text-slate-500">
            <strong>Note:</strong> This is NOT an official railway control centre. Analytics based on seed/demo data and community reports.
            Live provider data appears only when RailRadar returns results.
          </p>
        </div>
      </div>
    </div>
  );
}

function KPICard({ icon: Icon, label, value, sub, color }: {
  icon: any;
  label: string;
  value: string | number;
  sub: string;
  color: "cyan" | "blue" | "emerald" | "amber" | "rose";
}) {
  const colorMap = {
    cyan: "from-cyan-500/10 to-cyan-500/5 border-cyan-500/20",
    blue: "from-blue-500/10 to-blue-500/5 border-blue-500/20",
    emerald: "from-emerald-500/10 to-emerald-500/5 border-emerald-500/20",
    amber: "from-amber-500/10 to-amber-500/5 border-amber-500/20",
    rose: "from-rose-500/10 to-rose-500/5 border-rose-500/20",
  };
  const iconColorMap = {
    cyan: "text-cyan-400",
    blue: "text-blue-400",
    emerald: "text-emerald-400",
    amber: "text-amber-400",
    rose: "text-rose-400",
  };

  return (
    <div className={`rounded-xl border bg-gradient-to-br p-5 ${colorMap[color]}`}>
      <div className="flex items-center gap-2 mb-2">
        <Icon className={`h-4 w-4 ${iconColorMap[color]}`} />
        <span className="text-sm text-slate-400">{label}</span>
      </div>
      <div className="text-2xl font-bold text-white">{value}</div>
      <div className="text-xs text-slate-500 mt-1">{sub}</div>
    </div>
  );
}

function StatRow({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="flex items-center justify-between py-2 border-b border-midnight-700 last:border-0">
      <span className="text-slate-400">{label}</span>
      <span className="text-white font-medium">{value}</span>
    </div>
  );
}
