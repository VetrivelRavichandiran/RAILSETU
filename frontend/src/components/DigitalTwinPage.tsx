"use client";

import { useEffect, useRef, useState } from "react";
import {
  Play, RotateCcw, Clock, AlertTriangle, Info, History,
  TrendingUp, Gauge, Radio, Cpu, GitCompare, Zap, Move3d,
  Layers, Activity, Eye,
} from "lucide-react";

const API = "/api/v1";

interface RouteStopSummary {
  station_code: string;
  station_name: string;
  sequence: number;
}

interface TrainSummary {
  id: number;
  number: string;
  name: string;
  source_station: { code: string; name: string } | null;
  destination_station: { code: string; name: string } | null;
  route_stops: RouteStopSummary[];
}

interface TimelineStop {
  sequence: number;
  station_code: string;
  station_name: string;
  scheduled_arrival: string | null;
  scheduled_departure: string | null;
  simulated_arrival: string | null;
  simulated_departure: string | null;
  simulated_delay_minutes: number;
  is_affected: boolean;
}

interface SimulationResult {
  train_number: string;
  train_name: string;
  scenario_name: string;
  disruption_type: string;
  input_delay_minutes: number;
  max_delay_minutes: number;
  total_delay_propagation: number;
  downstream_impact: string;
  uncertainty_note: string;
  assumptions: string[];
  affected_stations: { station_code?: string; station_name?: string; delay_minutes?: number }[];
  simulated_timeline: TimelineStop[];
}

interface HistoryItem {
  train_number: string;
  delay_minutes: number;
  created_at: string;
}

interface SceneStop {
  code: string;
  name?: string;
  delay: number;
}

const PRESETS = [
  { label: "Signal fail", delay: 30, type: "signal" },
  { label: "Weather", delay: 60, type: "weather" },
  { label: "Mechanical", delay: 90, type: "mechanical" },
];

const delayColor = (ratio: number) => {
  if (ratio >= 0.66) return "#FB7185";
  if (ratio >= 0.33) return "#FBBF24";
  return "#22D3EE";
};

