"use client";

import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Train } from "lucide-react";
import { AuthProvider, useAuth } from "@/lib/auth";
import Header from "@/components/Header";
import SystemBar from "@/components/SystemBar";
import FloatingAssistant from "@/components/FloatingAssistant";
import type { ReactNode } from "react";

function Splash() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-midnight-900">
      <div className="flex flex-col items-center gap-3">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-500 to-blue-600">
          <Train className="h-7 w-7 text-white" />
        </div>
        <div className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-400 border-t-transparent" />
        <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-slate-500">
          Loading RAILSETU
        </p>
      </div>
    </div>
  );
}

// Pages that work for a visitor who is not signed in. The AI assistant and the
// public railway data pages must open without an account; everything else needs
// a session, and those pages also guard themselves.
const PUBLIC_PATHS = new Set(["/", "/auth", "/assistant", "/tracking", "/pnr", "/map"]);

function Shell({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const onAuthPage = pathname === "/auth";
  const isPublic = PUBLIC_PATHS.has(pathname);

  useEffect(() => {
    if (isLoading) return;
    if (!user && !isPublic) {
      router.replace("/auth");
      return;
    }
    if (user && (onAuthPage || pathname === "/")) {
      router.replace("/passenger");
    }
  }, [isLoading, user, isPublic, onAuthPage, pathname, router]);

  // The sign-in page has no app chrome around it.
  if (isLoading) return <Splash />;
  if (!user && onAuthPage) {
    return (
      <div className="min-h-screen bg-midnight-900 text-slate-200">
        {children}
      </div>
    );
  }
  if (!user && !isPublic) return <Splash />;

  return (
    <div className="min-h-screen bg-midnight-900 text-slate-200 flex flex-col">
      <SystemBar />
      <Header />
      <main className="flex-1">{children}</main>
      <footer className="border-t border-midnight-600 py-6 text-center text-sm text-slate-500">
        <p>RAILSETU — Connecting Journeys. Predicting Tomorrow.</p>
      </footer>
      <FloatingAssistant />
    </div>
  );
}

export default function RootClient({ children }: { children: ReactNode }) {
  return (
    <AuthProvider>
      <Shell>{children}</Shell>
    </AuthProvider>
  );
}
