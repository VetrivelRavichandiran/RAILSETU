"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/lib/auth";
import { useRouter } from "next/navigation";
import {
  Train, MapPin, Bell, Clock, Heart, Star, Search, Settings,
  CheckCircle, XCircle, AlertTriangle, TrendingUp, Navigation,
  Bookmark, History, SlidersHorizontal, ToggleLeft, ToggleRight, Trash2,
} from "lucide-react";

interface TrainInfo {
  id: number;
  number: string;
  name: string;
  source_station: { code: string; name: string } | null;
  destination_station: { code: string; name: string } | null;
}

interface StationInfo {
  id: number;
  code: string;
  name: string;
}

interface SavedJourney {
  id: number;
  train: TrainInfo | null;
  from_station: StationInfo | null;
  to_station: StationInfo | null;
  travel_date: string | null;
  is_active: boolean;
  created_at: string;
}

interface JourneyHistoryItem {
  id: number;
  train: TrainInfo | null;
  from_station: StationInfo | null;
  to_station: StationInfo | null;
  actual_delay_minutes: number;
  completed_at: string;
}

interface TrackingSubscription {
  id: number;
  train: TrainInfo;
  is_active: boolean;
  last_notified_delay: number;
}

interface Notification {
  id: number;
  type: string;
  title: string;
  message: string | null;
  is_read: boolean;
  created_at: string;
}

interface NotificationPreference {
  id: number;
  notification_type: string;
  is_enabled: boolean;
  threshold_minutes: number;
}

type Tab = "journeys" | "subscriptions" | "notifications" | "preferences" | "history";