/* ------------------------------------------------------------------ */
/* 3D hologram scene: a perspective route board with delay columns     */
/* ------------------------------------------------------------------ */
function HoloScene({
  stops,
  trainNumber,
  trainName,
  simulated,
  running,
  orbit,
}: {
  stops: SceneStop[];
  trainNumber: string;
  trainName?: string;
  simulated: boolean;
  running: boolean;
  orbit: { x: number; z: number };
}) {
  const maxDelay = Math.max(1, ...stops.map((stop) => stop.delay));
  const count = Math.max(stops.length, 2);
  const step = count > 1 ? 620 / (count - 1) : 0;

  return (
    <div className="relative h-[360px] w-full overflow-hidden sm:h-[430px]" style={{ perspective: "1350px" }}>
      {/* atmosphere */}
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_50%_10%,rgba(0,180,255,0.18),transparent_65%)]" />
      <div className="grid-lines pointer-events-none absolute inset-0 opacity-25" />
      <div className="pointer-events-none absolute inset-x-0 top-1/2 h-px bg-gradient-to-r from-transparent via-cyan-400/25 to-transparent" />

      <div className="absolute inset-0 scale-[0.46] sm:scale-[0.8] lg:scale-100" style={{ transformStyle: "preserve-3d" }}>
      <div
        className="absolute inset-0"
        style={{
          transformStyle: "preserve-3d",
          transform: `rotateX(${orbit.x}deg) rotateZ(${orbit.z}deg)`,
          transition: "transform 80ms linear",
        }}
      >
        {/* floor plane */}
        <div
          className="twin-floor absolute left-1/2 top-1/2"
          style={{
            width: 780,
            height: 250,
            transform: "translate(-50%, -50%) translateZ(0px)",
          }}
        />

        {/* rails and sleepers */}
        <div
          className="absolute left-1/2 top-1/2"
          style={{ width: 720, height: 2, transform: "translate(-50%,-50%) translate3d(0,-10px,2px)" }}
        >
          <div className="h-full w-full bg-gradient-to-r from-transparent via-cyan-300/70 to-transparent shadow-[0_0_12px_rgba(0,212,255,0.7)]" />
        </div>
        <div
          className="absolute left-1/2 top-1/2"
          style={{ width: 720, height: 2, transform: "translate(-50%,-50%) translate3d(0,10px,2px)" }}
        >
          <div className="h-full w-full bg-gradient-to-r from-transparent via-cyan-300/55 to-transparent" />
        </div>
        <div
          className="absolute left-1/2 top-1/2"
          style={{
            width: 720,
            height: 46,
            transform: "translate(-50%,-50%) translateZ(1px)",
            backgroundImage:
              "repeating-linear-gradient(90deg, rgba(125,231,255,0.22) 0 2px, transparent 2px 22px)",
            maskImage: "linear-gradient(to right, transparent, black 12%, black 88%, transparent)",
            WebkitMaskImage:
              "linear-gradient(to right, transparent, black 12%, black 88%, transparent)",
          }}
        />

        {/* station columns */}
        {stops.map((stop, index) => {
          const x = -310 + index * step;
          const ratio = stop.delay / maxDelay;
          const height = 18 + ratio * 126;
          const color = delayColor(ratio);
          const tiles = Math.max(3, Math.round(height / 8));
          return (
            <div
              key={`${stop.code}-${index}`}
              className="absolute left-1/2 top-1/2"
              style={{
                width: 26,
                height: 26,
                transformStyle: "preserve-3d",
                transform: `translate(-50%,-50%) translate3d(${x}px, 0, 0)`,
              }}
            >
              <div
                className="absolute inset-0 rounded-md border"
                style={{
                  borderColor: `${color}88`,
                  background: "rgba(0,212,255,0.10)",
                  boxShadow: `0 0 18px ${color}44`,
                }}
              />
              {Array.from({ length: tiles }).map((_, tile) => (
                <div
                  key={tile}
                  className="twin-station-bar absolute"
                  style={{
                    left: 2,
                    top: 2,
                    width: 22,
                    height: 22,
                    transform: `translateZ(${5 + tile * 9}px)`,
                    border: `1px solid ${color}`,
                    background:
                      tile % 3 === 0
                        ? `${color}55`
                        : "linear-gradient(180deg, rgba(8,20,34,0.55), rgba(8,20,34,0.18))",
                    opacity: 0.35 + (0.55 * (tile + 1)) / tiles,
                  }}
                />
              ))}
              <div
                className="absolute rounded-full"
                style={{
                  left: -7,
                  top: -7,
                  width: 40,
                  height: 40,
                  transform: `translateZ(${10 + tiles * 9}px)`,
                  border: `1px solid ${color}`,
                  boxShadow: `0 0 20px ${color}`,
                  opacity: stop.delay > 0 ? 0.85 : 0.35,
                }}
              />
              <div
                className="absolute rounded-full"
                style={{
                  left: 5,
                  top: 5,
                  width: 16,
                  height: 16,
                  transform: `translateZ(${12 + tiles * 9}px)`,
                  background: color,
                  boxShadow: `0 0 16px 4px ${color}`,
                  opacity: stop.delay > 0 ? 0.9 : 0.45,
                }}
              />
            </div>
          );
        })}

        {/* train pod: six long coaches gliding over the route */}
        <div className="absolute inset-0" style={{ transformStyle: "preserve-3d" }}>
          <div
            className={`absolute inset-0 ${running ? "animate-twin-travel" : ""}`}
            style={{ transformStyle: "preserve-3d" }}
          >
            {[-149, -90, -31, 29, 88, 147].map((offset, coachIndex) => (
              <div
                key={offset}
                className="absolute left-1/2 top-1/2"
                style={{
                  width: 56,
                  height: 26,
                  transformStyle: "preserve-3d",
                  transform: `translate(-50%,-50%) translate3d(${offset}px, 0, ${22 + coachIndex * 0.3}px)`,
                }}
              >
                {/* ground shadow */}
                <div
                  className="absolute"
                  style={{
                    left: -8,
                    right: -8,
                    bottom: -14,
                    height: 12,
                    borderRadius: "50%",
                    background:
                      "radial-gradient(ellipse at center, rgba(0,212,255,0.4), transparent 72%)",
                    filter: "blur(2px)",
                  }}
                />
                {/* coupling to the next coach */}
                <div
                  className="absolute"
                  style={{
                    left: -5,
                    top: 10,
                    width: 7,
                    height: 4,
                    borderRadius: 1,
                    background: "#0E7490",
                    boxShadow: "0 0 6px rgba(34,211,238,0.7)",
                  }}
                />
                {/* body */}
                <div
                  className="absolute inset-0 rounded-[6px] border border-cyan-300/85"
                  style={{
                    background:
                      "linear-gradient(155deg, rgba(90,238,255,0.8), rgba(12,74,110,0.92) 46%, rgba(3,12,22,0.96) 100%)",
                    boxShadow:
                      "0 0 22px rgba(0,212,255,0.5), inset 0 1px 0 rgba(255,255,255,0.45)",
                  }}
                />
                {/* roof line */}
                <div
                  className="absolute rounded-[3px]"
                  style={{
                    left: 3,
                    right: 3,
                    top: 2,
                    height: 3,
                    background:
                      "linear-gradient(90deg, rgba(226,254,255,0.9), rgba(90,220,255,0.35))",
                  }}
                />
                {/* lit window band */}
                <div
                  className="absolute overflow-hidden"
                  style={{
                    left: 6,
                    right: 6,
                    top: 9,
                    height: 9,
                    borderRadius: 2,
                    background:
                      "linear-gradient(180deg, rgba(2,20,34,0.92), rgba(4,40,60,0.8))",
                    border: "1px solid rgba(180,240,255,0.5)",
                    boxShadow: "inset 0 0 8px rgba(125,231,255,0.7)",
                  }}
                >
                  <div
                    className="absolute inset-y-[1px] left-[2px] right-[2px]"
                    style={{
                      backgroundImage:
                        "repeating-linear-gradient(90deg, rgba(125,231,255,0.85) 0 5px, transparent 5px 9px)",
                      opacity: 0.8,
                      borderRadius: 1,
                    }}
                  />
                </div>
                {/* undercarriage + class stripe */}
                <div
                  className="absolute rounded-[2px]"
                  style={{
                    left: 5,
                    right: 5,
                    bottom: 2,
                    height: 2,
                    background: "rgba(0,212,255,0.5)",
                  }}
                />
                <div
                  className="absolute"
                  style={{
                    left: 4,
                    right: 4,
                    bottom: 5,
                    height: 1.5,
                    background:
                      "linear-gradient(90deg, rgba(34,211,238,0.95), rgba(167,139,250,0.85))",
                  }}
                />
                {/* head lamp on the lead coach, tail lamp on the last one */}
                {coachIndex === 5 && (
                  <div
                    className="absolute rounded-full"
                    style={{
                      right: -4,
                      top: 8,
                      width: 9,
                      height: 9,
                      background: "#EAFDFF",
                      boxShadow: "0 0 24px 8px rgba(190,250,255,0.9)",
                    }}
                  />
                )}
                {coachIndex === 0 && (
                  <div
                    className="absolute rounded-full"
                    style={{
                      left: -3,
                      top: 9,
                      width: 7,
                      height: 7,
                      background: "#FF6B8A",
                      boxShadow: "0 0 16px 5px rgba(255,80,120,0.85)",
                    }}
                  />
                )}
              </div>
            ))}
            {/* headlight cone ahead of the train */}
            <div
              className="absolute left-1/2 top-1/2"
              style={{
                width: 270,
                height: 76,
                transform: "translate(-4%,-50%) translate3d(206px,0,22px) rotateZ(-2deg)",
                background:
                  "linear-gradient(90deg, rgba(190,250,255,0.3), transparent 84%)",
                clipPath: "polygon(0 38%, 100% 0, 100% 100%, 0 62%)",
                filter: "blur(7px)",
                opacity: 0.38,
                pointerEvents: "none",
              }}
            />
          </div>
        </div>

        {/* floating orbit ring */}
        <div
          className="animate-twin-pulse absolute left-1/2 top-1/2 rounded-full border border-cyan-400/[0.14]"
          style={{ width: 380, height: 380, transform: "translate(-50%,-50%) translateZ(64px)" }}
        />
      </div>
      </div>

      {/* HUD overlays */}
      <div className="pointer-events-none absolute left-4 top-4 font-mono text-[10px] uppercase tracking-[0.24em] text-cyan-300/90">
        <div className="flex items-center gap-2">
          <Radio className="h-3 w-3 animate-pulse" /> Digital twin · sector 04
        </div>
        <div className="mt-1 max-w-[220px] truncate text-slate-500">
          {trainNumber ? `${trainNumber}${trainName ? ` · ${trainName}` : ""}` : "Select a train"}
        </div>
      </div>
      <div className="pointer-events-none absolute right-4 top-4 hidden text-right font-mono text-[10px] uppercase tracking-[0.2em] text-slate-500 sm:block">
        <div>
          Stations <span className="text-cyan-300">{stops.length || "—"}</span>
        </div>
        <div className="mt-1">
          Peak <span className="text-rose-300">{simulated ? `+${maxDelay}m` : "—"}</span>
        </div>
      </div>

      <div className="pointer-events-none absolute inset-x-0 bottom-3 hidden items-center justify-center gap-3 font-mono text-[9px] uppercase tracking-[0.24em] text-slate-600 sm:flex">
        <span className="flex items-center gap-1">
          <span className="h-1.5 w-1.5 rounded-full bg-cyan-400" /> on time
        </span>
        <span className="flex items-center gap-1">
          <span className="h-1.5 w-1.5 rounded-full bg-amber-400" /> moderate
        </span>
        <span className="flex items-center gap-1">
          <span className="h-1.5 w-1.5 rounded-full bg-rose-400" /> delayed
        </span>
        <span className="hidden sm:inline">· drag to orbit</span>
      </div>
    </div>
  );
}

