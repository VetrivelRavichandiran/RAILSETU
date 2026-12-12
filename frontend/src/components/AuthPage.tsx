"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Train, Mail, Lock, User as UserIcon, UserPlus, LogIn, AlertCircle,
  Eye, EyeOff, ShieldCheck, KeyRound, CheckCircle2, Radio, Ticket, Route,
  Copy, Sparkles, Trophy,
} from "lucide-react";
import { AuthError, useAuth } from "@/lib/auth";

type Mode = "login" | "signup" | "verify" | "forgot" | "reset";

const inputClass =
  "w-full rounded-lg border border-midnight-600 bg-midnight-700 py-2.5 pl-10 pr-10 text-sm text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500";

const highlights = [
  {
    icon: Radio,
    title: "Live running status",
    text: "See where a train is now, with the source and the time of the update.",
  },
  {
    icon: Ticket,
    title: "PNR and boarding details",
    text: "Read coach, berth and chart status for a booking number.",
  },
  {
    icon: Route,
    title: "Whole-network map",
    text: "Browse stations and routes, then open any train from the map.",
  },
];

export default function AuthPage() {
  const [mode, setMode] = useState<Mode>("login");
  const [email, setEmail] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [code, setCode] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [devCode, setDevCode] = useState("");
  const [copied, setCopied] = useState(false);
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const codeRef = useRef<HTMLInputElement>(null);
  const {
    user, isLoading, login, register, verifyEmail, resendCode,
    forgotPassword, resetPassword,
  } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && user) router.replace("/passenger");
  }, [isLoading, user, router]);

  useEffect(() => {
    if (mode !== "verify") return;
    codeRef.current?.focus();
  }, [mode]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const id = setInterval(() => setCooldown((s) => Math.max(s - 1, 0)), 1000);
    return () => clearInterval(id);
  }, [cooldown]);

  const switchMode = (next: Mode) => {
    setMode(next);
    setError("");
    setNotice("");
    setDevCode("");
    setCode("");
    setPassword("");
    setConfirmPassword("");
  };

  const startVerify = (emailAddress: string, message: string, developmentCode?: string) => {
    setEmail(emailAddress);
    setMode("verify");
    setError("");
    setNotice(message);
    setDevCode(developmentCode ?? "");
    setCooldown(60);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setNotice("");

    if (mode === "signup" || mode === "reset") {
      if (password.length < 6) {
        setError("Use at least 6 characters for the password.");
        return;
      }
      if (password !== confirmPassword) {
        setError("The two passwords do not match.");
        return;
      }
    }

    setLoading(true);
    try {
      if (mode === "login") {
        await login(email.trim(), password);
        return;
      }
      if (mode === "signup") {
        const result = await register(email.trim(), username.trim(), password, fullName.trim() || undefined);
        if (result.verification_required) {
          startVerify(email.trim(), result.message, result.dev_code ?? undefined);
        } else {
          setMode("login");
          setNotice("Account created. Sign in with your email and password.");
          setPassword("");
        }
        return;
      }
      if (mode === "forgot") {
        const result = await forgotPassword(email.trim());
        setMode("reset");
        setNotice(result.message);
        setDevCode(result.dev_code ?? "");
        setCode("");
        setPassword("");
        setConfirmPassword("");
        return;
      }
      if (mode === "reset") {
        const result = await resetPassword(email.trim(), code, password);
        switchMode("login");
        setNotice(result.message);
        setPassword("");
        return;
      }
      await verifyEmail(email.trim(), code);
    } catch (err) {
      const message = err instanceof Error ? err.message : "Something went wrong.";
      const status = err instanceof AuthError ? err.status : 0;
      if (mode === "login" && status === 403 && message.toLowerCase().includes("not verified")) {
        startVerify(email.trim(), message);
        setError("");
        return;
      }
      setError(message);
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    setError("");
    setResending(true);
    try {
      const result = await resendCode(email.trim());
      setNotice(result.message);
      if (result.dev_code) setDevCode(result.dev_code);
      setCooldown(60);
      setCode("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not resend the code.");
    } finally {
      setResending(false);
    }
  };

  const copyCode = async () => {
    try {
      await navigator.clipboard.writeText(devCode);
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      setError("Could not copy the code. Type it from the panel instead.");
    }
  };

  const switchToReset = () => {
    if (!email.trim()) {
      setError("Enter your email first, then choose Forgot password.");
      return;
    }
    setError("");
    setMode("forgot");
    setNotice("");
  };

  const title =
    mode === "login" ? "Welcome back"
    : mode === "signup" ? "Create your account"
    : mode === "verify" ? "Check your email"
    : mode === "forgot" ? "Reset your password"
    : "Enter the reset code";
  const subtitle =
    mode === "login" ? "Sign in to your saved journeys, alerts and reports."
    : mode === "signup" ? "One account for tracking, journeys and community reports."
    : mode === "verify" ? (devCode ? `We emailed a 6 digit code to ${email}. It is also shown at the top of this page.` : `We sent a 6 digit code to ${email}.`)
    : mode === "forgot" ? "We will email a 6 digit code to reset the password."
    : (devCode ? `Enter the code from the top of this page, then choose a new password.` : `Enter the code sent to ${email} and choose a new password.`);

  return (
    <div className="relative min-h-screen overflow-hidden bg-midnight-950 px-4 py-10 sm:px-6 lg:py-14">
      {/* Backdrop */}
      <div className="pointer-events-none absolute inset-0">
        <div className="grid-lines absolute inset-0 opacity-40" />
        <div className="animate-aurora absolute -left-24 top-0 h-72 w-72 rounded-full bg-cyan-500/15 blur-3xl" />
        <div className="animate-aurora absolute -right-20 bottom-0 h-80 w-80 rounded-full bg-violet-500/15 blur-3xl" />
        <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-cyan-400/50 to-transparent" />
      </div>

      {(mode === "verify" || mode === "reset") && devCode && (
        <div className="animate-slide-up relative z-20 mx-auto mb-8 w-full max-w-6xl">
          <div className="overflow-hidden rounded-2xl border border-cyan-400/35 bg-gradient-to-r from-cyan-500/15 via-midnight-900/90 to-violet-500/20 shadow-[0_24px_70px_-30px_rgba(0,212,255,0.6)]">
            <div className="animate-pulse-glow h-[3px] w-full bg-gradient-to-r from-cyan-400 via-violet-400 to-cyan-400" />
            <div className="flex flex-col gap-4 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
              <div className="flex min-w-0 items-start gap-3">
                <span className="relative mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-cyan-400/30 bg-cyan-500/15">
                  <Sparkles className="animate-pulse-glow h-5 w-5 text-cyan-300" />
                </span>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-400/40 bg-cyan-400/10 px-2.5 py-0.5 font-mono text-[10px] uppercase tracking-[0.2em] text-cyan-200">
                      <Trophy className="h-3 w-3" /> Rack It Up 2026
                    </span>
                    <span className="inline-flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.18em] text-emerald-300">
                      <span className="h-1.5 w-1.5 animate-pulse-glow rounded-full bg-emerald-400" />
                      Live code · demo mode
                    </span>
                  </div>
                  <p className="mt-1.5 text-sm leading-relaxed text-slate-300">
                    The same code we emailed to{" "}
                    <span className="break-all font-medium text-white">{email}</span>. Enter it
                    below to finish. Judges can read it here, so the demo never waits for the
                    inbox.
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-3 sm:shrink-0">
                <div className="flex gap-1.5">
                  {devCode.split("").map((digit, index) => (
                    <span
                      key={`${digit}-${index}`}
                      className="flex h-12 w-9 items-center justify-center rounded-lg border border-cyan-400/40 bg-midnight-950/90 font-mono text-2xl font-bold text-cyan-100 shadow-[0_0_24px_-6px_rgba(34,211,238,0.95)] sm:h-14 sm:w-11 sm:text-3xl"
                    >
                      {digit}
                    </span>
                  ))}
                </div>
                <button
                  type="button"
                  onClick={copyCode}
                  aria-label="Copy the verification code"
                  className="flex items-center gap-1.5 rounded-lg border border-cyan-400/30 bg-midnight-950/60 px-2.5 py-2 text-xs font-medium text-cyan-200 transition hover:border-cyan-400/60 hover:text-cyan-100"
                >
                  {copied ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                  {copied ? "Copied" : "Copy"}
                </button>
              </div>
            </div>
            <p className="border-t border-cyan-400/10 bg-midnight-950/50 px-5 py-2 font-mono text-[10px] uppercase tracking-[0.16em] text-slate-500 sm:px-6">
              Temporary display for the hackathon · hidden when APP_ENV=production
            </p>
          </div>
        </div>
      )}

      <div className="relative z-10 mx-auto grid w-full min-w-0 max-w-6xl items-center gap-12 lg:grid-cols-[1.05fr_0.95fr]">
        {/* Showcase, large screens only */}
        <section className="hidden lg:flex lg:flex-col lg:gap-9">
          <div className="flex items-center gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-400 to-blue-600 shadow-glow">
              <Train className="h-5 w-5 text-midnight-950" />
            </span>
            <div>
              <p className="font-display text-lg font-bold tracking-tight text-white">RAILSETU</p>
              <p className="font-mono text-[10px] uppercase tracking-[0.28em] text-cyan-300/80">
                Railway intelligence
              </p>
            </div>
          </div>

          <div className="animate-slide-up">
            <span className="inline-flex items-center gap-2 rounded-full border border-cyan-500/25 bg-cyan-500/10 px-3 py-1 font-mono text-[10px] uppercase tracking-[0.2em] text-cyan-300">
              <Radio className="h-3 w-3 animate-pulse-glow" /> Live network
            </span>
            <h1 className="mt-5 font-display text-[2.6rem] font-bold leading-[1.08] tracking-tight text-white">
              Every train.
              <br />
              Every platform.
              <br />
              <span className="text-gradient">One clear answer.</span>
            </h1>
            <p className="mt-5 max-w-md text-sm leading-relaxed text-slate-400">
              Track running status, check a PNR, read delay predictions and explore the
              whole network on one map. Each value states where it came from and how old
              it is, so you always know what is live.
            </p>
          </div>

          <div className="hud-panel hud-corners relative overflow-hidden rounded-2xl p-5">
            <div className="absolute inset-x-0 top-0 h-20 bg-[radial-gradient(ellipse_at_top,rgba(0,212,255,0.18),transparent_70%)]" />
            <div className="relative flex items-center justify-between font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
              <span>Route preview</span>
              <span className="flex items-center gap-1.5 text-cyan-300/80">
                <span className="h-1.5 w-1.5 animate-pulse-glow rounded-full bg-emerald-400" /> live map
              </span>
            </div>
            <div className="relative mt-4 flex items-center justify-between">
              <div>
                <p className="font-display text-xl font-semibold text-white">NDLS</p>
                <p className="text-[11px] text-slate-500">New Delhi</p>
              </div>
              <div className="mx-4 flex-1">
                <svg viewBox="0 0 240 24" className="h-6 w-full" preserveAspectRatio="none">
                  <line x1="2" y1="12" x2="238" y2="12" stroke="#1e2d40" strokeWidth="2" />
                  <line
                    x1="2" y1="12" x2="238" y2="12"
                    stroke="#22d3ee" strokeWidth="2"
                    strokeDasharray="10 12" strokeLinecap="round"
                    className="animate-dash"
                  />
                  <circle cx="2" cy="12" r="3.5" fill="#22d3ee" />
                  <circle cx="238" cy="12" r="3.5" fill="#a78bfa" />
                </svg>
              </div>
              <div className="text-right">
                <p className="font-display text-xl font-semibold text-white">HWH</p>
                <p className="text-[11px] text-slate-500">Howrah</p>
              </div>
            </div>
            <p className="relative mt-3 font-mono text-[9px] uppercase tracking-[0.18em] text-slate-600">
              Map preview · every marker shows its source
            </p>
          </div>

          <ul className="space-y-4">
            {highlights.map((item) => (
              <li key={item.title} className="flex items-start gap-3">
                <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-cyan-500/20 bg-cyan-500/10">
                  <item.icon className="h-4 w-4 text-cyan-300" />
                </span>
                <div>
                  <p className="text-sm font-medium text-white">{item.title}</p>
                  <p className="mt-0.5 text-xs leading-relaxed text-slate-500">{item.text}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>

        <div className="mx-auto w-full min-w-0 max-w-md lg:mx-0 lg:justify-self-end">
        <div className="mb-8 text-center">
          <div className="inline-flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-500 to-blue-600 mb-4">
            <Train className="h-7 w-7 text-white" />
          </div>
          <h1 className="font-display text-2xl font-bold text-white">{title}</h1>
          <p className="mt-2 text-sm text-slate-400">{subtitle}</p>
        </div>

        <div className="rounded-3xl bg-gradient-to-b from-cyan-400/40 via-midnight-600/60 to-violet-500/30 p-px shadow-[0_30px_80px_-30px_rgba(0,190,255,0.35)]">
          <div className="rounded-[calc(1.5rem-1px)] bg-midnight-900/95 p-6 backdrop-blur sm:p-8">
          {(mode === "login" || mode === "signup") && (
            <div className="mb-6 grid grid-cols-2 gap-1 rounded-lg bg-midnight-900/70 p-1">
              {(["login", "signup"] as const).map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => switchMode(item)}
                  className={`rounded-md px-3 py-2 text-sm font-medium transition ${
                    mode === item
                      ? "bg-midnight-700 text-white"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {item === "login" ? "Sign in" : "Sign up"}
                </button>
              ))}
            </div>
          )}

          {error && (
            <div className="mb-4 flex items-start gap-2 rounded-lg bg-rose-500/10 border border-rose-500/20 px-4 py-3 text-sm text-rose-300">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span className="min-w-0 break-words">{error}</span>
            </div>
          )}

          {notice && !error && (
            <div className="mb-4 flex items-start gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <span className="min-w-0 break-words">{notice}</span>
            </div>
          )}

          {(mode === "verify" || mode === "reset") && devCode && (
            <div className="mb-4 flex items-center gap-2 rounded-lg border border-cyan-500/20 bg-cyan-500/[0.06] px-4 py-2.5 text-xs text-cyan-200/90">
              <KeyRound className="h-3.5 w-3.5 shrink-0" />
              <span>The code from the email is in the panel at the top of this page.</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "forgot" ? (
              <>
                <div>
                  <label htmlFor="email" className="block text-sm font-medium text-slate-300 mb-1.5">
                    Email
                  </label>
                  <div className="relative">
                    <Mail className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                    <input
                      id="email"
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      required
                      className={inputClass}
                      placeholder="you@example.com"
                    />
                  </div>
                </div>
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full rounded-lg bg-cyan-500 py-2.5 text-sm font-semibold text-midnight-900 hover:bg-cyan-400 disabled:opacity-50 transition flex items-center justify-center gap-2"
                >
                  {loading ? (
                    <div className="h-4 w-4 animate-spin rounded-full border-2 border-midnight-900 border-t-transparent" />
                  ) : (
                    <>
                      <Mail className="h-4 w-4" /> Send reset code
                    </>
                  )}
                </button>
                <div className="text-center text-xs text-slate-400">
                  <button type="button" onClick={() => switchMode("login")} className="hover:text-slate-200">
                    Back to sign in
                  </button>
                </div>
              </>
            ) : mode === "reset" ? (
              <>
                <div>
                  <label htmlFor="code" className="block text-sm font-medium text-slate-300 mb-1.5">
                    6 digit reset code
                  </label>
                  <div className="relative">
                    <KeyRound className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                    <input
                      id="code"
                      type="text"
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      value={code}
                      onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                      required
                      maxLength={6}
                      className="w-full rounded-lg border border-midnight-600 bg-midnight-700 py-3 pl-10 pr-3 text-center font-mono text-xl tracking-[0.4em] text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500"
                      placeholder="000000"
                    />
                  </div>
                </div>
                <div>
                  <label htmlFor="password" className="block text-sm font-medium text-slate-300 mb-1.5">
                    New password
                  </label>
                  <div className="relative">
                    <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                    <input
                      id="password"
                      type={showPassword ? "text" : "password"}
                      autoComplete="new-password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                      minLength={6}
                      className={inputClass}
                      placeholder="••••••••"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      aria-label={showPassword ? "Hide password" : "Show password"}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300"
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
                <div>
                  <label htmlFor="confirm" className="block text-sm font-medium text-slate-300 mb-1.5">
                    Confirm new password
                  </label>
                  <div className="relative">
                    <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                    <input
                      id="confirm"
                      type={showPassword ? "text" : "password"}
                      autoComplete="new-password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      required
                      minLength={6}
                      className={inputClass}
                      placeholder="••••••••"
                    />
                  </div>
                </div>
                <button
                  type="submit"
                  disabled={loading || code.length !== 6}
                  className="w-full rounded-lg bg-cyan-500 py-2.5 text-sm font-semibold text-midnight-900 hover:bg-cyan-400 disabled:opacity-50 transition flex items-center justify-center gap-2"
                >
                  {loading ? (
                    <div className="h-4 w-4 animate-spin rounded-full border-2 border-midnight-900 border-t-transparent" />
                  ) : (
                    <>
                      <ShieldCheck className="h-4 w-4" /> Set new password
                    </>
                  )}
                </button>
                <div className="text-center text-xs text-slate-400">
                  <button type="button" onClick={() => switchMode("login")} className="hover:text-slate-200">
                    Back to sign in
                  </button>
                </div>
              </>
            ) : mode === "verify" ? (
              <>
                <div>
                  <label htmlFor="code" className="block text-sm font-medium text-slate-300 mb-1.5">
                    6 digit code
                  </label>
                  <div className="relative">
                    <KeyRound className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                    <input
                      id="code"
                      ref={codeRef}
                      type="text"
                      inputMode="numeric"
                      autoComplete="one-time-code"
                      value={code}
                      onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                      required
                      maxLength={6}
                      className="w-full rounded-lg border border-midnight-600 bg-midnight-700 py-3 pl-10 pr-3 text-center font-mono text-xl tracking-[0.4em] text-white placeholder-slate-500 focus:border-cyan-500 focus:outline-none focus:ring-1 focus:ring-cyan-500"
                      placeholder="000000"
                    />
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={loading || code.length !== 6}
                  className="w-full rounded-lg bg-cyan-500 py-2.5 text-sm font-semibold text-midnight-900 hover:bg-cyan-400 disabled:opacity-50 transition flex items-center justify-center gap-2"
                >
                  {loading ? (
                    <div className="h-4 w-4 animate-spin rounded-full border-2 border-midnight-900 border-t-transparent" />
                  ) : (
                    <>
                      <ShieldCheck className="h-4 w-4" /> Verify and sign in
                    </>
                  )}
                </button>

                <div className="flex items-center justify-between text-xs text-slate-400">
                  <button type="button" onClick={() => switchMode("login")} className="hover:text-slate-200">
                    Use another account
                  </button>
                  <button
                    type="button"
                    onClick={handleResend}
                    disabled={resending || cooldown > 0}
                    className="text-cyan-400 hover:text-cyan-300 disabled:text-slate-500"
                  >
                    {resending ? "Sending…" : cooldown > 0 ? `Resend in ${cooldown}s` : "Resend code"}
                  </button>
                </div>
              </>
            ) : (
              <>
                {mode === "signup" && (
                  <div>
                    <label htmlFor="fullName" className="block text-sm font-medium text-slate-300 mb-1.5">
                      Full name <span className="text-slate-500">(optional)</span>
                    </label>
                    <div className="relative">
                      <UserIcon className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                      <input
                        id="fullName"
                        type="text"
                        autoComplete="name"
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        className={inputClass}
                        placeholder="Shalini Kumari"
                      />
                    </div>
                  </div>
                )}

                <div>
                  <label htmlFor="email" className="block text-sm font-medium text-slate-300 mb-1.5">
                    Email
                  </label>
                  <div className="relative">
                    <Mail className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                    <input
                      id="email"
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      required
                      className={inputClass}
                      placeholder="you@example.com"
                    />
                  </div>
                </div>

                {mode === "signup" && (
                  <div>
                    <label htmlFor="username" className="block text-sm font-medium text-slate-300 mb-1.5">
                      Username
                    </label>
                    <div className="relative">
                      <UserIcon className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                      <input
                        id="username"
                        type="text"
                        autoComplete="username"
                        value={username}
                        onChange={(e) => setUsername(e.target.value.replace(/[^a-zA-Z0-9_]/g, ""))}
                        required
                        minLength={3}
                        maxLength={100}
                        className={inputClass}
                        placeholder="shalini_k"
                      />
                    </div>
                  </div>
                )}

                <div>
                  <label htmlFor="password" className="block text-sm font-medium text-slate-300 mb-1.5">
                    Password
                  </label>
                  <div className="relative">
                    <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                    <input
                      id="password"
                      type={showPassword ? "text" : "password"}
                      autoComplete={mode === "login" ? "current-password" : "new-password"}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                      minLength={6}
                      className={inputClass}
                      placeholder="••••••••"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      aria-label={showPassword ? "Hide password" : "Show password"}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300"
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                  {mode === "login" && (
                    <div className="mt-2 text-right">
                      <button
                        type="button"
                        onClick={switchToReset}
                        className="text-xs text-cyan-400 hover:text-cyan-300"
                      >
                        Forgot password?
                      </button>
                    </div>
                  )}
                </div>

                {mode === "signup" && (
                  <div>
                    <label htmlFor="confirm" className="block text-sm font-medium text-slate-300 mb-1.5">
                      Confirm password
                    </label>
                    <div className="relative">
                      <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-500" />
                      <input
                        id="confirm"
                        type={showPassword ? "text" : "password"}
                        autoComplete="new-password"
                        value={confirmPassword}
                        onChange={(e) => setConfirmPassword(e.target.value)}
                        required
                        minLength={6}
                        className={inputClass}
                        placeholder="••••••••"
                      />
                    </div>
                  </div>
                )}

                <button
                  type="submit"
                  disabled={loading}
                  className="w-full rounded-lg bg-cyan-500 py-2.5 text-sm font-semibold text-midnight-900 hover:bg-cyan-400 disabled:opacity-50 transition flex items-center justify-center gap-2"
                >
                  {loading ? (
                    <div className="h-4 w-4 animate-spin rounded-full border-2 border-midnight-900 border-t-transparent" />
                  ) : mode === "login" ? (
                    <>
                      <LogIn className="h-4 w-4" /> Sign in
                    </>
                  ) : (
                    <>
                      <UserPlus className="h-4 w-4" /> Create account
                    </>
                  )}
                </button>

                <p className="text-center text-xs text-slate-500">
                  {mode === "signup"
                    ? "We email a 6 digit code to confirm the address."
                    : "You stay signed in on this device until you log out."}
                </p>
              </>
            )}
          </form>

          {(mode === "login" || mode === "signup") && (
            <div className="mt-6 text-center text-sm text-slate-400">
              {mode === "login" ? "New to RAILSETU?" : "Already have an account?"}{" "}
              <button
                type="button"
                onClick={() => switchMode(mode === "login" ? "signup" : "login")}
                className="text-cyan-400 hover:text-cyan-300 font-medium"
              >
                {mode === "login" ? "Create an account" : "Sign in"}
              </button>
            </div>
          )}
          </div>
        </div>

        <p className="mt-6 flex items-center justify-center gap-2 text-center text-xs text-slate-500">
          <ShieldCheck className="h-3.5 w-3.5 text-cyan-500" />
          Passwords are stored as a one-way hash. RAILSETU never stores the plain password.
        </p>
        </div>
      </div>
    </div>
  );
}
