import Link from "next/link";
import {
  Train, MapPin, Clock, BarChart3, Users, Shield, Search, ArrowRight,
  Sparkles, Radio, Database, Bot, Ticket, Route,
} from "lucide-react";

const features = [
  {
    icon: Search,
    title: "Train Discovery",
    desc: "Search by train number or name, compare trains between stations, and read the full timetable route.",
    href: "/tracking",
    accent: "from-cyan-400/20 to-blue-500/10",
  },
  {
    icon: MapPin,
    title: "Railway Map",
    desc: "See stations and route lines on one map. Every marker states the source of its data.",
    href: "/map",
    accent: "from-emerald-400/20 to-cyan-500/10",
  },
  {
    icon: Clock,
    title: "Delay Prediction",
    desc: "Statistical delay estimates with confidence and the basis of each estimate shown.",
    href: "/predict",
    accent: "from-amber-400/20 to-orange-500/10",
  },
  {
    icon: BarChart3,
    title: "Operations Centre",
    desc: "Network views for signed-in operators: stations, delays and active alerts.",
    href: "/admin",
    accent: "from-violet-400/20 to-fuchsia-500/10",
  },
  {
    icon: Users,
    title: "Community Reports",
    desc: "Passenger crowd and disruption reports, clearly marked as community data.",
    href: "/community",
    accent: "from-rose-400/20 to-pink-500/10",
  },
  {
    icon: Shield,
    title: "Digital Twin",
    desc: "Simulate a delay on a 3D route and see how it spreads. Results are labelled simulated.",
    href: "/twin",
    accent: "from-cyan-400/20 to-violet-500/10",
  },
];

const provenance = [
  { label: "Official timetable", detail: "Stored train and station data seeded from a fixed dataset." },
  { label: "Live tracking", detail: "Shown only when a live provider is configured." },
  { label: "Predictions", detail: "Model output with confidence, never presented as live data." },
  { label: "Community", detail: "Passenger reports, separate from railway information." },
];

const aiActions = [
  { icon: Clock, label: "Where is train 12627 now?" },
  { icon: Ticket, label: "Check my PNR status" },
  { icon: Route, label: "Plan NDLS to MAS" },
];

