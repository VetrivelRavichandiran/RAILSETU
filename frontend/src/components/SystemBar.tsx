"use client";

import { useEffect, useState } from "react";
import { Activity, Radio } from "lucide-react";

function useClock() {
  const [now, setNow] = useState<Date | null>(null);

  useEffect(() => {
    const tick = () => setNow(new Date());
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, []);

  return now;
}

export default function SystemBar() {
  const now = useClock();

  const pad = (value: number) => String(value).padStart(2, "0");
  const hhmm = now ? `${pad(now.getHours())}:${pad(now.getMinutes())}` : "--:--";
  const seconds = now ? pad(now.getSeconds()) : "--";

  const date = now
    ? now.toLocaleDateString("en-IN", {
        weekday: "short",
        day: "2-digit",
        month: "short",
        year: "numeric",
      })
    : "";

  const zone = now
    ? new Intl.DateTimeFormat("en-IN", { timeZoneName: "short" })
        .formatToParts(now)
        .find((part) => part.type === "timeZoneName")?.value ?? ""
    : "";

  return (
    <div className="border-b border-cyan-500/10 bg-midnight-950/90">
      <div className="mx-auto flex h-9 max-w-7xl items-center justify-between px-4 font-mono text-[10px] uppercase tracking-[0.22em] sm:px-6">
        <div className="flex items-center gap-3 text-slate-500">
          <span className="relative flex h-1.5 w-1.5">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-70" />
            <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-400" />
          </span>
          <span className="text-slate-400">System console</span>
          <span className="text-slate-700">/</span>
          <span className="hidden items-center gap-1.5 sm:flex">
            <Activity className="h-3 w-3 text-cyan-500" />
            Operations
          </span>
          <span className="hidden text-slate-700 md:inline">/</span>
          <span className="hidden text-slate-500 md:inline">Indian Railways network</span>
        </div>

        <div className="flex items-center gap-3">
          <Radio className="hidden h-3 w-3 text-cyan-500/70 sm:block" />
          <span className="hidden text-slate-500 sm:inline">{date}</span>
          <span className="flex items-baseline gap-1 text-cyan-300">
            <span className="tabular-nums text-sm tracking-[0.18em] text-glow-cyan">{hhmm}</span>
            <span className="animate-clock-blink tabular-nums text-sm tracking-[0.18em] text-cyan-500">
              :{seconds}
            </span>
          </span>
          <span className="text-slate-600">{zone || "LOCAL"}</span>
        </div>
      </div>
    </div>
  );
}