function DelayCorridor({ stops }: { stops: TimelineStop[] }) {
  const W = 1000;
  const H = 300;
  const LEFT = 56;
  const RIGHT = 56;
  const BASE = 218;
  const maxDelay = Math.max(1, ...stops.map((s) => s.simulated_delay_minutes));
  const step = stops.length > 1 ? (W - LEFT - RIGHT) / (stops.length - 1) : 0;

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="w-full"
      role="img"
      aria-label="Simulated delay profile along the route. Bars show delay at each station."
    >
      <defs>
        <linearGradient id="corridorBar" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FF6B8A" stopOpacity="0.95" />
          <stop offset="100%" stopColor="#7C3AED" stopOpacity="0.35" />
        </linearGradient>
        <linearGradient id="corridorCalm" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#22D3EE" stopOpacity="0.8" />
          <stop offset="100%" stopColor="#0369A1" stopOpacity="0.2" />
        </linearGradient>
        <linearGradient id="corridorFloor" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#00B4FF" stopOpacity="0.18" />
          <stop offset="100%" stopColor="#00B4FF" stopOpacity="0" />
        </linearGradient>
      </defs>

      <polygon points={`0,${H} ${W},${H} ${W - 120},${BASE} 120,${BASE}`} fill="url(#corridorFloor)" />
      {Array.from({ length: 13 }).map((_, i) => (
        <line
          key={`gv${i}`}
          x1={LEFT + (i * (W - LEFT - RIGHT)) / 12}
          y1={BASE}
          x2={-40 + (i * (W + 80)) / 12}
          y2={H}
          stroke="#1BA3CC"
          strokeWidth="0.7"
          opacity="0.18"
        />
      ))}

      <line
        x1={LEFT - 20}
        y1={BASE}
        x2={W - RIGHT + 20}
        y2={BASE}
        stroke="#38D6FF"
        strokeWidth="1"
        opacity="0.35"
        strokeDasharray="8 8"
      />

      {stops.map((stop, i) => {
        const x = LEFT + i * step;
        const delay = stop.simulated_delay_minutes;
        const height = 12 + (delay / maxDelay) * 132;
        const top = BASE - height;
        const depth = 16;
        return (
          <g key={`${stop.sequence}-${stop.station_code}`}>
            <rect
              x={x - 13}
              y={top}
              width={26}
              height={height}
              rx={2}
              fill={delay > 0 ? "url(#corridorBar)" : "url(#corridorCalm)"}
              stroke={delay > 0 ? "#FF8FA3" : "#5BE3FF"}
              strokeWidth="0.9"
              opacity={delay > 0 ? 0.9 : 0.5}
            />
            <polygon
              points={`${x - 13},${top} ${x + 13},${top} ${x + 21},${top - depth} ${x - 5},${top - depth}`}
              fill={delay > 0 ? "#FF9EB1" : "#7DE7FF"}
              opacity={0.55}
            />
            <polygon
              points={`${x + 13},${top} ${x + 21},${top - depth} ${x + 21},${BASE - depth} ${x + 13},${BASE}`}
              fill={delay > 0 ? "#B33B63" : "#0E7490"}
              opacity={0.45}
            />
            <ellipse cx={x} cy={BASE + 4} rx={26} ry={5} fill={delay > 0 ? "#FF6B8A" : "#22D3EE"} opacity={0.16} />

            {delay > 0 && (
              <text x={x} y={top - depth - 10} textAnchor="middle" className="fill-rose-300 font-mono" fontSize="11">
                +{delay}m
              </text>
            )}
            <text x={x} y={BASE + 26} textAnchor="middle" className="fill-cyan-300 font-mono" fontSize="11">
              {stop.station_code}
            </text>
            <text x={x} y={BASE + 42} textAnchor="middle" className="fill-slate-500" fontSize="9">
              {i + 1}/{stops.length}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function HudCard({
  label, value, detail, tone = "cyan", className = "",
}: {
  label: string; value: string; detail: string;
  tone?: "cyan" | "violet" | "amber"; className?: string;
}) {
  const tones = {
    cyan: "text-cyan-300",
    violet: "text-violet-300",
    amber: "text-amber-300",
  };
  return (
    <div className={`hud-panel hud-corners rounded-xl px-4 py-3 ${className}`}>
      <div className="font-mono text-[10px] uppercase tracking-[0.22em] text-slate-400">{label}</div>
      <div className={`mt-1 font-display text-2xl font-semibold ${tones[tone]}`}>{value}</div>
      <div className="mt-0.5 text-[11px] text-slate-500">{detail}</div>
    </div>
  );
}

export default function DigitalTwinPage() {
  const [trainNumber, setTrainNumber] = useState("12301");
  const [delayMinutes, setDelayMinutes] = useState(30);
  const [disruptionType, setDisruptionType] = useState("general");
  const [startIndex, setStartIndex] = useState(0);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<SimulationResult | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [trains, setTrains] = useState<TrainSummary[]>([]);
  const [error, setError] = useState("");
  const [orbit, setOrbit] = useState({ x: 56, z: -20 });
  const [reduceMotion, setReduceMotion] = useState(false);
  const dragRef = useRef<{ x: number; y: number; ox: number; oz: number } | null>(null);

  useEffect(() => {
    const query = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    if (query) setReduceMotion(query.matches);
  }, []);

  useEffect(() => {
    void fetchTrains();
    void fetchHistory();
  }, []);

  function startDrag(event: React.PointerEvent<HTMLDivElement>) {
    if (reduceMotion) return;
    dragRef.current = {
      x: event.clientX,
      y: event.clientY,
      ox: orbit.x,
      oz: orbit.z,
    };
    event.currentTarget.setPointerCapture?.(event.pointerId);
  }

  function moveDrag(event: React.PointerEvent<HTMLDivElement>) {
    const drag = dragRef.current;
    if (!drag) return;
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    setOrbit({
      x: Math.min(78, Math.max(22, drag.ox - dy * 0.22)),
      z: Math.max(-58, Math.min(16, drag.oz + dx * 0.22)),
    });
  }

  function endDrag() {
    dragRef.current = null;
  }

  function resetView() {
    setOrbit({ x: 56, z: -20 });
  }

  async function fetchTrains() {
    try {
      const res = await fetch(`${API}/railway/trains?limit=50`);
      if (res.ok) {
        const data = await res.json();
        setTrains(data.results || []);
      }
    } catch {
      // the form still works with the default train number
    }
  }

  async function fetchHistory() {
    try {
      const res = await fetch(`${API}/digital-twin/history?limit=8`);
      if (res.ok) {
        const data = await res.json();
        setHistory(data.history || []);
      }
    } catch {
      // history is optional
    }
  }

  async function runSimulation() {
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({
        train_number: trainNumber,
        delay_minutes: String(delayMinutes),
        disruption_type: disruptionType,
        affected_station_index: String(startIndex),
      });
      const res = await fetch(`${API}/digital-twin/simulate?${params}`, { method: "POST" });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) {
        setError(typeof body.detail === "string" ? body.detail : "Simulation failed.");
        return;
      }
      setResult(body);
      setOrbit({ x: 56, z: -20 });
      void fetchHistory();
    } catch {
      setError("The server could not be reached. Try again.");
    } finally {
      setLoading(false);
    }
  }

  function resetSimulation() {
    setResult(null);
    setDelayMinutes(30);
    setDisruptionType("general");
    setStartIndex(0);
    setError("");
    resetView();
  }

  const selected = trains.find((t) => t.number === trainNumber);
  const routeStops = selected?.route_stops ?? [];
  const fmt = (value: number) =>
    Number.isInteger(value) ? `${value}m` : `${value.toFixed(1)}m`;
  const maxDelay = result ? fmt(result.max_delay_minutes) : "—";
  const affected = result ? String(result.affected_stations.length) : "—";

  const sceneStops: SceneStop[] = result
    ? result.simulated_timeline.map((stop) => ({
        code: stop.station_code,
        name: stop.station_name,
        delay: stop.simulated_delay_minutes,
      }))
    : routeStops.map((stop) => ({
        code: stop.station_code,
        name: stop.station_name,
        delay: 0,
      }));

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.28em] text-cyan-500">
            <Cpu className="h-3.5 w-3.5" /> Simulation environment
          </div>
          <h1 className="mt-2 font-display text-3xl font-bold sm:text-4xl">
            <span className="text-white">Railway </span>
            <span className="text-gradient">Digital Twin</span>
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-400">
            Test a disruption on a stored route and watch the delay move down the line in
            3D. Every result is a simulation, not a live railway control signal.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <span className="rounded-full border border-cyan-500/25 bg-cyan-500/10 px-3 py-1 font-mono text-[10px] uppercase tracking-[0.18em] text-cyan-300">
            <Activity className="mr-1 inline h-3 w-3" /> 3D model
          </span>
          <span className="rounded-full border border-violet-500/30 bg-violet-500/10 px-3 py-1 font-mono text-[10px] uppercase tracking-[0.2em] text-violet-300">
            Simulated scenarios
          </span>
        </div>
      </div>

      {/* Holographic scene */}
      <div className="hud-corners panel relative mb-6 overflow-hidden">
        <div
          className="relative select-none"
          style={{ touchAction: "pan-y", cursor: "grab" }}
          onPointerDown={startDrag}
          onPointerMove={moveDrag}
          onPointerUp={endDrag}
          onPointerLeave={endDrag}
          onPointerCancel={endDrag}
        >
          <HoloScene
            stops={sceneStops}
            trainNumber={trainNumber}
            trainName={selected?.name ?? result?.train_name}
            simulated={Boolean(result)}
            running={!reduceMotion}
            orbit={orbit}
          />

          <div className="absolute bottom-3 right-3 flex items-center gap-1.5">
            <button
              onClick={resetView}
              className="pointer-events-auto flex items-center gap-1 rounded-lg border border-cyan-500/25 bg-midnight-950/70 px-2 py-1 font-mono text-[9px] uppercase tracking-[0.16em] text-cyan-300 backdrop-blur transition hover:border-cyan-400/50"
            >
              <Move3d className="h-3 w-3" /> Reset view
            </button>
            <span className="pointer-events-auto flex items-center gap-1 rounded-lg border border-midnight-600 bg-midnight-950/70 px-2 py-1 font-mono text-[9px] uppercase tracking-[0.16em] text-slate-500 backdrop-blur">
              <Eye className="h-3 w-3" /> Orbit
            </span>
          </div>

          <HudCard
            label="Scenario input"
            value={`${delayMinutes}m`}
            detail={disruptionType === "general" ? "General delay" : `${disruptionType} disruption`}
            className="pointer-events-none absolute left-4 top-24 hidden w-44 lg:block"
          />
          <HudCard
            label="Max propagation"
            value={maxDelay}
            detail={result ? "Downstream peak" : "Run a simulation"}
            tone="violet"
            className="pointer-events-none absolute bottom-8 left-4 hidden w-44 lg:block"
          />
          <HudCard
            label="Affected stations"
            value={affected}
            detail={result ? "On this route" : "Run a simulation"}
            tone="amber"
            className="pointer-events-none absolute right-4 top-24 hidden w-44 lg:block"
          />
          <HudCard
            label="Total delay shift"
            value={result ? `+${fmt(result.total_delay_propagation)}` : "—"}
            detail={result ? "Added across stops" : "Run a simulation"}
            className="pointer-events-none absolute bottom-8 right-4 hidden w-44 lg:block"
          />
        </div>

        {/* station strip */}
        <div className="flex gap-2 overflow-x-auto border-t border-midnight-600/70 px-4 py-2.5">
          {sceneStops.length === 0 ? (
            <span className="text-xs text-slate-500">Select a train to load its route.</span>
          ) : (
            sceneStops.map((stop, index) => {
              const ratio = stop.delay / Math.max(1, ...sceneStops.map((s) => s.delay));
              return (
                <span
                  key={`${stop.code}-${index}`}
                  className="flex shrink-0 items-center gap-1.5 rounded-full border border-midnight-600 px-2.5 py-1 font-mono text-[10px] text-slate-300"
                >
                  <span
                    className="h-1.5 w-1.5 rounded-full"
                    style={{ background: delayColor(ratio) }}
                  />
                  {stop.code}
                  {stop.delay > 0 && <span className="text-rose-300">+{stop.delay}m</span>}
                </span>
              );
            })
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Controls */}
        <div className="space-y-4 lg:col-span-1">
          <div className="panel p-5">
            <div className="mb-4 flex items-center gap-2">
              <Gauge className="h-4 w-4 text-cyan-400" />
              <h2 className="font-display text-sm font-semibold uppercase tracking-[0.16em] text-slate-200">
                Scenario control
              </h2>
            </div>

            <label className="mb-1 block font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
              Train
            </label>
            <select
              value={trainNumber}
              onChange={(e) => {
                setTrainNumber(e.target.value);
                setStartIndex(0);
              }}
              className="w-full rounded-lg border border-midnight-600 bg-midnight-900/80 px-3 py-2 text-sm text-white transition focus:border-cyan-500 focus:outline-none"
            >
              {!selected && <option value={trainNumber}>{trainNumber}</option>}
              {trains.map((t) => (
                <option key={t.number} value={t.number}>
                  {t.number} — {t.name}
                </option>
              ))}
            </select>

            <div className="mt-4">
              <div className="mb-1 flex items-center justify-between">
                <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
                  Initial delay
                </span>
                <span className="font-mono text-sm text-cyan-300">{delayMinutes}m</span>
              </div>
              <input
                type="range"
                min={0}
                max={180}
                step={5}
                value={delayMinutes}
                onChange={(e) => setDelayMinutes(parseInt(e.target.value))}
                className="w-full accent-cyan-500"
              />
              <div className="mt-1 flex justify-between font-mono text-[10px] text-slate-600">
                <span>0m</span><span>90m</span><span>180m</span>
              </div>
            </div>

            <div className="mt-4">
              <label className="mb-1 block font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
                Delay starts at
              </label>
              <select
                value={startIndex}
                onChange={(e) => setStartIndex(parseInt(e.target.value))}
                className="w-full rounded-lg border border-midnight-600 bg-midnight-900/80 px-3 py-2 text-sm text-white transition focus:border-cyan-500 focus:outline-none"
              >
                {routeStops.length === 0 && <option value={0}>First station</option>}
                {routeStops.map((stop, index) => (
                  <option key={`${stop.station_code}-${index}`} value={index}>
                    {index + 1}. {stop.station_code} — {stop.station_name}
                  </option>
                ))}
              </select>
            </div>

            <div className="mt-4">
              <label className="mb-1 block font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
                Disruption type
              </label>
              <select
                value={disruptionType}
                onChange={(e) => setDisruptionType(e.target.value)}
                className="w-full rounded-lg border border-midnight-600 bg-midnight-900/80 px-3 py-2 text-sm text-white transition focus:border-cyan-500 focus:outline-none"
              >
                <option value="general">General delay</option>
                <option value="signal">Signal failure</option>
                <option value="mechanical">Mechanical issue</option>
                <option value="weather">Weather</option>
                <option value="crowd">Platform crowd</option>
              </select>
            </div>

            <div className="mt-4 flex flex-wrap gap-2">
              {PRESETS.map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => {
                    setDelayMinutes(preset.delay);
                    setDisruptionType(preset.type);
                  }}
                  className="rounded-full border border-midnight-600 px-2.5 py-1 font-mono text-[10px] uppercase tracking-wide text-slate-400 transition hover:border-cyan-500/40 hover:text-cyan-300"
                >
                  {preset.label} {preset.delay}m
                </button>
              ))}
            </div>

            <div className="mt-5 flex gap-2">
              <button
                onClick={runSimulation}
                disabled={loading}
                className="btn-primary flex-1 py-2.5 text-sm"
              >
                <Play className="h-4 w-4" />
                {loading ? "Running…" : "Run simulation"}
              </button>
              <button
                onClick={resetSimulation}
                className="btn-ghost px-3 py-2.5"
                aria-label="Reset simulation"
              >
                <RotateCcw className="h-4 w-4" />
              </button>
            </div>

            {error && (
              <div className="mt-3 flex items-start gap-2 rounded-lg border border-rose-500/20 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {error}
              </div>
            )}
          </div>

          <div className="panel p-5">
            <h3 className="mb-3 flex items-center gap-2 font-display text-sm font-semibold text-slate-200">
              <History className="h-4 w-4 text-cyan-400" /> Recent simulations
            </h3>
            <div className="max-h-48 space-y-2 overflow-y-auto pr-1">
              {history.length === 0 ? (
                <p className="text-xs text-slate-500">No simulations yet.</p>
              ) : (
                history.map((h, i) => (
                  <button
                    key={`${h.train_number}-${h.created_at}-${i}`}
                    onClick={() => {
                      setTrainNumber(h.train_number);
                      setDelayMinutes(h.delay_minutes);
                    }}
                    className="w-full rounded-lg border border-transparent bg-midnight-900/60 p-2 text-left text-xs transition hover:border-cyan-500/30"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-cyan-300">{h.train_number}</span>
                      <span className="text-slate-400">+{h.delay_minutes}m</span>
                    </div>
                    <div className="mt-0.5 text-[10px] text-slate-600">
                      {new Date(h.created_at).toLocaleString("en-IN")}
                    </div>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Results */}
        <div className="lg:col-span-2">
          {!result ? (
            <div className="panel flex h-full min-h-[320px] flex-col items-center justify-center p-10 text-center">
              <span className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl border border-cyan-500/20 bg-cyan-500/10">
                <GitCompare className="h-8 w-8 text-cyan-300" />
              </span>
              <p className="max-w-sm text-sm leading-relaxed text-slate-400">
                Choose a train, a delay and where it starts, then run the simulation. You
                will see where the delay grows, which stations it reaches, and the
                assumptions behind it.
              </p>
              <div className="mt-6 grid grid-cols-3 gap-3 font-mono text-[10px] uppercase tracking-[0.14em] text-slate-600">
                <div className="rounded-lg border border-midnight-600 px-3 py-2">Baseline</div>
                <div className="rounded-lg border border-midnight-600 px-3 py-2">Propagation</div>
                <div className="rounded-lg border border-midnight-600 px-3 py-2">Impact</div>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex items-start gap-3 rounded-xl border border-violet-500/25 bg-violet-500/[0.06] px-4 py-3">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-violet-300" />
                <div>
                  <div className="font-mono text-[10px] uppercase tracking-[0.2em] text-violet-300">
                    Simulated scenario · {result.train_number} · {result.train_name}
                  </div>
                  <p className="mt-1 text-xs leading-relaxed text-slate-400">{result.uncertainty_note}</p>
                </div>
              </div>

              <div className="grid grid-cols-3 gap-3">
                {[
                  { label: "Input delay", value: `${result.input_delay_minutes}m`, tone: "text-white" },
                  { label: "Max delay", value: `${result.max_delay_minutes}m`, tone: "text-rose-300" },
                  { label: "Affected stations", value: String(result.affected_stations.length), tone: "text-amber-300" },
                ].map((item) => (
                  <div key={item.label} className="panel p-4">
                    <div className="font-mono text-[10px] uppercase tracking-[0.16em] text-slate-500">
                      {item.label}
                    </div>
                    <div className={`mt-1 font-display text-2xl font-semibold ${item.tone}`}>
                      {item.value}
                    </div>
                  </div>
                ))}
              </div>

              <div className="panel p-5">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <h3 className="flex items-center gap-2 font-display text-sm font-semibold text-white">
                    <Layers className="h-4 w-4 text-cyan-400" /> Delay profile
                  </h3>
                  <span className="rounded-full border border-violet-500/30 bg-violet-500/10 px-2 py-0.5 font-mono text-[9px] uppercase tracking-[0.18em] text-violet-300">
                    Simulated
                  </span>
                </div>
                <p className="mb-1 text-xs leading-relaxed text-slate-500">
                  Each pillar is one station. Height is the simulated delay. Drag the scene
                  above to orbit the hologram.
                </p>
                <DelayCorridor stops={result.simulated_timeline} />
              </div>

              <div className="panel p-5">
                <h3 className="mb-2 flex items-center gap-2 font-display text-sm font-semibold text-white">
                  <TrendingUp className="h-4 w-4 text-cyan-400" /> Impact analysis
                </h3>
                <p className="text-sm leading-relaxed text-slate-300">{result.downstream_impact}</p>
              </div>

              <div className="panel p-5">
                <h3 className="mb-4 flex items-center gap-2 font-display text-sm font-semibold text-white">
                  <Clock className="h-4 w-4 text-cyan-400" /> Timeline comparison
                </h3>
                <div className="max-h-[420px] overflow-auto">
                  <table className="w-full text-sm">
                    <thead className="sticky top-0 bg-midnight-900/95">
                      <tr className="text-left font-mono text-[10px] uppercase tracking-[0.16em] text-slate-500">
                        <th className="py-2">Station</th>
                        <th className="py-2 text-right">Scheduled</th>
                        <th className="py-2 text-right">Simulated</th>
                        <th className="py-2 text-right">Shift</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.simulated_timeline.map((stop) => (
                        <tr
                          key={`${stop.sequence}-${stop.station_code}`}
                          className={`border-t border-midnight-600/50 ${
                            stop.is_affected ? "bg-rose-500/[0.04]" : ""
                          }`}
                        >
                          <td className="py-2">
                            <span className="font-mono text-xs text-cyan-300">{stop.station_code}</span>
                            <span className="ml-2 text-xs text-slate-400">{stop.station_name}</span>
                          </td>
                          <td className="py-2 text-right font-mono text-xs text-slate-500">
                            {stop.scheduled_departure
                              ? new Date(stop.scheduled_departure).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false })
                              : "—"}
                          </td>
                          <td className="py-2 text-right font-mono text-xs text-white">
                            {stop.simulated_departure
                              ? new Date(stop.simulated_departure).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false })
                              : "—"}
                          </td>
                          <td className="py-2 text-right font-mono text-xs">
                            {stop.simulated_delay_minutes > 0 ? (
                              <span className="text-rose-300">+{stop.simulated_delay_minutes}m</span>
                            ) : (
                              <span className="text-slate-600">—</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="panel p-5">
                <h3 className="mb-3 flex items-center gap-2 font-display text-sm font-semibold text-white">
                  <Info className="h-4 w-4 text-cyan-400" /> Assumptions
                </h3>
                <ul className="space-y-1.5">
                  {result.assumptions.map((a, i) => (
                    <li key={i} className="flex items-start gap-2 text-xs leading-relaxed text-slate-400">
                      <Zap className="mt-0.5 h-3 w-3 shrink-0 text-cyan-500/70" /> {a}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
