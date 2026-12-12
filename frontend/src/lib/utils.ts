import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatTime(iso: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false });
}

export function formatDelay(minutes: number): string {
  if (minutes <= 0) return "On Time";
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return h > 0 ? `+${h}h ${m}m` : `+${m}m`;
}

export function statusColor(status: string): string {
  const map: Record<string, string> = {
    on_time: "text-emerald-400",
    moving: "text-cyan-400",
    stopped: "text-amber-400",
    delayed: "text-orange-400",
    arrived: "text-blue-400",
    cancelled: "text-rose-400",
    unknown: "text-slate-400",
  };
  return map[status] || "text-slate-400";
}
