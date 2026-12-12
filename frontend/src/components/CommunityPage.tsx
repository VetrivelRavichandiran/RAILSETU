"use client";

import { useState, useEffect } from "react";
import { useAuth } from "@/lib/auth";
import {
  MessageSquare, AlertTriangle, Users, CheckCircle, XCircle,
  ThumbsUp, Shield, Clock, MapPin, Train, Send, Filter,
} from "lucide-react";

const API = "/api/v1";

const CATEGORIES = [
  { value: "delay", label: "Delay", icon: Clock, color: "text-amber-400" },
  { value: "crowd", label: "Crowd", icon: Users, color: "text-orange-400" },
  { value: "cleanliness", label: "Cleanliness", icon: CheckCircle, color: "text-emerald-400" },
  { value: "safety", label: "Safety", icon: Shield, color: "text-blue-400" },
  { value: "facility", label: "Facility", icon: MapPin, color: "text-cyan-400" },
  { value: "staff", label: "Staff", icon: Users, color: "text-violet-400" },
  { value: "disruption", label: "Disruption", icon: AlertTriangle, color: "text-rose-400" },
  { value: "other", label: "Other", icon: MessageSquare, color: "text-slate-400" },
];

export default function CommunityPage() {
  const { token, user } = useAuth();
  const [reports, setReports] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [filterCategory, setFilterCategory] = useState<string | null>(null);
  const [filterStation, setFilterStation] = useState<string | null>(null);

  // Form state
  const [formData, setFormData] = useState({
    train_number: "",
    station_code: "",
    category: "delay",
    title: "",
    description: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitSuccess, setSubmitSuccess] = useState(false);

  useEffect(() => {
    // Reports need a token, so load them again when the stored session arrives.
    if (!token) {
      setLoading(false);
      return;
    }
    void fetchReports();
  }, [filterCategory, filterStation, token]);

  async function fetchReports() {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (filterCategory) params.set("category", filterCategory);
      if (filterStation) params.set("station_code", filterStation);

      const res = await fetch(`${API}/community/reports?${params}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (res.ok) {
        const data = await res.json();
        setReports(data.reports || []);
      }
    } catch (e) {
      console.error("Failed to fetch reports", e);
    }
    setLoading(false);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!token) return;
    setSubmitting(true);
    setSubmitError(null);
    setSubmitSuccess(false);

    try {
      const params = new URLSearchParams();
      if (formData.train_number) params.set("train_number", formData.train_number);
      if (formData.station_code) params.set("station_code", formData.station_code);
      params.set("category", formData.category);
      params.set("title", formData.title);
      if (formData.description) params.set("description", formData.description);

      const res = await fetch(`${API}/community/reports?${params}`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
      });

      if (res.ok) {
        setSubmitSuccess(true);
        setFormData({ train_number: "", station_code: "", category: "delay", title: "", description: "" });
        setShowForm(false);
        fetchReports();
      } else {
        const err = await res.json();
        setSubmitError(err.detail || "Failed to create report");
      }
    } catch (e) {
      setSubmitError("Network error");
    }
    setSubmitting(false);
  }

  async function handleVote(reportId: number, voteType: string) {
    if (!token) return;
    try {
      const res = await fetch(
        `${API}/community/reports/${reportId}/vote?vote_type=${voteType}`,
        {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` },
        }
      );
      if (res.ok) {
        fetchReports();
      }
    } catch (e) {
      console.error("Vote failed", e);
    }
  }

  function getCategoryInfo(value: string) {
    return CATEGORIES.find(c => c.value === value) || CATEGORIES[CATEGORIES.length - 1];
  }

  return (
    <div className="min-h-screen bg-midnight-950">
      <div className="mx-auto max-w-6xl px-4 py-8">
        {/* Header */}
        <div className="mb-8">
          <h1 className="font-display text-3xl font-bold text-white">Community Intelligence</h1>
          <p className="mt-2 text-slate-400">
            Passenger-generated railway information. Report issues, confirm reports, and help fellow travelers.
          </p>
        </div>

        {/* Action Bar */}
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <Filter className="h-4 w-4 text-slate-400" />
            <select
              value={filterCategory || ""}
              onChange={e => setFilterCategory(e.target.value || null)}
              className="rounded-lg border border-midnight-600 bg-midnight-800 px-3 py-2 text-sm text-slate-200"
            >
              <option value="">All Categories</option>
              {CATEGORIES.map(c => (
                <option key={c.value} value={c.value}>{c.label}</option>
              ))}
            </select>
            <input
              type="text"
              placeholder="Filter by station code..."
              value={filterStation || ""}
              onChange={e => setFilterStation(e.target.value || null)}
              className="rounded-lg border border-midnight-600 bg-midnight-800 px-3 py-2 text-sm text-slate-200 w-40"
            />
          </div>

          {user && (
            <button
              onClick={() => setShowForm(!showForm)}
              className="flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-sm font-medium text-midnight-900 hover:bg-cyan-400 transition"
            >
              <Send className="h-4 w-4" />
              New Report
            </button>
          )}
        </div>

        {/* Report Form */}
        {showForm && user && (
          <form onSubmit={handleSubmit} className="mb-8 rounded-xl border border-midnight-600 bg-midnight-800 p-6">
            <h2 className="mb-4 font-display text-lg font-semibold text-white">Submit a Report</h2>
            {submitError && (
              <div className="mb-4 rounded-lg bg-rose-500/10 border border-rose-500/30 px-4 py-2 text-sm text-rose-400">
                {submitError}
              </div>
            )}
            {submitSuccess && (
              <div className="mb-4 rounded-lg bg-emerald-500/10 border border-emerald-500/30 px-4 py-2 text-sm text-emerald-400">
                Report submitted successfully!
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
              <div>
                <label className="mb-1 block text-sm text-slate-400">Train Number (optional)</label>
                <input
                  type="text"
                  placeholder="e.g. 12301"
                  value={formData.train_number}
                  onChange={e => setFormData({ ...formData, train_number: e.target.value })}
                  className="w-full rounded-lg border border-midnight-600 bg-midnight-700 px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-sm text-slate-400">Station Code (optional)</label>
                <input
                  type="text"
                  placeholder="e.g. NDLS"
                  value={formData.station_code}
                  onChange={e => setFormData({ ...formData, station_code: e.target.value.toUpperCase() })}
                  className="w-full rounded-lg border border-midnight-600 bg-midnight-700 px-3 py-2 text-sm text-white"
                />
              </div>
            </div>

            <div className="mb-4">
              <label className="mb-1 block text-sm text-slate-400">Category</label>
              <div className="flex flex-wrap gap-2">
                {CATEGORIES.map(c => {
                  const Icon = c.icon;
                  return (
                    <button
                      key={c.value}
                      type="button"
                      onClick={() => setFormData({ ...formData, category: c.value })}
                      className={`flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-sm transition ${
                        formData.category === c.value
                          ? "border-cyan-500 bg-cyan-500/10 text-cyan-400"
                          : "border-midnight-600 text-slate-400 hover:border-midnight-500"
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {c.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="mb-4">
              <label className="mb-1 block text-sm text-slate-400">Title</label>
              <input
                type="text"
                required
                minLength={5}
                maxLength={255}
                placeholder="Brief description of the issue"
                value={formData.title}
                onChange={e => setFormData({ ...formData, title: e.target.value })}
                className="w-full rounded-lg border border-midnight-600 bg-midnight-700 px-3 py-2 text-sm text-white"
              />
            </div>

            <div className="mb-4">
              <label className="mb-1 block text-sm text-slate-400">Description (optional)</label>
              <textarea
                maxLength={2000}
                rows={3}
                placeholder="Additional details..."
                value={formData.description}
                onChange={e => setFormData({ ...formData, description: e.target.value })}
                className="w-full rounded-lg border border-midnight-600 bg-midnight-700 px-3 py-2 text-sm text-white"
              />
            </div>

            <div className="flex gap-3">
              <button
                type="submit"
                disabled={submitting}
                className="rounded-lg bg-cyan-500 px-4 py-2 text-sm font-medium text-midnight-900 hover:bg-cyan-400 transition disabled:opacity-50"
              >
                {submitting ? "Submitting..." : "Submit Report"}
              </button>
              <button
                type="button"
                onClick={() => setShowForm(false)}
                className="rounded-lg border border-midnight-600 px-4 py-2 text-sm text-slate-400 hover:text-white transition"
              >
                Cancel
              </button>
            </div>
          </form>
        )}

        {/* Reports List */}
        {loading ? (
          <div className="space-y-4">
            {[1, 2, 3].map(i => (
              <div key={i} className="rounded-xl border border-midnight-600 bg-midnight-800 p-6 animate-pulse">
                <div className="h-4 w-1/3 bg-midnight-600 rounded mb-3" />
                <div className="h-3 w-2/3 bg-midnight-700 rounded" />
              </div>
            ))}
          </div>
        ) : reports.length === 0 ? (
          <div className="rounded-xl border border-midnight-600 bg-midnight-800 p-12 text-center">
            <MessageSquare className="mx-auto h-12 w-12 text-midnight-600 mb-4" />
            <p className="text-slate-400">
              {token
                ? "No reports yet. Be the first to share information!"
                : "Sign in to read community reports."}
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {reports.map(report => {
              const cat = getCategoryInfo(report.category);
              const CatIcon = cat.icon;
              return (
                <div
                  key={report.id}
                  className="rounded-xl border border-midnight-600 bg-midnight-800 p-6 hover:border-midnight-500 transition"
                >
                  <div className="flex items-start justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <div className={`flex h-8 w-8 items-center justify-center rounded-lg bg-midnight-700 ${cat.color}`}>
                        <CatIcon className="h-4 w-4" />
                      </div>
                      <div>
                        <h3 className="font-medium text-white">{report.title}</h3>
                        <p className="text-xs text-slate-500">
                          by {report.author_username} • {new Date(report.created_at).toLocaleDateString()}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {report.is_confirmed && (
                        <span className="flex items-center gap-1 rounded-full bg-emerald-500/10 px-2 py-0.5 text-xs text-emerald-400">
                          <CheckCircle className="h-3 w-3" /> Confirmed
                        </span>
                      )}
                      <span className={`rounded-full px-2 py-0.5 text-xs ${
                        report.trust_score >= 2 ? "bg-cyan-500/10 text-cyan-400" :
                        report.trust_score >= 1 ? "bg-midnight-700 text-slate-400" :
                        "bg-rose-500/10 text-rose-400"
                      }`}>
                        Trust: {report.trust_score.toFixed(1)}
                      </span>
                    </div>
                  </div>

                  {report.description && (
                    <p className="mb-4 text-sm text-slate-400">{report.description}</p>
                  )}

                  <div className="flex items-center gap-4 text-sm">
                    {report.train_number && (
                      <span className="flex items-center gap-1 text-slate-500">
                        <Train className="h-3.5 w-3.5" /> {report.train_number}
                      </span>
                    )}
                    {report.station_code && (
                      <span className="flex items-center gap-1 text-slate-500">
                        <MapPin className="h-3.5 w-3.5" /> {report.station_code}
                      </span>
                    )}
                    <span className="text-slate-600 text-xs ml-auto">
                      Source: {report.source.toUpperCase()}
                    </span>
                  </div>

                  {user && (
                    <div className="mt-4 flex items-center gap-3 border-t border-midnight-700 pt-4">
                      <button
                        onClick={() => handleVote(report.id, "upvote")}
                        className={`flex items-center gap-1 text-sm transition ${
                          report.user_vote === "upvote" ? "text-cyan-400" : "text-slate-500 hover:text-cyan-400"
                        }`}
                      >
                        <ThumbsUp className="h-4 w-4" /> {report.upvotes}
                      </button>
                      <button
                        onClick={() => handleVote(report.id, "confirm")}
                        className={`flex items-center gap-1 text-sm transition ${
                          report.user_vote === "confirm" ? "text-emerald-400" : "text-slate-500 hover:text-emerald-400"
                        }`}
                      >
                        <CheckCircle className="h-4 w-4" /> Confirm
                      </button>
                      <button
                        onClick={() => handleVote(report.id, "dispute")}
                        className={`flex items-center gap-1 text-sm transition ${
                          report.user_vote === "dispute" ? "text-rose-400" : "text-slate-500 hover:text-rose-400"
                        }`}
                      >
                        <XCircle className="h-4 w-4" /> Dispute {report.downvotes > 0 && `(${report.downvotes})`}
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