export default function Home() {
  return (
    <div>
      <section className="relative overflow-hidden border-b border-midnight-600">
        <div className="absolute inset-0 bg-hero-glow" />
        <div className="grid-lines absolute inset-0 opacity-30" />
        <div className="absolute -right-24 top-10 h-72 w-72 rounded-full bg-cyan-500/10 blur-3xl" />
        <div className="absolute -left-20 bottom-0 h-64 w-64 rounded-full bg-violet-500/10 blur-3xl" />

        <div className="relative mx-auto grid max-w-7xl gap-10 px-4 py-16 sm:px-6 sm:py-24 lg:grid-cols-[1.15fr_0.85fr] lg:items-center">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-cyan-500/25 bg-cyan-500/[0.07] px-3 py-1 font-mono text-[10px] uppercase tracking-[0.2em] text-cyan-300">
              <Radio className="h-3 w-3 animate-pulse" /> Railway intelligence platform
            </div>
            <h1 className="mt-5 font-display text-4xl font-bold leading-[1.05] tracking-tight text-white sm:text-6xl">
              Connecting Journeys.
              <span className="mt-1 block text-gradient">Predicting Tomorrow.</span>
            </h1>
            <p className="mt-6 max-w-xl text-base leading-relaxed text-slate-400 sm:text-lg">
              Search trains, follow routes, read delay predictions and see community
              reports in one place. RAILSETU labels every value with its source, so you
              always know what is live and what is not.
            </p>

            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link href="/tracking" className="btn-primary">
                Search trains <ArrowRight className="h-4 w-4" />
              </Link>
              <Link href="/assistant" className="btn-ghost">
                <Sparkles className="h-4 w-4 text-violet-300" /> Ask RAILSETU AI
              </Link>
            </div>

            <div className="mt-7 flex flex-wrap gap-2">
              {["Live running status", "PNR enquiry", "Delay predictions", "3D digital twin"].map(
                (chip) => (
                  <span
                    key={chip}
                    className="rounded-full border border-midnight-600 bg-midnight-800/60 px-3 py-1 text-[11px] text-slate-400"
                  >
                    {chip}
                  </span>
                )
              )}
            </div>
            <p className="mt-5 text-xs leading-relaxed text-slate-500">
              Live tracking needs a railway data provider. Without one, RAILSETU shows
              timetable data and states that live status is unavailable.
            </p>
          </div>

          {/* AI panel */}
          <div className="relative">
            <div className="panel hud-corners relative overflow-hidden p-5">
              <div className="absolute inset-x-0 top-0 h-24 bg-[radial-gradient(ellipse_at_top,rgba(139,92,246,0.22),transparent_70%)]" />
              <div className="relative flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 to-violet-600 shadow-glow">
                    <Bot className="h-5 w-5 text-midnight-950" />
                  </span>
                  <div>
                    <p className="font-display text-sm font-semibold text-white">RAILSETU AI</p>
                    <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-slate-500">
                      Railway companion
                    </p>
                  </div>
                </div>
                <span className="rounded-full border border-cyan-500/25 bg-cyan-500/10 px-2 py-0.5 font-mono text-[9px] uppercase tracking-wider text-cyan-300">
                  Example chat
                </span>
              </div>

              <div className="relative mt-5 space-y-2">
                <div className="ml-auto w-fit max-w-[80%] rounded-2xl rounded-br-sm border border-cyan-500/20 bg-cyan-500/10 px-3 py-2 text-xs text-slate-200">
                  Plan my journey from New Delhi to Chennai
                </div>
                <div className="w-fit max-w-[88%] rounded-2xl rounded-bl-sm border border-midnight-600 bg-midnight-800 px-3 py-2 text-xs leading-relaxed text-slate-300">
                  Here are the direct trains from the timetable, with the source and the
                  route. Live timings are not included.
                </div>
              </div>

              <div className="relative mt-4 space-y-1.5">
                {aiActions.map((action) => (
                  <Link
                    key={action.label}
                    href="/assistant"
                    className="flex items-center gap-2 rounded-lg border border-midnight-600 bg-midnight-900/60 px-3 py-2 text-xs text-slate-300 transition hover:border-cyan-500/35 hover:text-white"
                  >
                    <action.icon className="h-3.5 w-3.5 text-cyan-400" />
                    {action.label}
                    <ArrowRight className="ml-auto h-3 w-3 text-slate-600" />
                  </Link>
                ))}
              </div>
              <p className="relative mt-3 font-mono text-[9px] uppercase tracking-[0.18em] text-slate-600">
                Answers state source and freshness
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl font-bold text-white">What you can do</h2>
            <p className="mt-2 text-sm text-slate-400">
              Each module uses the same backend API and the same design system.
            </p>
          </div>
          <Link
            href="/assistant"
            className="flex items-center gap-1.5 text-xs font-medium text-cyan-300 hover:text-cyan-200"
          >
            <Sparkles className="h-3.5 w-3.5" /> One assistant for all of it
          </Link>
        </div>
        <div className="mt-8 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((f) => (
            <Link
              key={f.title}
              href={f.href}
              className="panel panel-hover group relative overflow-hidden p-5"
            >
              <div
                className={`absolute inset-x-0 top-0 h-28 bg-gradient-to-b ${f.accent} opacity-0 transition group-hover:opacity-100`}
              />
              <div className="relative flex h-10 w-10 items-center justify-center rounded-xl border border-cyan-500/15 bg-cyan-500/10">
                <f.icon className="h-5 w-5 text-cyan-400" />
              </div>
              <h3 className="relative mt-4 font-display text-base font-semibold text-white">
                {f.title}
              </h3>
              <p className="relative mt-2 text-sm leading-relaxed text-slate-400">{f.desc}</p>
              <span className="relative mt-4 inline-flex items-center gap-1 text-xs font-medium text-cyan-400 opacity-0 transition group-hover:opacity-100">
                Open <ArrowRight className="h-3 w-3" />
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section className="border-y border-midnight-600 bg-midnight-800/40">
        <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6">
          <div className="flex items-center gap-2">
            <Database className="h-5 w-5 text-cyan-400" />
            <h2 className="font-display text-xl font-semibold text-white">Data you can trust</h2>
          </div>
          <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {provenance.map((p) => (
              <div key={p.label} className="panel p-4">
                <div className="text-sm font-medium text-white">{p.label}</div>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-400">{p.detail}</p>
              </div>
            ))}
          </div>
          <div className="mt-6 flex flex-wrap items-center gap-3 rounded-xl border border-cyan-500/15 bg-cyan-500/[0.04] px-4 py-3">
            <Train className="h-4 w-4 text-cyan-400" />
            <p className="text-xs leading-relaxed text-slate-400">
              No invented positions, times, platforms or PNR results. When a source is
              missing, the app says so.
            </p>
            <Link
              href="/tracking"
              className="ml-auto flex items-center gap-1 text-xs font-medium text-cyan-300 hover:text-cyan-200"
            >
              See a route <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
