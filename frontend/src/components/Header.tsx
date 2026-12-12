"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { Train, Menu, User, LogOut, Sparkles, X } from "lucide-react";
import { useEffect, useState } from "react";

const LINKS = [
  { href: "/passenger", label: "Dashboard" },
  { href: "/journeys", label: "Journeys" },
  { href: "/tracking", label: "Tracking" },
  { href: "/pnr", label: "PNR" },
  { href: "/map", label: "Map" },
  { href: "/predict", label: "Predict" },
  { href: "/crowd", label: "CrowdSense" },
  { href: "/community", label: "Community" },
  { href: "/twin", label: "Digital Twin" },
  { href: "/assistant", label: "AI", highlight: true },
];

export default function Header() {
  const { user, logout } = useAuth();
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setMobileOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const linkClass = (href: string, highlight?: boolean) =>
    `flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[12.5px] transition ${
      pathname === href
        ? "bg-cyan-500/10 text-cyan-200 ring-1 ring-cyan-400/25"
        : highlight
        ? "text-violet-300 hover:bg-violet-500/10 hover:text-violet-200"
        : "text-slate-400 hover:bg-white/[0.04] hover:text-cyan-300"
    }`;

  return (
    <header className="sticky top-0 z-50 border-b border-cyan-500/10 bg-midnight-900/85 backdrop-blur-xl">
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <div className="flex h-16 items-center justify-between gap-3">
          <Link href="/" className="group flex shrink-0 items-center gap-2.5">
            <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 to-blue-600 shadow-glow transition group-hover:shadow-glow-strong">
              <Train className="h-5 w-5 text-midnight-950" />
              <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full border border-midnight-900 bg-emerald-400" />
            </div>
            <div className="leading-none">
              <span className="font-display text-lg font-bold tracking-tight text-white">
                RAILSETU
              </span>
              <p className="mt-1 font-mono text-[9px] uppercase leading-none tracking-[0.22em] text-cyan-400">
                Connecting journeys
              </p>
            </div>
          </Link>

          <nav className="hidden items-center gap-0.5 lg:flex xl:gap-1">
            {LINKS.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className={linkClass(link.href, link.highlight)}
              >
                {link.highlight && <Sparkles className="h-3 w-3" />}
                {link.label}
              </Link>
            ))}
            {user?.role === "admin" && (
              <Link href="/admin" className={linkClass("/admin")}>
                Operations
              </Link>
            )}
          </nav>

          <div className="hidden items-center gap-2 md:flex">
            {user ? (
              <div className="flex items-center gap-2">
                <div className="flex items-center gap-2 rounded-full border border-midnight-600 bg-midnight-800/70 px-3 py-1.5">
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-cyan-500/15">
                    <User className="h-3.5 w-3.5 text-cyan-400" />
                  </span>
                  <span className="max-w-[9rem] truncate text-sm text-slate-200">
                    {user.username}
                  </span>
                </div>
                <button
                  onClick={logout}
                  aria-label="Log out"
                  className="rounded-full border border-midnight-600 p-2 text-slate-400 transition hover:border-rose-500/40 hover:text-rose-400"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <Link
                href="/auth"
                className="rounded-full bg-cyan-500 px-4 py-1.5 text-sm font-semibold text-midnight-950 shadow-glow transition hover:bg-cyan-400"
              >
                Sign In
              </Link>
            )}
          </div>

          <button
            className="rounded-lg border border-midnight-600 p-2 text-slate-300 lg:hidden"
            onClick={() => setMobileOpen((open) => !open)}
            aria-label={mobileOpen ? "Close menu" : "Toggle menu"}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="animate-slide-up border-t border-midnight-600 bg-midnight-900/98 px-4 pb-5 pt-3 lg:hidden">
          <div className="grid grid-cols-2 gap-1.5">
            {LINKS.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center gap-2 rounded-xl px-3 py-2.5 text-sm transition ${
                  pathname === link.href
                    ? "bg-cyan-500/10 text-cyan-200 ring-1 ring-cyan-400/25"
                    : link.highlight
                    ? "bg-violet-500/10 text-violet-200"
                    : "text-slate-300 hover:bg-midnight-800"
                }`}
              >
                {link.highlight && <Sparkles className="h-3.5 w-3.5" />}
                {link.label}
              </Link>
            ))}
            {user?.role === "admin" && (
              <Link
                href="/admin"
                onClick={() => setMobileOpen(false)}
                className="rounded-xl px-3 py-2.5 text-sm text-violet-300 hover:bg-midnight-800"
              >
                Operations
              </Link>
            )}
          </div>
          <div className="mt-3 border-t border-midnight-600 pt-3 md:hidden">
            {user ? (
              <button
                onClick={() => {
                  setMobileOpen(false);
                  logout();
                }}
                className="flex w-full items-center gap-2 rounded-xl px-3 py-2.5 text-left text-sm text-rose-400 hover:bg-rose-500/10"
              >
                <LogOut className="h-4 w-4" /> Log out
              </button>
            ) : (
              <Link
                href="/auth"
                onClick={() => setMobileOpen(false)}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-cyan-500 px-3 py-2.5 text-sm font-semibold text-midnight-950"
              >
                <User className="h-4 w-4" /> Sign in
              </Link>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
