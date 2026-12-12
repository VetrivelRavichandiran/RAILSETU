"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Search, MapPin, TrainFront, Plus, Minus, Maximize2, Radio, Info,
  Navigation, Layers, Filter, X, ChevronRight, Database, Gauge, Crosshair,
} from "lucide-react";

const API = "/api/v1";

interface MapStation {
  id: number;
  code: string;
  name: string;
  latitude: number;
  longitude: number;
  is_major: boolean;
  train_count: number;
  city: string | null;
  state: string | null;
}

interface MapRoute {
  train_number: string;
  coordinates: [number, number][];
  color: string;
  active?: boolean;
}

interface TrainStop {
  station_code: string | null;
  station_name?: string | null;
  sequence: number;
  arrival_time?: string | null;
  departure_time?: string | null;
  distance_km?: number | null;
  platform?: string | null;
}

interface TrainItem {
  id: number;
  number: string;
  name: string;
  train_type?: string | null;
  days_of_operation?: string | null;
  average_speed?: number | null;
  source_station: { code: string; name: string } | null;
  destination_station: { code: string; name: string } | null;
  route_stops: TrainStop[];
}

interface MapData {
  stations: MapStation[];
  routes: MapRoute[];
  timestamp: string;
}

const W = 1200;
const H = 720;
const PAD = 62;

type FilterMode = "all" | "major" | "routes";
type LabelAnchor = "start" | "end" | "middle";

interface LabelPlacement {
  x: number;
  y: number;
  anchor: LabelAnchor;
}