export default function SmartJourneysPage() {
  const { user, token, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<Tab>("journeys");
  const [loading, setLoading] = useState(true);
  const [saveError, setSaveError] = useState("");

  // Data states
  const [savedJourneys, setSavedJourneys] = useState<SavedJourney[]>([]);
  const [history, setHistory] = useState<JourneyHistoryItem[]>([]);
  const [subscriptions, setSubscriptions] = useState<TrackingSubscription[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [preferences, setPreferences] = useState<NotificationPreference[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  // Form states
  const [trainNumber, setTrainNumber] = useState("");
  const [fromCode, setFromCode] = useState("");
  const [toCode, setToCode] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [searchType, setSearchType] = useState<"train" | "station">("train");
  const [searchResults, setSearchResults] = useState<any[]>([]);

  useEffect(() => {
    // Wait for the stored session to load, or a signed-in user is sent to /auth.
    if (authLoading) return;
    if (!user) {
      router.push("/auth");
      return;
    }
    loadData();
  }, [user, token, activeTab, authLoading]);

  const authHeaders = { Authorization: `Bearer ${token}` };

  const loadData = async () => {
    setLoading(true);
    try {
      const [journeysRes, subsRes, notifsRes, prefsRes, historyRes, unreadRes] =
        await Promise.all([
          fetch("/api/v1/journeys-notifications/saved", { headers: authHeaders }),
          fetch("/api/v1/journeys-notifications/subscriptions", { headers: authHeaders }),
          fetch("/api/v1/journeys-notifications/notifications?limit=20", { headers: authHeaders }),
          fetch("/api/v1/journeys-notifications/preferences", { headers: authHeaders }),
          fetch("/api/v1/journeys-notifications/history", { headers: authHeaders }),
          fetch("/api/v1/journeys-notifications/notifications/unread-count", { headers: authHeaders }),
        ]);

      if (journeysRes.ok) setSavedJourneys(await journeysRes.json());
      if (subsRes.ok) setSubscriptions(await subsRes.json());
      if (notifsRes.ok) {
        const nd = await notifsRes.json();
        setNotifications(nd.notifications || []);
      }
      if (prefsRes.ok) setPreferences(await prefsRes.json());
      if (historyRes.ok) setHistory(await historyRes.json());
      if (unreadRes.ok) {
        const ud = await unreadRes.json();
        setUnreadCount(ud.unread_count || 0);
      }
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  const handleSaveJourney = async () => {
    setSaveError("");
    if (!trainNumber && !fromCode && !toCode) {
      setSaveError("Enter a train number, a from station, or a to station.");
      return;
    }
    try {
      const res = await fetch("/api/v1/journeys-notifications/saved", {
        method: "POST",
        headers: { ...authHeaders, "Content-Type": "application/json" },
        body: JSON.stringify({
          train_number: trainNumber || null,
          from_station_code: fromCode || null,
          to_station_code: toCode || null,
        }),
      });
      if (res.ok) {
        setTrainNumber("");
        setFromCode("");
        setToCode("");
        loadData();
      } else {
        const body = await res.json().catch(() => ({}));
        setSaveError(
          typeof body.detail === "string"
            ? body.detail
            : "The journey could not be saved."
        );
      }
    } catch {
      setSaveError("The server could not be reached. Try again.");
    }
  };

  const toggleJourneyActive = async (id: number, isActive: boolean) => {
    try {
      const res = await fetch(`/api/v1/journeys-notifications/saved/${id}?is_active=${!isActive}`, {
        method: "PATCH",
        headers: authHeaders,
      });
      if (res.ok) loadData();
    } catch {
      // ignore
    }
  };

  const deleteJourney = async (id: number) => {
    if (!window.confirm("Remove this saved journey?")) return;
    try {
      const res = await fetch(`/api/v1/journeys-notifications/saved/${id}`, {
        method: "DELETE",
        headers: authHeaders,
      });
      if (res.ok) loadData();
    } catch {
      // ignore
    }
  };

  const completeJourney = async (id: number) => {
    try {
      const res = await fetch(`/api/v1/journeys-notifications/saved/${id}/complete`, {
        method: "POST",
        headers: authHeaders,
      });
      if (res.ok) loadData();
    } catch {
      // ignore
    }
  };

  const subscribeTracking = async (trainId: number) => {
    try {
      const res = await fetch(`/api/v1/journeys-notifications/subscribe/${trainId}`, {
        method: "POST",
        headers: authHeaders,
      });
      if (res.ok) loadData();
    } catch {
      // ignore
    }
  };

  const unsubscribeTracking = async (trainId: number) => {
    try {
      const res = await fetch(`/api/v1/journeys-notifications/unsubscribe/${trainId}`, {
        method: "DELETE",
        headers: authHeaders,
      });
      if (res.ok) loadData();
    } catch {
      // ignore
    }
  };

  const markAllRead = async () => {
    try {
      const res = await fetch("/api/v1/journeys-notifications/notifications/mark-all-read", {
        method: "POST",
        headers: authHeaders,
      });
      if (res.ok) {
        setUnreadCount(0);
        loadData();
      }
    } catch {
      // ignore
    }
  };

  const togglePreference = async (type: string, enabled: boolean, threshold: number) => {
    try {
      const res = await fetch(`/api/v1/journeys-notifications/preferences/${type}`, {
        method: "PATCH",
        headers: { ...authHeaders, "Content-Type": "application/json" },
        body: JSON.stringify({ is_enabled: enabled, threshold_minutes: threshold }),
      });
      if (res.ok) loadData();
    } catch {
      // ignore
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

  const tabs: { key: Tab; label: string; icon: any; count?: number }[] = [
    { key: "journeys", label: "Saved Journeys", icon: Bookmark },
    { key: "subscriptions", label: "Tracking", icon: Navigation, count: subscriptions.length },
    { key: "notifications", label: "Notifications", icon: Bell, count: unreadCount },
    { key: "preferences", label: "Preferences", icon: SlidersHorizontal },
    { key: "history", label: "History", icon: History, count: history.length },
  ];

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 sm:px-6 py-12">
        <div className="animate-pulse space-y-6">
          <div className="h-10 w-64 bg-midnight-700 rounded" />
          <div className="h-12 bg-midnight-800 rounded-xl" />
          <div className="h-96 bg-midnight-800 rounded-2xl" />
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6 py-8">
      {/* Header */}
      <div className="mb-8">
        <h1 className="font-display text-3xl font-bold text-white flex items-center gap-3">
          <Bookmark className="h-8 w-8 text-cyan-400" />
          Smart Journeys & Notifications
        </h1>
        <p className="mt-1 text-slate-400">Manage your journeys, tracking subscriptions, and alerts</p>
      </div>

      {/* Tabs */}
      <div className="mb-6 flex flex-wrap gap-2">
        {tabs.map((t) => (
          <button
            key={t.key}
            onClick={() => setActiveTab(t.key)}
            className={`flex items-center gap-2 rounded-lg px-4 py-2.5 text-sm font-medium transition ${
              activeTab === t.key
                ? "bg-cyan-500 text-midnight-900"
                : "bg-midnight-800 text-slate-400 hover:text-white border border-midnight-600"
            }`}
          >
            <t.icon className="h-4 w-4" />
            {t.label}
            {t.count !== undefined && t.count > 0 && (
              <span className={`ml-1 rounded-full px-2 py-0.5 text-xs ${
                activeTab === t.key ? "bg-midnight-900/30 text-midnight-900" : "bg-midnight-700 text-slate-300"
              }`}>
                {t.count}
              </span>
            )}
          </button>
        ))}
      </div>

      {/* Save Journey Form */}
      {activeTab === "journeys" && (
        <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-6 mb-6">
          <h2 className="font-display text-lg font-semibold text-white mb-4 flex items-center gap-2">
            <Star className="h-5 w-5 text-cyan-400" /> Save a New Journey
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <input
              type="text"
              value={trainNumber}
              onChange={(e) => setTrainNumber(e.target.value)}
              placeholder="Train number (optional)"
              className="rounded-lg border border-midnight-600 bg-midnight-700 px-4 py-2 text-sm text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
            <input
              type="text"
              value={fromCode}
              onChange={(e) => setFromCode(e.target.value)}
              placeholder="From station code"
              className="rounded-lg border border-midnight-600 bg-midnight-700 px-4 py-2 text-sm text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
            <input
              type="text"
              value={toCode}
              onChange={(e) => setToCode(e.target.value)}
              placeholder="To station code"
              className="rounded-lg border border-midnight-600 bg-midnight-700 px-4 py-2 text-sm text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
            <button
              onClick={handleSaveJourney}
              className="rounded-lg bg-cyan-500 px-6 py-2 text-sm font-semibold text-midnight-900 hover:bg-cyan-400 transition"
            >
              Save Journey
            </button>
          </div>
          {saveError && (
            <p role="alert" className="mt-3 text-sm text-amber-300">
              {saveError}
            </p>
          )}
        </div>
      )}

      {/* Content */}
      <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-6">
        {/* Journeys Tab */}
        {activeTab === "journeys" && (
          <div>
            {savedJourneys.length > 0 ? (
              <div className="space-y-3">
                {savedJourneys.map((j) => (
                  <div key={j.id} className="flex items-center justify-between rounded-lg bg-midnight-700/50 p-4 border-l-2 border-cyan-500">
                    <div className="flex-1">
                      <div className="flex items-center gap-3">
                        {j.train ? (
                          <>
                            <span className="font-mono text-cyan-400 font-semibold">{j.train.number}</span>
                            <span className="text-sm text-white">{j.train.name}</span>
                          </>
                        ) : (
                          <span className="text-sm text-slate-400">Manual journey</span>
                        )}
                        {j.from_station && j.to_station && (
                          <span className="text-xs text-slate-500">
                            {j.from_station.code} → {j.to_station.code}
                          </span>
                        )}
                      </div>
                      {j.travel_date && (
                        <div className="text-xs text-slate-500 mt-1 flex items-center gap-1">
                          <Clock className="h-3 w-3" /> {new Date(j.travel_date).toLocaleDateString()}
                        </div>
                      )}
                      <div className="text-xs text-slate-500 mt-1">
                        {j.is_active ? (
                          <span className="text-emerald-400 flex items-center gap-1">
                            <CheckCircle className="h-3 w-3" /> Active
                          </span>
                        ) : (
                          <span className="text-slate-500 flex items-center gap-1">
                            <XCircle className="h-3 w-3" /> Completed
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {j.is_active ? (
                        <>
                          <button
                            onClick={() => subscribeTracking(j.train?.id || 0)}
                            disabled={!j.train}
                            className="p-2 text-cyan-400 hover:text-cyan-300 disabled:opacity-30 disabled:cursor-not-allowed"
                            title="Track this train"
                          >
                            <Navigation className="h-4 w-4" />
                          </button>
                          <button
                            onClick={() => completeJourney(j.id)}
                            className="p-2 text-emerald-400 hover:text-emerald-300"
                            title="Mark as completed"
                          >
                            <CheckCircle className="h-4 w-4" />
                          </button>
                        </>
                      ) : null}
                      <button
                        onClick={() => toggleJourneyActive(j.id, j.is_active)}
                        className="p-2 text-slate-400 hover:text-white"
                        title={j.is_active ? "Complete journey" : "Re-activate"}
                      >
                        {j.is_active ? <XCircle className="h-4 w-4" /> : <RotateCw className="h-4 w-4" />}
                      </button>
                      <button
                        onClick={() => deleteJourney(j.id)}
                        className="p-2 text-slate-400 hover:text-rose-400"
                        title="Remove journey"
                        aria-label="Remove journey"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-12 text-slate-500">
                <Bookmark className="h-10 w-10 mx-auto mb-3 opacity-30" />
                <p>No saved journeys yet. Use the form above to save your first journey.</p>
              </div>
            )}
          </div>
        )}

        {/* Subscriptions Tab */}
        {activeTab === "subscriptions" && (
          <div>
            {subscriptions.length > 0 ? (
              <div className="space-y-3">
                {subscriptions.map((s) => (
                  <div key={s.id} className="flex items-center justify-between rounded-lg bg-midnight-700/50 p-4 border-l-2 border-emerald-500">
                    <div>
                      <div className="flex items-center gap-3">
                        <span className="font-mono text-emerald-400 font-semibold">{s.train.number}</span>
                        <span className="text-sm text-white">{s.train.name}</span>
                      </div>
                      <div className="text-xs text-slate-500 mt-1">
                        {s.train.source_station?.code} → {s.train.destination_station?.code}
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="text-xs text-emerald-400 flex items-center gap-1">
                        <CheckCircle className="h-3 w-3" /> Tracking
                      </span>
                      <button
                        onClick={() => unsubscribeTracking(s.train.id)}
                        className="p-2 text-slate-400 hover:text-rose-400"
                        title="Unsubscribe"
                      >
                        <XCircle className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-12 text-slate-500">
                <Navigation className="h-10 w-10 mx-auto mb-3 opacity-30" />
                <p>No active tracking subscriptions. Subscribe to trains from your saved journeys.</p>
              </div>
            )}
          </div>
        )}

        {/* Notifications Tab */}
        {activeTab === "notifications" && (
          <div>
            {unreadCount > 0 && (
              <div className="mb-4 flex justify-end">
                <button
                  onClick={markAllRead}
                  className="text-sm text-cyan-400 hover:text-cyan-300 flex items-center gap-1"
                >
                  <CheckCircle className="h-4 w-4" /> Mark all as read
                </button>
              </div>
            )}
            {notifications.length > 0 ? (
              <div className="space-y-3">
                {notifications.map((n) => (
                  <div
                    key={n.id}
                    className={`rounded-lg p-4 border-l-2 ${
                      n.is_read
                        ? "bg-midnight-700/30 border-slate-600"
                        : "bg-midnight-700/50 border-cyan-500"
                    }`}
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <span className={`text-sm font-medium ${n.is_read ? "text-slate-300" : "text-white"}`}>
                            {n.title}
                          </span>
                          {!n.is_read && (
                            <span className="h-2 w-2 rounded-full bg-cyan-400" />
                          )}
                          <span className="text-xs text-slate-500 uppercase">{n.type}</span>
                        </div>
                        {n.message && (
                          <p className="text-sm text-slate-400 mt-1">{n.message}</p>
                        )}
                        <div className="text-xs text-slate-600 mt-2">
                          {new Date(n.created_at).toLocaleString()}
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-12 text-slate-500">
                <Bell className="h-10 w-10 mx-auto mb-3 opacity-30" />
                <p>No notifications yet. You&apos;ll be alerted about delays, arrivals, and crowd levels.</p>
              </div>
            )}
          </div>
        )}

        {/* Preferences Tab */}
        {activeTab === "preferences" && (
          <div className="space-y-4">
            {preferences.map((p) => (
              <div key={p.id} className="flex items-center justify-between rounded-lg bg-midnight-700/50 p-4">
                <div>
                  <div className="text-sm font-medium text-white capitalize">{p.notification_type} Alerts</div>
                  <div className="text-xs text-slate-500 mt-1">
                    {p.notification_type === "eta" && "Get notified about ETA changes"}
                    {p.notification_type === "delay" && `Alert when delay exceeds ${p.threshold_minutes} min`}
                    {p.notification_type === "crowd" && "High crowd level alerts"}
                    {p.notification_type === "community" && "Community report confirmations"}
                    {p.notification_type === "system" && "System and maintenance updates"}
                  </div>
                </div>
                <div className="flex items-center gap-4">
                  {p.notification_type !== "system" && (
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-slate-500">Threshold:</span>
                      <select
                        value={p.threshold_minutes}
                        onChange={(e) =>
                          togglePreference(p.notification_type, p.is_enabled, parseInt(e.target.value))
                        }
                        className="rounded bg-midnight-600 border border-midnight-500 px-2 py-1 text-xs text-white"
                      >
                        <option value="5">5 min</option>
                        <option value="10">10 min</option>
                        <option value="15">15 min</option>
                        <option value="30">30 min</option>
                        <option value="60">60 min</option>
                      </select>
                    </div>
                  )}
                  <button
                    onClick={() =>
                      togglePreference(p.notification_type, !p.is_enabled, p.threshold_minutes)
                    }
                    className="text-cyan-400"
                  >
                    {p.is_enabled ? (
                      <ToggleRight className="h-7 w-7" />
                    ) : (
                      <ToggleLeft className="h-7 w-7 text-slate-600" />
                    )}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* History Tab */}
        {activeTab === "history" && (
          <div>
            {history.length > 0 ? (
              <div className="space-y-3">
                {history.map((h) => (
                  <div key={h.id} className="flex items-center justify-between rounded-lg bg-midnight-700/50 p-4 border-l-2 border-slate-600">
                    <div>
                      <div className="flex items-center gap-3">
                        {h.train ? (
                          <>
                            <span className="font-mono text-slate-300 font-semibold">{h.train.number}</span>
                            <span className="text-sm text-slate-400">{h.train.name}</span>
                          </>
                        ) : (
                          <span className="text-sm text-slate-500">Manual journey</span>
                        )}
                        {h.from_station && h.to_station && (
                          <span className="text-xs text-slate-600">
                            {h.from_station.code} → {h.to_station.code}
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-slate-600 mt-1">
                        Completed: {new Date(h.completed_at).toLocaleDateString()}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className={`text-sm font-medium ${h.actual_delay_minutes > 0 ? "text-amber-400" : "text-emerald-400"}`}>
                        {h.actual_delay_minutes > 0 ? `+${h.actual_delay_minutes} min` : "On time"}
                      </div>
                      <div className="text-xs text-slate-600">delay</div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-12 text-slate-500">
                <History className="h-10 w-10 mx-auto mb-3 opacity-30" />
                <p>No journey history yet. Complete your first journey to see it here.</p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function RotateCw({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
      <path d="M21 2v6h-6M3 12a9 9 0 0 1 15-6.7L21 8" />
      <path d="M3 22v-6h6M21 12a9 9 0 0 1-15 6.7L3 16" />
    </svg>
  );
}
