"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Bot, Sparkles } from "lucide-react";

/** Floating entry point to RAILSETU AI on every page except the assistant. */
export default function FloatingAssistant() {
  const pathname = usePathname();
  if (pathname === "/assistant") return null;

  return (
    <Link
      href="/assistant"
      aria-label="Open RAILSETU AI assistant"
      className="group fixed bottom-5 right-5 z-40 flex items-center gap-2 rounded-full border border-cyan-400/30 bg-midnight-800/95 p-2 shadow-glow-strong backdrop-blur transition hover:border-cyan-400/60 hover:bg-midnight-700 sm:pr-4"
    >
      <span className="relative flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-cyan-400 to-violet-600">
        <Bot className="h-5 w-5 text-midnight-950" />
        <Sparkles className="absolute -right-1 -top-1 h-3.5 w-3.5 text-cyan-200" />
      </span>
      <span className="hidden text-left leading-tight sm:block">
        <span className="block text-xs font-semibold text-white">RAILSETU AI</span>
        <span className="block text-[10px] text-slate-400">Ask about your train</span>
      </span>
    </Link>
  );
}