interface Box {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

const LABEL_FONTS = { major: 12, minor: 9 };
const BOUNDS_MARGIN = 6;

function estimateLabelWidth(code: string, fontSize: number): number {
  return code.length * fontSize * 0.62 + code.length * fontSize * 0.08 + 4;
}

function formatTime(value?: string | null): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

function delayLabel(color: string): string {
  if (color === "#ff4444") return "High delay";
  if (color === "#ffaa00") return "Moderate delay";
  return "On time";
}

export default function MapPage() {
  const [data, setData] = useState<MapData | null>(null);
  const [trains, setTrains] = useState<TrainItem[]>([]);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<FilterMode>("all");
  const [selectedTrain, setSelectedTrain] = useState<string | null>(null);
  const [selectedStation, setSelectedStation] = useState<MapStation | null>(null);
  const [hoveredStation, setHoveredStation] = useState<MapStation | null>(null);
  const [pointer, setPointer] = useState({ x: 0, y: 0, w: 0, h: 0 });
  const [zoom, setZoom] = useState(1);
  const [focus, setFocus] = useState<{ x: number; y: number } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    void load();
  }, []);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setSelectedStation(null);
        setSelectedTrain(null);
        setHoveredStation(null);
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  async function load() {
    // The first call can race the backend seed on a cold start; retry once.
    async function fetchMap(retries = 2): Promise<Response> {
      const res = await fetch(`${API}/map/data`);
      if (!res.ok && retries > 0) {
        await new Promise((resolve) => setTimeout(resolve, 800));
        return fetchMap(retries - 1);
      }
      return res;
    }

    try {
      const [mapRes, trainRes] = await Promise.all([
        fetchMap(),
        fetch(`${API}/railway/trains?limit=50`),
      ]);
      if (!mapRes.ok) throw new Error("Map data unavailable");
      setData(await mapRes.json());
      if (trainRes.ok) {
        const list = await trainRes.json();
        setTrains(list.results || []);
      }
    } catch {
      setError("Could not load the network map. Is the API running?");
    } finally {
      setLoading(false);
    }
  }

  const stations = data?.stations ?? [];
  const routes = data?.routes ?? [];

  const bounds = useMemo(() => {
    if (stations.length === 0) {
      return { minLat: 8, maxLat: 35, minLon: 68, maxLon: 97 };
    }
    const lats = stations.map((s) => s.latitude);
    const lons = stations.map((s) => s.longitude);
    return {
      minLat: Math.min(...lats) - 1.3,
      maxLat: Math.max(...lats) + 1.3,
      minLon: Math.min(...lons) - 1.3,
      maxLon: Math.max(...lons) + 1.3,
    };
  }, [stations]);

  const project = useCallback(
    (lat: number, lon: number): [number, number] => {
      const x = PAD + ((lon - bounds.minLon) / (bounds.maxLon - bounds.minLon)) * (W - PAD * 2);
      const y = PAD + ((bounds.maxLat - lat) / (bounds.maxLat - bounds.minLat)) * (H - PAD * 2);
      return [x, y];
    },
    [bounds]
  );

  /** Convex hull of the station cloud: a data-derived coverage field. */
  const hull = useMemo(() => {
    const points = stations.map((s) => project(s.latitude, s.longitude));
    if (points.length < 3) return [] as [number, number][];
    const sorted = [...points].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const cross = (o: [number, number], a: [number, number], b: [number, number]) =>
      (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const lower: [number, number][] = [];
    for (const p of sorted) {
      while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], p) <= 0) {
        lower.pop();
      }
      lower.push(p);
    }
    const upper: [number, number][] = [];
    for (const p of [...sorted].reverse()) {
      while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], p) <= 0) {
        upper.pop();
      }
      upper.push(p);
    }
    lower.pop();
    upper.pop();
    return lower.concat(upper);
  }, [stations, project]);

  const routeByTrain = useMemo(() => {
    const map = new Map<string, MapRoute>();
    routes.forEach((r) => map.set(r.train_number, r));
    return map;
  }, [routes]);

  const selectedRoute = selectedTrain ? routeByTrain.get(selectedTrain) ?? null : null;

  const selectedRouteStations = useMemo(() => {
    if (!selectedRoute) return new Set<string>();
    const set = new Set<string>();
    selectedRoute.coordinates.forEach(([lat, lon]) => {
      const nearest = stations.reduce<MapStation | null>((best, s) => {
        const d = Math.abs(s.latitude - lat) + Math.abs(s.longitude - lon);
        if (!best) return s;
        const bestD = Math.abs(best.latitude - lat) + Math.abs(best.longitude - lon);
        return d < bestD ? s : best;
      }, null);
      if (nearest) set.add(nearest.code);
    });
    return set;
  }, [selectedRoute, stations]);

  /** Train numbers that pass through each station (nearest node match). */
  const routesThroughStation = useMemo(() => {
    const map = new Map<string, string[]>();
    routes.forEach((route) => {
      const codes = new Set<string>();
      route.coordinates.forEach(([lat, lon]) => {
        const nearest = stations.reduce<{ code: string; d: number } | null>((best, s) => {
          const d = Math.abs(s.latitude - lat) + Math.abs(s.longitude - lon);
          if (!best || d < best.d) return { code: s.code, d };
          return best;
        }, null);
        if (nearest && nearest.d < 0.08) codes.add(nearest.code);
      });
      codes.forEach((code) => {
        const list = map.get(code) ?? [];
        list.push(route.train_number);
        map.set(code, list);
      });
    });
    return map;
  }, [routes, stations]);

  const visibleStations = useMemo(() => {
    const q = query.trim().toLowerCase();
    return stations.filter((s) => {
      if (filter === "major" && !s.is_major) return false;
      if (filter === "routes" && selectedTrain && !selectedRouteStations.has(s.code)) {
        return false;
      }
      if (!q) return true;
      return (
        s.code.toLowerCase().includes(q) ||
        s.name.toLowerCase().includes(q) ||
        (s.city ?? "").toLowerCase().includes(q)
      );
    });
  }, [stations, filter, query, selectedTrain, selectedRouteStations]);

  const labelPlacements = useMemo(() => {
    const result = new Map<number, LabelPlacement>();
    const taken: Box[] = [];

    const overlaps = (a: Box, b: Box) =>
      a.x1 < b.x2 + 3 && a.x2 > b.x1 - 3 && a.y1 < b.y2 + 3 && a.y2 > b.y1 - 3;

    const nodes = visibleStations.map((s) => {
      const [x, y] = project(s.latitude, s.longitude);
      const r = s.is_major ? 11 : 6.5;
      return { id: s.id, box: { x1: x - r, y1: y - r, x2: x + r, y2: y + r } };
    });

    const free = (box: Box, ownId: number) =>
      box.x1 >= BOUNDS_MARGIN &&
      box.x2 <= W - BOUNDS_MARGIN &&
      box.y1 >= BOUNDS_MARGIN &&
      box.y2 <= H - BOUNDS_MARGIN &&
      !taken.some((t) => overlaps(box, t)) &&
      !nodes.some((n) => n.id !== ownId && overlaps(box, n.box));

    const ordered = [...visibleStations].sort(
      (a, b) => Number(b.is_major) - Number(a.is_major) || b.train_count - a.train_count
    );

    for (const station of ordered) {
      const [x, y] = project(station.latitude, station.longitude);
      const fontSize = station.is_major ? LABEL_FONTS.major : LABEL_FONTS.minor;
      const width = estimateLabelWidth(station.code, fontSize);
      const height = fontSize * 1.2;
      const nodeR = station.is_major ? 11 : 6.5;

      const directions: { dx: -1 | 1; dy: -1 | 0 | 1 }[] = [
        { dx: 1, dy: 0 },
        { dx: -1, dy: 0 },
        { dx: 1, dy: -1 },
        { dx: -1, dy: -1 },
        { dx: 1, dy: 1 },
        { dx: -1, dy: 1 },
      ];

      let chosen: LabelPlacement | null = null;

      for (const gap of [7, 15, 26, 40, 56]) {
        for (const { dx, dy } of directions) {
          const textX = dx > 0 ? x + nodeR + gap : x - nodeR - gap;
          const centerY = dy === 0 ? y : y + dy * (nodeR + gap + height / 2);
          const box: Box = {
            x1: dx > 0 ? textX : textX - width,
            x2: dx > 0 ? textX + width : textX,
            y1: centerY - height / 2,
            y2: centerY + height / 2,
          };
          const candidate = {
            x: textX - x,
            y: centerY + fontSize * 0.36 - y,
            anchor: (dx > 0 ? "start" : "end") as LabelAnchor,
          };
          if (free(box, station.id)) {
            chosen = candidate;
            taken.push(box);
            break;
          }
        }
        if (chosen) break;

        for (const dy of [-1, 1]) {
          const centerX = Math.min(
            W - BOUNDS_MARGIN - width / 2,
            Math.max(BOUNDS_MARGIN + width / 2, x)
          );
          const box: Box = {
            x1: centerX - width / 2,
            x2: centerX + width / 2,
            y1: dy < 0 ? y - nodeR - gap - height : y + nodeR + gap,
            y2: dy < 0 ? y - nodeR - gap : y + nodeR + gap + height,
          };
          if (free(box, station.id)) {
            chosen = { x: centerX - x, y: box.y1 + fontSize * 0.95 - y, anchor: "middle" };
            taken.push(box);
            break;
          }
        }
        if (chosen) break;
      }

      if (chosen) result.set(station.id, chosen);
    }

    return result;
  }, [visibleStations, project]);

  const visibleTrains = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return trains;
    return trains.filter(
      (t) => t.number.toLowerCase().includes(q) || t.name.toLowerCase().includes(q)
    );
  }, [trains, query]);

  const majorCount = stations.filter((s) => s.is_major).length;
  const mappedStops = routes.reduce((sum, r) => sum + r.coordinates.length, 0);
  const delayedRoutes = routes.filter((r) => r.color !== "#00d4ff").length;
  const networkCoverage = trains.length
    ? Math.round((routes.length / trains.length) * 100)
    : 0;

  const timestamp = data?.timestamp
    ? new Date(data.timestamp).toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "—";

  const selectedTrainInfo = trains.find((t) => t.number === selectedTrain);
  const hoveredRoutes = hoveredStation
    ? routesThroughStation.get(hoveredStation.code) ?? []
    : [];
  const selectedStationRoutes = selectedStation
    ? routesThroughStation.get(selectedStation.code) ?? []
    : [];

  const centerPoint = useMemo(() => {
    if (stations.length === 0) return { x: W / 2, y: H / 2 };
    const points = stations.map((s) => project(s.latitude, s.longitude));
    return {
      x: points.reduce((sum, p) => sum + p[0], 0) / points.length,
      y: points.reduce((sum, p) => sum + p[1], 0) / points.length,
    };
  }, [stations, project]);

  // Deep link: /map?train=12301 selects that service and centres its route.
  const deepLinkHandled = useRef(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  // On a narrow screen the map is wider than its panel. Bring its centre into view.
  function centreScroll() {
    requestAnimationFrame(() => {
      const el = scrollRef.current;
      if (!el) return;
      el.scrollLeft = Math.max(0, el.scrollWidth / 2 - el.clientWidth / 2);
    });
  }
  useEffect(() => {
    if (deepLinkHandled.current || !data) return;
    deepLinkHandled.current = true;
    const params = new URLSearchParams(window.location.search);
    const number = params.get("train")?.trim();
    const stationCode = params.get("station")?.trim().toUpperCase();

    if (number) {
      const route = routes.find((r) => r.train_number === number);
      if (route && route.coordinates.length > 0) {
        setSelectedTrain(number);
        setSelectedStation(null);
        setFocus(routeCentre(route));
        // The phone canvas is 720 px wide; keep the whole route in its window.
        setZoom(window.innerWidth < 640 ? 1 : 1.2);
        centreScroll();
      } else if (trains.some((t) => t.number === number)) {
        setSelectedTrain(number);
      }
      return;
    }

    if (stationCode) {
      const station = stations.find((s) => s.code.toUpperCase() === stationCode);
      if (station) {
        const [x, y] = project(station.latitude, station.longitude);
        setSelectedStation(station);
        setSelectedTrain(null);
        setHoveredStation(null);
        setFocus({ x, y });
        setZoom(window.innerWidth < 640 ? 1.5 : 1.75);
        centreScroll();
      }
    }
  }, [data, routes, trains, stations, project]);

  // Keep the address bar in step with the selection so any view can be shared.
  // The first pass after load is skipped so a deep link keeps its own URL.
  const urlSyncReady = useRef(false);
  useEffect(() => {
    if (!data) return;
    if (!urlSyncReady.current) {
      urlSyncReady.current = true;
      return;
    }

    const params = new URLSearchParams(window.location.search);
    if (selectedTrain) {
      params.set("train", selectedTrain);
      params.delete("station");
    } else if (selectedStation) {
      params.set("station", selectedStation.code);
      params.delete("train");
    } else {
      params.delete("train");
      params.delete("station");
    }

    const search = params.toString();
    const next = `${window.location.pathname}${search ? `?${search}` : ""}${window.location.hash}`;
    const current = `${window.location.pathname}${window.location.search}${window.location.hash}`;
    if (next !== current) {
      window.history.replaceState(window.history.state, "", next);
    }
  }, [data, selectedTrain, selectedStation]);

  const selectedRouteMid = selectedRoute
    ? selectedRoute.coordinates[Math.floor(selectedRoute.coordinates.length * 0.4)]
    : null;
  const selectedRouteMidPoint = selectedRouteMid
    ? project(selectedRouteMid[0], selectedRouteMid[1])
    : null;

  const latCenter = (bounds.minLat + bounds.maxLat) / 2;
  const kmPerPx =
    111 * Math.cos((latCenter * Math.PI) / 180) *
    ((bounds.maxLon - bounds.minLon) / (W - PAD * 2));
  const scaleBar = Math.max(120, Math.round(500 / kmPerPx));

  // Keep the hover card inside the panel: flip it to the other side of the
  // pointer near an edge, then clamp it so it never leaves the panel.
  const TIP_W = 208;
  const TIP_H = 130;
  const TIP_MARGIN = 12;
  const tipRight = pointer.x + 16;
  const tipLeftSide = pointer.x - 16 - TIP_W;
  const tipLeft = !pointer.w
    ? TIP_MARGIN
    : tipRight + TIP_W <= pointer.w - TIP_MARGIN
    ? tipRight
    : tipLeftSide >= TIP_MARGIN
    ? tipLeftSide
    : Math.min(
        Math.max(TIP_MARGIN, tipRight),
        Math.max(TIP_MARGIN, pointer.w - TIP_W - TIP_MARGIN)
      );
  const tipTop = Math.min(
    Math.max(TIP_MARGIN, pointer.y - TIP_H - 8),
    Math.max(TIP_MARGIN, (pointer.h || 0) - TIP_H - TIP_MARGIN)
  );

  const lonTicks = Array.from({ length: 4 }).map((_, i) => {
    const lon = bounds.minLon + ((i + 1) / 5) * (bounds.maxLon - bounds.minLon);
    return { lon, x: PAD + ((i + 1) / 5) * (W - PAD * 2) };
  });
  const latTicks = Array.from({ length: 4 }).map((_, i) => {
    const lat = bounds.maxLat - ((i + 1) / 5) * (bounds.maxLat - bounds.minLat);
    return { lat, y: PAD + ((i + 1) / 5) * (H - PAD * 2) };
  });

  function focusStation(station: MapStation) {
    const [x, y] = project(station.latitude, station.longitude);
    setSelectedStation(station);
    setHoveredStation(null);
    setFocus({ x, y });
    setZoom(window.innerWidth < 640 ? 1.5 : 1.75);
    centreScroll();
  }

  /** Midpoint of the route's drawn bounds, so the whole line sits in view. */
  function routeCentre(route: MapRoute) {
    const points = route.coordinates.map(([lat, lon]) => project(lat, lon));
    const xs = points.map((p) => p[0]);
    const ys = points.map((p) => p[1]);
    return {
      x: (Math.min(...xs) + Math.max(...xs)) / 2,
      y: (Math.min(...ys) + Math.max(...ys)) / 2,
    };
  }

  function focusTrain(route: MapRoute) {
    setSelectedTrain(route.train_number);
    setSelectedStation(null);
    setFocus(routeCentre(route));
    setZoom((z) => (z < 1.15 ? 1.2 : z));
    centreScroll();
  }

  function resetView() {
    setZoom(1);
    setFocus(null);
    setSelectedStation(null);
    setSelectedTrain(null);
  }

  const groupTransform = focus
    ? `translate(${W / 2} ${H / 2}) scale(${zoom}) translate(${-focus.x} ${-focus.y})`
    : `translate(${W / 2} ${H / 2}) scale(${zoom}) translate(${-W / 2} ${-H / 2})`;

  return (
    <div className="mx-auto max-w-[1600px] px-3 py-5 sm:px-5">
      {/* Page header */}
      <div className="mb-5 flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.3em] text-cyan-500">
            <Radio className="h-3.5 w-3.5 animate-pulse" /> Network operations
          </div>
          <h1 className="mt-1.5 bg-gradient-to-r from-white via-cyan-100 to-cyan-400 bg-clip-text font-display text-3xl font-bold text-transparent sm:text-4xl">
            Indian Railways Network
          </h1>
          <p className="mt-2 max-w-xl text-sm text-slate-400">
            Every seeded station, every stored route, on one live chart. Select a station or a
            service to read its details.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2 font-mono text-[10px] uppercase tracking-[0.16em]">
          <span className="flex items-center gap-1.5 rounded-full border border-cyan-500/25 bg-cyan-500/[0.07] px-3 py-1.5 text-cyan-300">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-cyan-400" />
            Schematic · stored data
          </span>
          <span className="rounded-full border border-midnight-600 bg-midnight-800/60 px-3 py-1.5 text-slate-400">
            Updated {timestamp}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[330px_1fr]">
        {/* Left rail */}
        <aside className="order-2 flex flex-col gap-3 lg:order-1 lg:sticky lg:top-20 lg:max-h-[calc(100vh-6rem)] lg:self-start lg:overflow-y-auto lg:pr-1">
          <div className="panel p-4">
            <label
              htmlFor="network-search"
              className="mb-1.5 block font-mono text-[10px] uppercase tracking-[0.2em] text-slate-500"
            >
              Find a train or station
            </label>
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
              <input
                id="network-search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Number, name, code or city"
                className="w-full rounded-lg border border-midnight-600 bg-midnight-950/70 py-2.5 pl-9 pr-8 text-xs text-white placeholder:text-slate-600 focus:border-cyan-500/60 focus:outline-none"
              />
              {query && (
                <button
                  onClick={() => setQuery("")}
                  aria-label="Clear search"
                  className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-slate-500 hover:text-cyan-300"
                >
                  <X className="h-3 w-3" />
                </button>
              )}
            </div>
            <div className="mt-3 flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
              <Filter className="h-3 w-3" /> Layer
            </div>
            <div className="mt-1.5 grid grid-cols-3 gap-1.5">
              {([
                { id: "all", label: "All nodes" },
                { id: "major", label: "Major" },
                { id: "routes", label: "Route" },
              ] as { id: FilterMode; label: string }[]).map((item) => (
                <button
                  key={item.id}
                  onClick={() => setFilter(item.id)}
                  className={`rounded-md border px-2 py-1.5 font-mono text-[9px] uppercase tracking-wide transition ${
                    filter === item.id
                      ? "border-cyan-500/50 bg-cyan-500/10 text-cyan-300"
                      : "border-midnight-600 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          {/* KPI strip */}
          <div className="grid grid-cols-2 gap-2">
            {[
              { label: "Stations", value: stations.length, tone: "text-cyan-300", icon: MapPin },
              { label: "Major nodes", value: majorCount, tone: "text-emerald-300", icon: Crosshair },
              { label: "Mapped routes", value: routes.length, tone: "text-violet-300", icon: Navigation },
              { label: "Services", value: trains.length, tone: "text-amber-300", icon: TrainFront },
            ].map((stat) => (
              <div
                key={stat.label}
                className="panel p-3"
              >
                <div className="flex items-center justify-between">
                  <span className={`font-display text-2xl font-semibold ${stat.tone}`}>
                    {stat.value}
                  </span>
                  <stat.icon className="h-4 w-4 text-slate-600" />
                </div>
                <div className="mt-0.5 font-mono text-[9px] uppercase tracking-[0.16em] text-slate-500">
                  {stat.label}
                </div>
              </div>
            ))}
          </div>

          {/* Inspector */}
          {(selectedStation || selectedTrainInfo) && (
            <div className="panel relative overflow-hidden p-4">
              <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-cyan-400/60 to-transparent" />
              <div className="mb-2 flex items-center justify-between">
                <span className="font-mono text-[9px] uppercase tracking-[0.22em] text-cyan-400">
                  {selectedStation ? "Station record" : "Service record"}
                </span>
                <button
                  onClick={() => {
                    setSelectedStation(null);
                    setSelectedTrain(null);
                    setFocus(null);
                    setZoom(1);
                  }}
                  aria-label="Close inspector"
                  className="rounded p-1 text-slate-500 transition hover:text-cyan-300"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>

              {selectedStation ? (
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h2 className="text-sm font-semibold leading-tight text-white">
                        {selectedStation.name}
                      </h2>
                      <p className="mt-0.5 text-[11px] text-slate-500">
                        {[selectedStation.city, selectedStation.state].filter(Boolean).join(", ") || "Region not recorded"}
                      </p>
                    </div>
                    <span className="shrink-0 rounded-md border border-cyan-500/30 bg-cyan-500/10 px-2 py-1 font-mono text-[10px] text-cyan-300">
                      {selectedStation.code}
                    </span>
                  </div>
                  <div className="mt-3 grid grid-cols-3 gap-1.5 text-center">
                    {[
                      { k: "Services", v: selectedStation.train_count },
                      { k: "Routes", v: selectedStationRoutes.length },
                      { k: "Type", v: selectedStation.is_major ? "Major" : "Minor" },
                    ].map((item) => (
                      <div key={item.k} className="rounded-lg border border-midnight-600/70 bg-midnight-950/40 px-1.5 py-2">
                        <div className="text-sm font-semibold text-slate-200">{item.v}</div>
                        <div className="font-mono text-[8px] uppercase tracking-[0.14em] text-slate-500">
                          {item.k}
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="mt-2 flex items-center justify-between font-mono text-[9px] text-slate-500">
                    <span>{selectedStation.latitude.toFixed(3)}°N</span>
                    <span>{selectedStation.longitude.toFixed(3)}°E</span>
                  </div>
                  <div className="mt-3 font-mono text-[9px] uppercase tracking-[0.18em] text-slate-500">
                    Code path · routes through this node
                  </div>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {selectedStationRoutes.length === 0 && (
                      <span className="text-[11px] text-slate-500">No mapped route passes here.</span>
                    )}
                    {selectedStationRoutes.map((number) => {
                      const route = routeByTrain.get(number);
                      return (
                        <button
                          key={number}
                          onClick={() => route && focusTrain(route)}
                          className="rounded-md border border-midnight-500 bg-midnight-800/70 px-2 py-1 font-mono text-[10px] text-cyan-300 transition hover:border-cyan-400/50 hover:bg-cyan-500/10"
                        >
                          {number}
                        </button>
                      );
                    })}
                  </div>
                </div>
              ) : (
                selectedTrainInfo && (
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h2 className="text-sm font-semibold leading-tight text-white">
                          {selectedTrainInfo.name}
                        </h2>
                        <p className="mt-0.5 font-mono text-[10px] text-slate-500">
                          {selectedTrainInfo.number}
                          {selectedTrainInfo.train_type ? ` · ${selectedTrainInfo.train_type}` : ""}
                        </p>
                      </div>
                      <TrainFront className="h-4 w-4 text-cyan-400" />
                    </div>
                    <div className="mt-2 flex items-center gap-1.5 font-mono text-[10px] text-slate-300">
                      <span>{selectedTrainInfo.source_station?.code ?? "—"}</span>
                      <ChevronRight className="h-3 w-3 text-slate-600" />
                      <span>{selectedTrainInfo.destination_station?.code ?? "—"}</span>
                      <span className="ml-auto text-slate-500">
                        {selectedTrainInfo.route_stops.length} stops
                      </span>
                    </div>
                    {selectedRoute && (
                      <div className="mt-2 inline-flex items-center gap-1.5 rounded-md border border-midnight-600 bg-midnight-950/50 px-2 py-1 font-mono text-[9px] uppercase tracking-[0.14em]">
                        <span
                          className="h-1.5 w-1.5 rounded-full"
                          style={{ background: selectedRoute.color }}
                        />
                        <span className="text-slate-400">{delayLabel(selectedRoute.color)}</span>
                      </div>
                    )}
                    <div className="mt-3 font-mono text-[9px] uppercase tracking-[0.18em] text-slate-500">
                      Timetable path
                    </div>
                    <div className="mt-1 max-h-40 space-y-0.5 overflow-y-auto pr-1">
                      {selectedTrainInfo.route_stops.slice(0, 12).map((stop) => (
                        <div
                          key={`${stop.sequence}-${stop.station_code}`}
                          className="flex items-center gap-2 rounded px-1 py-0.5 text-[11px] odd:bg-midnight-900/50"
                        >
                          <span className="w-4 text-right font-mono text-[9px] text-slate-600">
                            {stop.sequence}
                          </span>
                          <span className="w-11 font-mono text-[10px] text-cyan-300">
                            {stop.station_code ?? "—"}
                          </span>
                          <span className="flex-1 truncate text-slate-400">
                            {stop.station_name ?? ""}
                          </span>
                          <span className="font-mono text-[10px] text-slate-500">
                            {formatTime(stop.arrival_time ?? stop.departure_time)}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )
              )}
            </div>
          )}

          {/* Train list */}
          <div className="panel flex min-h-0 flex-col overflow-hidden">
            <div className="flex items-center gap-1.5 border-b border-midnight-600/70 px-3 py-2.5 font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
              <TrainFront className="h-3 w-3" /> Service register
              <span className="ml-auto text-slate-600">{visibleTrains.length}</span>
            </div>
            <div className="max-h-[280px] flex-1 overflow-y-auto p-1.5">
              {loading && <p className="px-2 py-3 text-xs text-slate-500">Loading network…</p>}
              {error && <p className="px-2 py-3 text-xs text-rose-400">{error}</p>}
              {!loading && !error && visibleTrains.length === 0 && (
                <p className="px-2 py-3 text-xs text-slate-500">No service matches this search.</p>
              )}
              {visibleTrains.map((train) => {
                const route = routeByTrain.get(train.number);
                const active = selectedTrain === train.number;
                return (
                  <button
                    key={train.id}
                    onClick={() => {
                      if (active) {
                        setSelectedTrain(null);
                        setSelectedStation(null);
                        setFocus(null);
                        setZoom(1);
                      } else if (route) {
                        focusTrain(route);
                      } else {
                        setSelectedTrain(train.number);
                        setSelectedStation(null);
                      }
                    }}
                    className={`mb-1 w-full rounded-lg border px-2.5 py-2 text-left transition ${
                      active
                        ? "border-cyan-500/50 bg-cyan-500/10"
                        : "border-transparent hover:border-midnight-500 hover:bg-midnight-900/60"
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className="h-1.5 w-1.5 shrink-0 rounded-full"
                        style={{ background: route?.color ?? "#334155" }}
                      />
                      <span className="truncate text-xs text-slate-200">{train.name}</span>
                      <span className="ml-auto shrink-0 font-mono text-[10px] text-cyan-400">
                        {train.number}
                      </span>
                    </div>
                    <div className="mt-0.5 flex items-center justify-between pl-3.5 font-mono text-[9px] uppercase tracking-wide text-slate-500">
                      <span>
                        {train.source_station?.code ?? "—"} → {train.destination_station?.code ?? "—"}
                      </span>
                      <span className={route ? "text-slate-500" : "text-slate-700"}>
                        {route ? `${route.coordinates.length} nodes` : "no geometry"}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="panel px-3 py-2.5 text-[10px] leading-relaxed text-slate-500">
            <div className="flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.16em] text-slate-600">
              <Database className="h-3 w-3" /> Data basis
            </div>
            <p className="mt-1">
              Positions come from stored station coordinates. Route colour shows the last stored
              delay snapshot. This is not a live train feed.
            </p>
          </div>
        </aside>

        {/* Map canvas */}
        <div
          className="panel hud-corners group relative order-1 self-start overflow-hidden lg:order-2"
          onPointerMove={(event) => {
            const rect = event.currentTarget.getBoundingClientRect();
            setPointer({
              x: event.clientX - rect.left,
              y: event.clientY - rect.top,
              w: rect.width,
              h: rect.height,
            });
          }}
        >
          {/* Atmosphere */}
          <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_50%_35%,rgba(0,130,200,0.14),transparent_62%)]" />
          <div className="grid-lines pointer-events-none absolute inset-0 opacity-40" />
          <div
            className="map-sweep pointer-events-none absolute inset-0 opacity-[0.06]"
            style={{
              background:
                "conic-gradient(from 0deg, rgba(34,211,238,0.9), transparent 30%, transparent 100%)",
            }}
          />
          <div className="pointer-events-none absolute inset-0 overflow-hidden">
            <div className="animate-scan absolute inset-x-0 top-0 h-24 bg-gradient-to-b from-transparent via-cyan-400/[0.05] to-transparent" />
          </div>

          {/* HUD: title */}
          <div className="pointer-events-none absolute left-4 top-3 z-10">
            <div className="flex items-center gap-2 font-mono text-[10px] uppercase tracking-[0.22em] text-cyan-400">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-cyan-400" />
              Grid sector · India
            </div>
            <div className="mt-0.5 font-mono text-[9px] uppercase tracking-[0.18em] text-slate-600">
              {mappedStops} mapped nodes · {networkCoverage}% geometry coverage
            </div>
          </div>

          {/* HUD: zoom */}
          <div className="absolute right-3 top-3 z-10 flex flex-col gap-1.5">
            {[
              { icon: Plus, action: () => setZoom((z) => Math.min(3, z + 0.25)), label: "Zoom in" },
              { icon: Minus, action: () => setZoom((z) => Math.max(1, z - 0.25)), label: "Zoom out" },
              { icon: Maximize2, action: resetView, label: "Reset view" },
            ].map(({ icon: Icon, action, label }) => (
              <button
                key={label}
                onClick={action}
                aria-label={label}
                className="rounded-md border border-midnight-600 bg-midnight-950/85 p-1.5 text-slate-400 backdrop-blur transition hover:border-cyan-500/40 hover:text-cyan-300"
              >
                <Icon className="h-3.5 w-3.5" />
              </button>
            ))}
          </div>

          <div ref={scrollRef} className="relative w-full overflow-x-auto">
          <svg
            viewBox={`0 0 ${W} ${H}`}
            className="relative h-[420px] w-[720px] max-w-none sm:h-[620px] sm:w-full lg:h-[660px]"
            role="img"
            aria-label="Schematic map of Indian railway stations and stored routes"
          >
            <defs>
              <filter id="mapGlow" x="-60%" y="-60%" width="220%" height="220%">
                <feGaussianBlur stdDeviation="2.6" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
              <radialGradient id="stationCore">
                <stop offset="0%" stopColor="#F2FDFF" />
                <stop offset="52%" stopColor="#3BDCFF" />
                <stop offset="100%" stopColor="#0A5C7A" />
              </radialGradient>
              <radialGradient id="stationMajor">
                <stop offset="0%" stopColor="#FFFFFF" />
                <stop offset="42%" stopColor="#7DE9FF" />
                <stop offset="100%" stopColor="#0D7C9E" />
              </radialGradient>
              <radialGradient id="coverageFill" cx="50%" cy="42%" r="64%">
                <stop offset="0%" stopColor="rgba(34,211,238,0.12)" />
                <stop offset="66%" stopColor="rgba(90,160,255,0.05)" />
                <stop offset="100%" stopColor="rgba(34,211,238,0)" />
              </radialGradient>
            </defs>

            {/* frame rules */}
            <rect
              x={PAD - 24}
              y={PAD - 24}
              width={W - (PAD - 24) * 2}
              height={H - (PAD - 24) * 2}
              fill="none"
              stroke="rgba(34,211,238,0.08)"
              strokeWidth="1"
            />
            {lonTicks.map((tick) => (
              <g key={`lon-${tick.lon.toFixed(2)}`}>
                <line
                  x1={tick.x}
                  y1={PAD - 24}
                  x2={tick.x}
                  y2={PAD - 16}
                  stroke="rgba(34,211,238,0.35)"
                />
                <text
                  x={tick.x}
                  y={H - 16}
                  textAnchor="middle"
                  fontSize="9"
                  fill="rgba(90,140,160,0.75)"
                  fontFamily="var(--font-ibm-plex-mono), monospace"
                >
                  {tick.lon.toFixed(0)}°E
                </text>
              </g>
            ))}
            {latTicks.map((tick) => (
              <g key={`lat-${tick.lat.toFixed(2)}`}>
                <line
                  x1={PAD - 24}
                  y1={tick.y}
                  x2={PAD - 16}
                  y2={tick.y}
                  stroke="rgba(34,211,238,0.35)"
                />
                <text
                  x={PAD - 30}
                  y={tick.y + 3}
                  textAnchor="end"
                  fontSize="9"
                  fill="rgba(90,140,160,0.75)"
                  fontFamily="var(--font-ibm-plex-mono), monospace"
                >
                  {tick.lat.toFixed(0)}°N
                </text>
              </g>
            ))}

            {/* compass */}
            <g transform={`translate(${W - PAD + 6} ${PAD - 8})`} opacity="0.8">
              <circle r="16" fill="none" stroke="rgba(34,211,238,0.28)" />
              <path d="M0 -11 L4 4 L0 1 L-4 4 Z" fill="#22d3ee" opacity="0.9" />
              <text
                x="0"
                y="-11"
                textAnchor="middle"
                fontSize="8"
                fill="#7DE9FF"
                fontFamily="var(--font-ibm-plex-mono), monospace"
              >
                N
              </text>
            </g>

            {/* scale bar */}
            <g transform={`translate(${W - PAD - scaleBar} ${H - 42})`}>
              <line x1="0" y1="0" x2={scaleBar} y2="0" stroke="rgba(125,233,255,0.55)" strokeWidth="1" />
              <line x1="0" y1="-3" x2="0" y2="3" stroke="rgba(125,233,255,0.55)" />
              <line x1={scaleBar} y1="-3" x2={scaleBar} y2="3" stroke="rgba(125,233,255,0.55)" />
              <text
                x={scaleBar / 2}
                y="-6"
                textAnchor="middle"
                fontSize="8"
                fill="rgba(125,233,255,0.65)"
                fontFamily="var(--font-ibm-plex-mono), monospace"
              >
                500 km
              </text>
            </g>

            <g transform={groupTransform} style={{ transition: "transform 320ms ease-out" }}>
              {/* graticule */}
              <g stroke="rgba(34,211,238,0.07)" strokeWidth="1">
                {Array.from({ length: 13 }).map((_, i) => (
                  <line key={`v${i}`} x1={(W / 12) * i} y1={0} x2={(W / 12) * i} y2={H} />
                ))}
                {Array.from({ length: 9 }).map((_, i) => (
                  <line key={`h${i}`} x1={0} y1={(H / 8) * i} x2={W} y2={(H / 8) * i} />
                ))}
              </g>

              {/* orbital survey rings around the network centre */}
              <g fill="none" stroke="rgba(34,211,238,0.13)" strokeDasharray="2 10">
                {[150, 265, 385].map((radius) => (
                  <circle key={radius} cx={centerPoint.x} cy={centerPoint.y} r={radius} />
                ))}
                <circle
                  cx={centerPoint.x}
                  cy={centerPoint.y}
                  r={510}
                  stroke="rgba(167,139,250,0.12)"
                />
              </g>
              <g
                className="map-orbit"
                style={{
                  transformOrigin: `${centerPoint.x}px ${centerPoint.y}px`,
                  transformBox: "view-box",
                }}
              >
                <circle
                  cx={centerPoint.x}
                  cy={centerPoint.y}
                  r={265}
                  fill="none"
                  stroke="rgba(34,211,238,0.35)"
                  strokeWidth="1.3"
                  strokeDasharray="30 240"
                />
              </g>

              {/* data-derived coverage field */}
              {hull.length > 2 && (
                <polygon
                  points={hull.map(([x, y]) => `${x},${y}`).join(" ")}
                  fill="url(#coverageFill)"
                  stroke="#22d3ee"
                  strokeOpacity="0.3"
                  strokeWidth="1.2"
                  strokeDasharray="7 9"
                  strokeLinejoin="round"
                />
              )}

              {/* routes */}
              {routes.map((route) => {
                const projected = route.coordinates.map(([lat, lon]) => project(lat, lon));
                const points = projected.map(([x, y]) => `${x},${y}`).join(" ");
                const path = projected
                  .map(([x, y], i) => `${i === 0 ? "M" : "L"}${x} ${y}`)
                  .join(" ");
                const active = selectedTrain === route.train_number;
                const dimmed = selectedTrain !== null && !active;
                const highlight = selectedStation
                  ? (routesThroughStation.get(selectedStation.code) ?? []).includes(route.train_number)
                  : true;
                const faded = dimmed || !highlight;
                return (
                  <g key={route.train_number} opacity={faded ? 0.28 : 1}>
                    <polyline
                      points={points}
                      fill="none"
                      stroke={route.color}
                      strokeWidth={active ? 12 : 7}
                      strokeOpacity={faded ? 0.05 : 0.1}
                      strokeLinejoin="round"
                      strokeLinecap="round"
                    />
                    <polyline
                      points={points}
                      fill="none"
                      stroke={route.color}
                      strokeWidth={active ? 3.2 : 1.6}
                      strokeOpacity={faded ? 0.16 : active ? 1 : 0.5}
                      strokeLinejoin="round"
                      strokeLinecap="round"
                      filter={active ? "url(#mapGlow)" : undefined}
                      className={active ? "animate-dash" : undefined}
                      strokeDasharray={active ? "8 8" : "1 10"}
                      onClick={() => focusTrain(route)}
                      style={{ cursor: "pointer" }}
                    >
                      <title>{`Train ${route.train_number} — ${delayLabel(route.color)}`}</title>
                    </polyline>
                    {!faded && (
                      <circle r={active ? 3 : 2} fill="#BFF7FF" opacity={active ? 0.95 : 0.55}>
                        <animateMotion
                          dur={`${12 + route.coordinates.length * 2}s`}
                          repeatCount="indefinite"
                          path={path}
                        />
                      </circle>
                    )}
                    {active &&
                      [0, 0.33, 0.66].map((offset, i) => (
                        <circle key={i} r={2.4} fill="#FFFFFF" opacity="0.85">
                          <animateMotion
                            dur={`${12 + route.coordinates.length * 2}s`}
                            begin={`${offset * (12 + route.coordinates.length * 2)}s`}
                            repeatCount="indefinite"
                            path={path}
                          />
                        </circle>
                      ))}
                    {active && projected.length > 1 && (
                      <>
                        {[projected[0], projected[projected.length - 1]].map(([px, py], i) => (
                          <rect
                            key={i}
                            x={px - 4}
                            y={py - 4}
                            width={8}
                            height={8}
                            fill="#041018"
                            stroke={route.color}
                            strokeWidth="1.6"
                            transform={`rotate(45 ${px} ${py})`}
                          />
                        ))}
                      </>
                    )}
                  </g>
                );
              })}

              {/* selected route tag */}
              {selectedRoute && selectedRouteMidPoint && (
                <g transform={`translate(${selectedRouteMidPoint[0]} ${selectedRouteMidPoint[1] - 28})`}>
                  <rect
                    x={-34}
                    y={-11}
                    width={68}
                    height={19}
                    rx={5}
                    fill="rgba(2,10,20,0.92)"
                    stroke="rgba(34,211,238,0.55)"
                  />
                  <circle cx={-25} cy={-1} r={2.4} fill={selectedRoute.color} />
                  <text
                    x={-17}
                    y={3}
                    fontSize="10"
                    fill="#A5F3FC"
                    fontFamily="var(--font-ibm-plex-mono), monospace"
                    letterSpacing="0.06em"
                  >
                    {selectedRoute.train_number}
                  </text>
                </g>
              )}

              {/* selected route nodes */}
              {selectedRouteStations.size > 0 && (
                <g>
                  {stations
                    .filter((s) => selectedRouteStations.has(s.code))
                    .map((s) => {
                      const [x, y] = project(s.latitude, s.longitude);
                      return (
                        <circle
                          key={`sel-${s.id}`}
                          cx={x}
                          cy={y}
                          r={11}
                          fill="none"
                          stroke="#22d3ee"
                          strokeWidth="1"
                          strokeOpacity="0.5"
                          strokeDasharray="2 3"
                        />
                      );
                    })}
                </g>
              )}

              {/* stations */}
              {visibleStations.map((station) => {
                const [x, y] = project(station.latitude, station.longitude);
                const isSelected = selectedStation?.code === station.code;
                const isHovered = hoveredStation?.code === station.code;
                const onRoute = selectedTrain ? selectedRouteStations.has(station.code) : true;
                const faded = !onRoute;
                const radius = station.is_major ? 6.4 : 3.6;
                const label = labelPlacements.get(station.id);
                return (
                  <g
                    key={station.id}
                    transform={`translate(${x} ${y})`}
                    opacity={faded ? 0.4 : 1}
                    onPointerEnter={() => setHoveredStation(station)}
                    onPointerLeave={() => setHoveredStation(null)}
                    onClick={() => focusStation(station)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter") focusStation(station);
                    }}
                    tabIndex={0}
                    role="button"
                    aria-label={`${station.code} ${station.name}`}
                    style={{ cursor: "pointer", outline: "none" }}
                  >
                    {station.is_major && (
                      <circle
                        r={12}
                        fill="none"
                        stroke="#22d3ee"
                        strokeWidth="0.8"
                        strokeOpacity="0.3"
                        className="animate-radar"
                        style={{ transformBox: "fill-box", transformOrigin: "center" }}
                      />
                    )}
                    {isSelected && <circle r={17} fill="none" stroke="#A78BFA" strokeWidth="1.6" />}
                    {isSelected && (
                      <line x1="0" y1="-52" x2="0" y2="-16" stroke="#A78BFA" strokeWidth="1" strokeDasharray="2 2" />
                    )}
                    {isSelected && <circle cy="-54" r="2.4" fill="#C4B5FD" />}
                    <circle
                      r={radius + 3.5}
                      fill={station.is_major ? "rgba(34,211,238,0.12)" : "rgba(34,211,238,0.06)"}
                    />
                    <circle
                      r={radius}
                      fill={station.is_major ? "url(#stationMajor)" : "url(#stationCore)"}
                      stroke={isSelected ? "#C4B5FD" : isHovered ? "#ECFEFF" : "#7DE9FF"}
                      strokeWidth={isSelected || isHovered ? 1.6 : 1}
                    />
                    {label && (
                      <text
                        x={label.x}
                        y={label.y}
                        textAnchor={label.anchor}
                        fontSize={station.is_major ? LABEL_FONTS.major : LABEL_FONTS.minor}
                        fontFamily="var(--font-ibm-plex-mono), monospace"
                        letterSpacing="0.08em"
                        fill={
                          isSelected
                            ? "#C4B5FD"
                            : isHovered
                            ? "#ECFEFF"
                            : station.is_major
                            ? "#A8E6F5"
                            : "#5F93A6"
                        }
                        stroke="rgba(1,7,14,0.85)"
                        strokeWidth="3"
                        paintOrder="stroke"
                      >
                        {station.code}
                      </text>
                    )}
                  </g>
                );
              })}
            </g>
          </svg>
          </div>

          {/* Hover card */}
          {hoveredStation && (
            <div
              className="pointer-events-none absolute z-20 w-52 rounded-xl border border-cyan-500/30 bg-midnight-950/95 p-3 shadow-glow-strong backdrop-blur"
              style={{ left: tipLeft, top: tipTop }}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-white">{hoveredStation.name}</span>
                <span className="rounded border border-cyan-500/30 px-1.5 py-0.5 font-mono text-[9px] text-cyan-300">
                  {hoveredStation.code}
                </span>
              </div>
              <div className="mt-1 font-mono text-[9px] uppercase tracking-[0.14em] text-slate-500">
                {[hoveredStation.city, hoveredStation.state].filter(Boolean).join(" · ") || "Region not recorded"}
              </div>
              <div className="mt-2 grid grid-cols-2 gap-1 text-center">
                <div className="rounded-md bg-midnight-900/70 px-1 py-1">
                  <div className="text-[11px] font-semibold text-slate-200">{hoveredStation.train_count}</div>
                  <div className="font-mono text-[8px] uppercase tracking-wide text-slate-500">Services</div>
                </div>
                <div className="rounded-md bg-midnight-900/70 px-1 py-1">
                  <div className="text-[11px] font-semibold text-slate-200">{hoveredRoutes.length}</div>
                  <div className="font-mono text-[8px] uppercase tracking-wide text-slate-500">Routes</div>
                </div>
              </div>
              <div className="mt-2 flex items-center justify-between font-mono text-[8px] uppercase tracking-[0.14em] text-cyan-500/80">
                <span>
                  {hoveredStation.latitude.toFixed(2)}°N {hoveredStation.longitude.toFixed(2)}°E
                </span>
                <span>Click</span>
              </div>
            </div>
          )}

          {/* Legend */}
          <div className="absolute bottom-3 left-3 z-10 hidden rounded-xl border border-cyan-500/20 bg-midnight-950/90 p-3 backdrop-blur sm:block">
            <div className="mb-1.5 flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.2em] text-slate-400">
              <Layers className="h-3 w-3" /> Key
            </div>
            <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-[10px] text-slate-400">
              <div className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full border border-cyan-200 bg-cyan-400" />
                Major node
              </div>
              <div className="flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-cyan-500" />
                Station
              </div>
              <div className="flex items-center gap-1.5">
                <span className="h-px w-5 bg-[#00d4ff]" /> On time
              </div>
              <div className="flex items-center gap-1.5">
                <span className="h-px w-5 bg-[#ffaa00]" /> Moderate
              </div>
              <div className="flex items-center gap-1.5">
                <span className="h-px w-5 bg-[#ff4444]" /> High delay
              </div>
              <div className="flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-white" />
                Signal
              </div>
            </div>
          </div>

          {/* Readout */}
          <div className="absolute right-3 top-[7.6rem] z-10 hidden items-center gap-2 rounded-full border border-midnight-600 bg-midnight-950/85 px-2.5 py-1 font-mono text-[9px] uppercase tracking-[0.14em] text-slate-400 backdrop-blur sm:flex">
            <Gauge className="h-3 w-3 text-cyan-400" /> {zoom.toFixed(2)}×
            <span className="text-slate-600">·</span>
            {delayedRoutes > 0 ? (
              <span className="text-amber-300">{delayedRoutes} delayed</span>
            ) : (
              <span className="text-emerald-300">all on time</span>
            )}
          </div>

          {/* Corner ticks */}
          <span className="pointer-events-none absolute left-0 top-0 h-6 w-6 border-l border-t border-cyan-400/30" />
          <span className="pointer-events-none absolute right-0 top-0 h-6 w-6 border-r border-t border-cyan-400/30" />
          <span className="pointer-events-none absolute bottom-0 left-0 h-6 w-6 border-b border-l border-cyan-400/30" />
          <span className="pointer-events-none absolute bottom-0 right-0 h-6 w-6 border-b border-r border-cyan-400/30" />

          {loading && (
            <div className="absolute inset-0 z-20 flex items-center justify-center bg-midnight-950/70">
              <div className="flex items-center gap-2 font-mono text-xs uppercase tracking-[0.2em] text-cyan-300">
                <span className="h-2 w-2 animate-ping rounded-full bg-cyan-400" /> Loading network
              </div>
            </div>
          )}
          {!loading && stations.length === 0 && (
            <div className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-2 text-center">
              <MapPin className="h-8 w-8 text-midnight-500" />
              <p className="text-sm text-slate-400">No station coordinates available.</p>
              <p className="flex items-center gap-1 text-[11px] text-slate-600">
                <Info className="h-3 w-3" /> Start the API to load network data.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
