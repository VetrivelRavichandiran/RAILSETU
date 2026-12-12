"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuth } from "@/lib/auth";
import { useRouter } from "next/navigation";
import { Train, MapPin, Clock, Heart, Star, Search, Bell, TrendingUp, AlertTriangle } from "lucide-react";

interface TrainResult {
  id: number;
  number: string;
  name: string;
  train_type: string | null;
  source_station: { code: string; name: string } | null;
  destination_station: { code: string; name: string } | null;
}

interface StationResult {
  id: number;
  code: string;
  name: string;
  city: string | null;
}

interface DashboardData {
  user: { username: string; full_name: string | null; email: string };
  favorite_trains: Array<{ id: number; train: TrainResult }>;
  favorite_stations: Array<{ id: number; station: StationResult }>;
  recent_journeys: any[];
  unread_notifications: number;
}

export default function PassengerDashboard() {
  const { user, token, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<TrainResult[]>([]);
  const [searchType, setSearchType] = useState<"train" | "station">("train");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Wait for the stored session to load, or a signed-in user is sent to /auth.
    if (authLoading) return;
    if (!user) {
      router.push("/auth");
      return;
    }
    fetchDashboard();
  }, [user, token, authLoading]);

  const fetchDashboard = async () => {
    try {
      const res = await fetch("/api/v1/users/dashboard", {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) setDashboard(await res.json());
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    try {
      const endpoint = searchType === "train" ? "trains" : "stations";
      const res = await fetch(`/api/v1/railway/${endpoint}?q=${encodeURIComponent(searchQuery)}`);
      if (res.ok) {
        const data = await res.json();
        setSearchResults(data.results || []);
      }
    } catch {
      // ignore
    }
  };

  const toggleFavTrain = async (trainId: number) => {
    try {
      const res = await fetch(`/api/v1/favorites/trains/${trainId}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) fetchDashboard();
    } catch {
      // ignore
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 sm:px-6 py-12">
        <div className="animate-pulse space-y-6">
          <div className="h-10 w-64 bg-midnight-700 rounded" />
          <div className="h-40 bg-midnight-800 rounded-2xl" />
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="h-64 bg-midnight-800 rounded-2xl" />
            <div className="h-64 bg-midnight-800 rounded-2xl" />
            <div className="h-64 bg-midnight-800 rounded-2xl" />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6 py-8">
      {/* Welcome */}
      <div className="mb-8">
        <h1 className="font-display text-3xl font-bold text-white">
          Welcome back, {dashboard?.user.full_name || dashboard?.user.username || user?.username}
        </h1>
        <p className="mt-1 text-slate-400">Your personalized railway intelligence dashboard</p>
      </div>

      {/* Search */}
      <div className="mb-8 rounded-2xl border border-midnight-600 bg-midnight-800 p-6">
        <h2 className="font-display text-lg font-semibold text-white mb-4 flex items-center gap-2">
          <Search className="h-5 w-5 text-cyan-400" /> Search Trains & Stations
        </h2>
        <div className="flex flex-col sm:flex-row gap-3">
          <div className="flex rounded-lg bg-midnight-700 p-1">
            <button
              onClick={() => { setSearchType("train"); setSearchResults([]); }}
              className={`px-4 py-1.5 rounded-md text-sm font-medium transition ${searchType === "train" ? "bg-cyan-500 text-midnight-900" : "text-slate-400 hover:text-white"}`}
            >
              Train
            </button>
            <button
              onClick={() => { setSearchType("station"); setSearchResults([]); }}
              className={`px-4 py-1.5 rounded-md text-sm font-medium transition ${searchType === "station" ? "bg-cyan-500 text-midnight-900" : "text-slate-400 hover:text-white"}`}
            >
              Station
            </button>
          </div>
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
            placeholder={searchType === "train" ? "Enter train number or name..." : "Enter station code or name..."}
            className="flex-1 rounded-lg border border-midnight-600 bg-midnight-700 px-4 py-2 text-sm text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
          />
          <button
            onClick={handleSearch}
            className="rounded-lg bg-cyan-500 px-6 py-2 text-sm font-semibold text-midnight-900 hover:bg-cyan-400 transition"
          >
            Search
          </button>
        </div>

        {searchResults.length > 0 && (
          <div className="mt-4 rounded-lg border border-midnight-600 bg-midnight-900/50 divide-y divide-midnight-600">
            {searchResults.slice(0, 8).map((r: any) => (
              <div key={r.id} className="flex items-center justify-between p-3 hover:bg-midnight-700/50 transition">
                <div>
                  {searchType === "train" ? (
                    <>
                      <span className="font-mono text-cyan-400 font-semibold">{r.number}</span>
                      <span className="ml-2 text-sm text-white">{r.name}</span>
                      <span className="ml-2 text-xs text-slate-500">
                        {r.source_station?.code} → {r.destination_station?.code}
                      </span>
                    </>
                  ) : (
                    <>
                      <span className="font-mono text-cyan-400 font-semibold">{r.code}</span>
                      <span className="ml-2 text-sm text-white">{r.name}</span>
                      {r.city && <span className="ml-2 text-xs text-slate-500">{r.city}</span>}
                    </>
                  )}
                </div>
                {searchType === "train" && (
                  <button onClick={() => toggleFavTrain(r.id)} className="p-1.5 text-slate-400 hover:text-rose-400">
                    <Heart className="h-4 w-4" />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Dashboard Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Favorites Trains */}
        <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-6">
          <h3 className="font-display text-lg font-semibold text-white flex items-center gap-2 mb-4">
            <Heart className="h-5 w-5 text-rose-400" /> Saved Trains
          </h3>
          {dashboard?.favorite_trains && dashboard.favorite_trains.length > 0 ? (
            <div className="space-y-3">
              {dashboard.favorite_trains.map((ft: any) => (
                <div key={ft.id} className="flex items-center justify-between rounded-lg bg-midnight-700/50 p-3">
                  <div>
                    <div className="font-mono text-cyan-400 font-semibold">{ft.train.number}</div>
                    <div className="text-sm text-slate-300">{ft.train.name}</div>
                    <div className="text-xs text-slate-500">{ft.train.source_station?.code} → {ft.train.destination_station?.code}</div>
                  </div>
                  <button onClick={() => toggleFavTrain(ft.train.id)} className="p-1.5 text-rose-400">
                    <Heart className="h-4 w-4 fill-current" />
                  </button>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-slate-500 text-sm">
              <Heart className="h-8 w-8 mx-auto mb-2 opacity-30" />
              No saved trains yet. Search and save your favorite trains.
            </div>
          )}
        </div>

        {/* Favorites Stations */}
        <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-6">
          <h3 className="font-display text-lg font-semibold text-white flex items-center gap-2 mb-4">
            <MapPin className="h-5 w-5 text-violet-400" /> Saved Stations
          </h3>
          {dashboard?.favorite_stations && dashboard.favorite_stations.length > 0 ? (
            <div className="space-y-3">
              {dashboard.favorite_stations.map((fs: any) => (
                <div key={fs.id} className="rounded-lg bg-midnight-700/50 p-3">
                  <div className="font-mono text-violet-400 font-semibold">{fs.station.code}</div>
                  <div className="text-sm text-slate-300">{fs.station.name}</div>
                  {fs.station.city && <div className="text-xs text-slate-500">{fs.station.city}</div>}
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8 text-slate-500 text-sm">
              <MapPin className="h-8 w-8 mx-auto mb-2 opacity-30" />
              No saved stations yet.
            </div>
          )}
        </div>

        {/* Notifications & Stats */}
        <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-6">
          <h3 className="font-display text-lg font-semibold text-white flex items-center gap-2 mb-4">
            <Bell className="h-5 w-5 text-amber-400" /> Notifications
            {dashboard?.unread_notifications ? (
              <span className="ml-auto rounded-full bg-amber-500/20 px-2.5 py-0.5 text-xs font-medium text-amber-400">
                {dashboard.unread_notifications}
              </span>
            ) : null}
          </h3>
          <div className="space-y-3">
            <div className="rounded-lg bg-midnight-700/50 p-3 border-l-2 border-cyan-500">
              <div className="text-sm font-medium text-white">Welcome to RAILSETU</div>
              <div className="text-xs text-slate-400 mt-1">Your account has been set up successfully.</div>
            </div>
            <div className="rounded-lg bg-midnight-700/50 p-3 border-l-2 border-emerald-500">
              <div className="text-sm font-medium text-white">Platform Ready</div>
              <div className="text-xs text-slate-400 mt-1">Live tracking, predictions, and community reports are available.</div>
            </div>
          </div>
        </div>
      </div>

      {/* Quick Actions */}
      <div className="mt-6 grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          { icon: Train, label: "Live Tracking", href: "/tracking", color: "text-cyan-400" },
          { icon: MapPin, label: "Railway Map", href: "/map", color: "text-violet-400" },
          { icon: TrendingUp, label: "Operations", href: "/admin", color: "text-emerald-400" },
          { icon: AlertTriangle, label: "Reports", href: "/community", color: "text-amber-400" },
        ].map((a) => (
          <Link
            key={a.label}
            href={a.href}
            className="rounded-xl border border-midnight-600 bg-midnight-800 p-4 text-center hover:border-cyan-500/30 transition group"
          >
            <a.icon className={`h-6 w-6 mx-auto mb-2 ${a.color} group-hover:scale-110 transition`} />
            <div className="text-sm font-medium text-slate-300 group-hover:text-white">{a.label}</div>
          </Link>
        ))}
      </div>
    </div>
  );
}
