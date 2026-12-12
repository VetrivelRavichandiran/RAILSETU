"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/lib/auth";
import { useRouter } from "next/navigation";
import { Search, TrendingUp, Clock, AlertTriangle, BarChart3, Info, CheckCircle } from "lucide-react";

interface Prediction {
  train_number: string;
  station_code: string;
  scheduled_arrival: string | null;
  predicted_arrival: string | null;
  delay_minutes: number | null;
  confidence: number;
  model_version: string;
  method: string;
  uncertainty_minutes: number | null;
}

interface Evaluation {
  metric: string;
  value: number;
  sample_size: number;
  description: string;
}

export default function PredictionPage() {
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();
  const [trainQuery, setTrainQuery] = useState("");
  const [trainResults, setTrainResults] = useState<any[]>([]);
  const [selectedTrain, setSelectedTrain] = useState<string | null>(null);
  const [predictions, setPredictions] = useState<Prediction[]>([]);
  const [evaluation, setEvaluation] = useState<Evaluation[]>([]);
  const [punctuality, setPunctuality] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    // Wait for the stored session to load, or a signed-in user is sent to /auth.
    if (!authLoading && !user) router.push("/auth");
  }, [user, router, authLoading]);

  const searchTrains = async () => {
    if (trainQuery.length < 2) return;
    try {
      const res = await fetch(`/api/v1/railway/trains?q=${encodeURIComponent(trainQuery)}&limit=5`);
      if (res.ok) {
        const data = await res.json();
        setTrainResults(data.results || []);
      }
    } catch {
      // ignore
    }
  };

  const loadPredictions = async (trainNumber: string) => {
    setSelectedTrain(trainNumber);
    setLoading(true);
    setPredictions([]);
    setPunctuality(null);

    try {
      // Get train route to find stations
      const routeRes = await fetch(`/api/v1/railway/trains/${trainNumber}`);
      if (!routeRes.ok) { setLoading(false); return; }
      const routeData = await routeRes.json();
      const stops = routeData.route_stops || [];

      // Get predictions for each stop
      const predPromises = stops.slice(0, 5).map(async (stop: any) => {
        try {
          const res = await fetch(`/api/v1/predict/eta/${trainNumber}/${stop.station_code}`);
          if (res.ok) return await res.json();
          return null;
        } catch {
          return null;
        }
      });

      const results = (await Promise.all(predPromises)).filter(Boolean);
      setPredictions(results as Prediction[]);

      // Get punctuality
      const punctRes = await fetch(`/api/v1/predict/punctuality/${trainNumber}`);
      if (punctRes.ok) {
        setPunctuality(await punctRes.json());
      }
    } catch {
      // ignore
    }
    setLoading(false);
  };

  const loadEvaluation = async () => {
    try {
      const res = await fetch("/api/v1/predict/evaluation");
      if (res.ok) {
        const data = await res.json();
        setEvaluation(data.evaluation || []);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadEvaluation();
  }, []);

  // Metrics with a zero sample size carry no information; show them as one note.
  const usableEvaluation = evaluation.filter((e) => e.sample_size > 0);

  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-6 py-8">
      <div className="mb-7">
        <div className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.28em] text-cyan-500">
          <BarChart3 className="h-3.5 w-3.5" /> Statistical forecasting
        </div>
        <h1 className="mt-1.5 font-display text-3xl font-bold text-white">Predictive ETA &amp; Delay Intelligence</h1>
        <p className="mt-2 text-slate-400">Delay predictions with a transparent statistical method — never a live signal.</p>
      </div>

      {/* Model Evaluation */}
      {evaluation.length > 0 && (
        <div className="panel mb-8 p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-white">
              <BarChart3 className="h-5 w-5 text-cyan-400" /> Model Performance
            </h2>
            <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
              Backtested on stored arrivals
            </span>
          </div>
          {usableEvaluation.length > 0 ? (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              {usableEvaluation.map((e, i) => (
                <div key={i} className="rounded-xl border border-midnight-600/60 bg-midnight-950/40 p-4">
                  <div className="font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">{e.metric}</div>
                  <div className="mt-1 font-display text-2xl font-bold text-cyan-300">
                    {e.value}
                    {e.metric === "MAE" || e.metric === "RMSE" ? " min" : e.metric === "MAE_le_10" ? "%" : ""}
                  </div>
                  <div className="mt-1 text-xs text-slate-500">{e.description}</div>
                  <div className="mt-1 font-mono text-[10px] text-slate-600">n={e.sample_size}</div>
                </div>
              ))}
            </div>
          ) : (
            <div className="flex items-start gap-3 rounded-xl border border-dashed border-midnight-500/70 bg-midnight-950/40 p-4">
              <BarChart3 className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" />
              <p className="text-sm leading-relaxed text-slate-400">
                No completed journeys have been evaluated yet, so there are no accuracy numbers to
                show. Metrics appear here after trains finish their routes.
              </p>
            </div>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Search */}
        <div className="lg:col-span-1 rounded-2xl border border-midnight-600 bg-midnight-800 p-6">
          <h2 className="font-display text-lg font-semibold text-white mb-4">Select Train</h2>
          <div className="relative mb-4">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
            <input
              type="text"
              value={trainQuery}
              onChange={(e) => setTrainQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && searchTrains()}
              placeholder="Train number or name"
              className="w-full rounded-lg border border-midnight-600 bg-midnight-700 py-2.5 pl-9 pr-3 text-sm text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </div>
          <div className="space-y-2 max-h-96 overflow-y-auto">
            {trainResults.length === 0 ? (
              <p className="text-sm text-slate-500 text-center py-8">Search for a train</p>
            ) : (
              trainResults.map((t) => (
                <button
                  key={t.id}
                  onClick={() => loadPredictions(t.number)}
                  className={`w-full text-left rounded-lg p-3 transition ${selectedTrain === t.number ? "bg-cyan-500/10 border border-cyan-500/30" : "bg-midnight-700/50 hover:bg-midnight-700 border border-transparent"}`}
                >
                  <div className="font-mono text-sm text-cyan-400 font-semibold">{t.number}</div>
                  <div className="text-xs text-white">{t.name}</div>
                </button>
              ))
            )}
          </div>
        </div>

        {/* Predictions */}
        <div className="lg:col-span-2 space-y-6">
          {loading && (
            <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-8 text-center">
              <div className="inline-block h-6 w-6 animate-spin rounded-full border-2 border-cyan-400 border-t-transparent" />
              <p className="mt-3 text-slate-400">Computing predictions...</p>
            </div>
          )}

          {punctuality && (
            <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-6">
              <h3 className="font-display text-lg font-semibold text-white mb-4 flex items-center gap-2">
                <TrendingUp className="h-5 w-5 text-violet-400" /> Historical Punctuality
              </h3>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <div>
                  <div className="text-sm text-slate-400">Sample Size</div>
                  <div className="font-display text-xl font-bold text-white">{punctuality.sample_size}</div>
                </div>
                <div>
                  <div className="text-sm text-slate-400">Avg Delay</div>
                  <div className="font-display text-xl font-bold text-amber-400">
                    {punctuality.avg_delay ?? "—"} min
                  </div>
                </div>
                <div>
                  <div className="text-sm text-slate-400">On Time</div>
                  <div className="font-display text-xl font-bold text-emerald-400">
                    {punctuality.pct_on_time ?? "—"}%
                  </div>
                </div>
                <div>
                  <div className="text-sm text-slate-400">Delayed</div>
                  <div className="font-display text-xl font-bold text-rose-400">
                    {punctuality.pct_delayed ?? "—"}%
                  </div>
                </div>
              </div>
            </div>
          )}

          {predictions.length > 0 && (
            <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-6">
              <h3 className="font-display text-lg font-semibold text-white mb-4 flex items-center gap-2">
                <Clock className="h-5 w-5 text-cyan-400" /> ETA Predictions
              </h3>
              <div className="space-y-3">
                {predictions.map((p, i) => (
                  <div key={i} className="rounded-xl bg-midnight-700/50 p-4">
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-mono text-sm text-cyan-400 font-semibold">{p.station_code}</span>
                      <span className={`text-xs px-2 py-0.5 rounded ${
                        (p.delay_minutes || 0) > 15 ? "bg-amber-500/20 text-amber-300" :
                        (p.delay_minutes || 0) > 0 ? "bg-yellow-500/20 text-yellow-300" :
                        "bg-emerald-500/20 text-emerald-300"
                      }`}>
                        {(p.delay_minutes || 0) > 0 ? `+${p.delay_minutes} min` : "On time"}
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-2 text-xs">
                      <div>
                        <span className="text-slate-500">Scheduled: </span>
                        <span className="text-slate-300">
                          {p.scheduled_arrival ? new Date(p.scheduled_arrival).toLocaleTimeString() : "—"}
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-500">Predicted: </span>
                        <span className="text-white font-medium">
                          {p.predicted_arrival ? new Date(p.predicted_arrival).toLocaleTimeString() : "—"}
                        </span>
                      </div>
                    </div>
                    <div className="mt-2 flex items-center gap-4 text-xs text-slate-500">
                      <span>Confidence: {(p.confidence * 100).toFixed(0)}%</span>
                      <span>Uncertainty: ±{p.uncertainty_minutes ?? "—"} min</span>
                      <span className="flex items-center gap-1"><CheckCircle className="h-3 w-3" /> {p.method}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {!loading && predictions.length === 0 && selectedTrain && (
            <div className="rounded-2xl border border-midnight-600 bg-midnight-800 p-8 text-center">
              <AlertTriangle className="mx-auto h-8 w-8 text-amber-400 mb-3" />
              <p className="text-slate-400">No predictions available for this train yet.</p>
              <p className="text-xs text-slate-500 mt-1">Predictions require historical tracking data.</p>
            </div>
          )}

          <div className="rounded-xl bg-midnight-700/30 border border-midnight-600 p-4 flex gap-3">
            <Info className="h-5 w-5 text-cyan-400 shrink-0 mt-0.5" />
            <div className="text-xs text-slate-400">
              <p className="font-medium text-slate-300 mb-1">Prediction Methodology</p>
              <p>
                Predictions use a transparent statistical model combining current delay observations (70% weight)
                with historical punctuality patterns (30% weight). Confidence decreases as uncertainty increases.
                No complex ML is used until sufficient historical data is available.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
