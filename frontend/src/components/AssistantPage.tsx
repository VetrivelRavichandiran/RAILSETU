"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Bot, Send, Square, Copy, Check, RefreshCw, Trash2, Plus, Menu,
  MessageSquare, Clock, Ticket, Search, Route, MapPin, Sparkles,
  Cpu, Database, AlertTriangle, ChevronRight, History, Globe2, X,
} from "lucide-react";
import Markdown from "@/components/Markdown";
import { useAuth } from "@/lib/auth";

const API = "/api/v1";
const STORAGE_KEY = "railsetu_ai_conversations";

interface ToolUsed {
  name: string;
  success?: boolean;
}

interface Source {
  tool: string;
  source?: string | null;
  data_status?: string | null;
  timestamp?: string | null;
}

interface SourceInfo {
  status?: string;
  provider?: string | null;
  model?: string | null;
  intent?: string;
  language?: string;
  language_name?: string;
  sources?: Source[];
  note?: string | null;
  stream_mode?: string;
}

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp?: string;
  toolsUsed?: ToolUsed[];
  sourceInfo?: SourceInfo;
  pending?: boolean;
  stopped?: boolean;
  error?: boolean;
}

interface StoredConversation {
  id: string;
  title: string;
  messages: Message[];
  updatedAt: number;
}

const QUICK_ACTIONS = [
  { label: "Check Train Status", prompt: "Where is train 12627 now?", icon: Clock },
  { label: "Check PNR", prompt: "Check my PNR 1234567890", icon: Ticket },
  { label: "Find Trains", prompt: "Find trains from NDLS to HWH", icon: Search },
  { label: "Plan My Journey", prompt: "Plan my journey from New Delhi to Chennai", icon: Route },
  { label: "Find a Station", prompt: "Tell me about station CNB", icon: MapPin },
  { label: "Ask Railway AI", prompt: "Explain RAC and waiting list", icon: Sparkles },
];

const TOOL_LABELS: Record<string, string> = {
  search_trains: "Train search",
  search_stations: "Station search",
  get_train_details: "Train details",
  get_train_route: "Route",
  get_train_running_status: "Live status",
  check_pnr_status: "PNR",
  get_station_details: "Station",
  get_train_eta: "ETA prediction",
  get_delay_prediction: "Delay prediction",
  get_crowd_estimation: "Crowd estimate",
  get_community_reports: "Community reports",
  compare_trains: "Train comparison",
  get_journey_information: "Journey",
  simulate_train_delay: "Digital twin",
};

const LANGUAGES = [
  { value: "", label: "Auto" },
  { value: "en", label: "English" },
  { value: "hi", label: "हिन्दी" },
  { value: "ta", label: "தமிழ்" },
  { value: "kn", label: "ಕನ್ನಡ" },
  { value: "te", label: "తెలుగు" },
];

function newId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `m-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function loadStored(): StoredConversation[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export default function AssistantPage() {
  const { token } = useAuth();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [statusText, setStatusText] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [history, setHistory] = useState<StoredConversation[]>([]);
  const [language, setLanguage] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [providerInfo, setProviderInfo] = useState<{
    configured: string[];
    primary: string | null;
    tools: number;
  }>({ configured: [], primary: null, tools: 0 });
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const endRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const messagesRef = useRef<Message[]>(messages);

  messagesRef.current = messages;

  useEffect(() => {
    setHistory(loadStored());
    (async () => {
      try {
        const res = await fetch(`${API}/assistant/status`);
        if (!res.ok) return;
        const data = await res.json();
        setProviderInfo({
          configured: data.configured_providers ?? [],
          primary: data.primary_provider ?? null,
          tools: data.tools_available ?? 0,
        });
      } catch {
        // status is optional decoration
      }
    })();
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, statusText]);

  // Persist the active conversation locally so a reload keeps the history.
  useEffect(() => {
    if (!conversationId || messages.length === 0) return;
    const firstUser = messages.find((m) => m.role === "user");
    const entry: StoredConversation = {
      id: conversationId,
      title: (firstUser?.content ?? "New conversation").slice(0, 70),
      messages,
      updatedAt: Date.now(),
    };
    setHistory((prev) => {
      const next = [entry, ...prev.filter((item) => item.id !== conversationId)].slice(0, 30);
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {
        // storage may be full or blocked
      }
      return next;
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [messages, conversationId]);

  const updateMessage = useCallback((id: string, patch: Partial<Message>) => {
    setMessages((prev) =>
      prev.map((message) => (message.id === id ? { ...message, ...patch } : message))
    );
  }, []);

  const stop = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  const send = useCallback(
    async (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || busy) return;

      const userMessage: Message = {
        id: newId(),
        role: "user",
        content: trimmed,
        timestamp: new Date().toISOString(),
      };
      const assistantId = newId();
      setMessages((prev) => [
        ...prev,
        userMessage,
        {
          id: assistantId,
          role: "assistant",
          content: "",
          pending: true,
          timestamp: new Date().toISOString(),
        },
      ]);
      setInput("");
      setBusy(true);
      setError(null);
      setStatusText("Thinking…");

      const controller = new AbortController();
      abortRef.current = controller;

      let answer = "";
      let meta: SourceInfo | null = null;
      let toolsUsed: ToolUsed[] = [];

      // One state update per animation frame instead of one per token. The page
      // re-parses Markdown on each update, so batching keeps the text smooth.
      let frame = 0;
      const flush = () => {
        frame = 0;
        updateMessage(assistantId, { content: answer, pending: true });
      };
      const scheduleFlush = () => {
        if (frame) return;
        frame =
          typeof requestAnimationFrame === "function"
            ? requestAnimationFrame(flush)
            : (setTimeout(flush, 16) as unknown as number);
      };
      const cancelFlush = () => {
        if (!frame) return;
        if (typeof cancelAnimationFrame === "function") cancelAnimationFrame(frame);
        else clearTimeout(frame);
        frame = 0;
      };

      try {
        const res = await fetch(`${API}/assistant/chat/stream`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
          },
          body: JSON.stringify({
            message: trimmed,
            conversation_id: conversationId,
            language: language || undefined,
          }),
          signal: controller.signal,
        });

        if (!res.ok || !res.body) {
          let detail = "The assistant is unavailable. Please try again.";
          try {
            const data = await res.json();
            if (typeof data.detail === "string") detail = data.detail;
          } catch {
            // keep the default
          }
          throw new Error(detail);
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const frames = buffer.split("\n\n");
          buffer = frames.pop() ?? "";

          for (const frame of frames) {
            const lines = frame.split("\n");
            let eventName = "message";
            const dataLines: string[] = [];
            for (const line of lines) {
              if (line.startsWith("event:")) eventName = line.slice(6).trim();
              else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
            }
            if (dataLines.length === 0) continue;
            let payload: any;
            try {
              payload = JSON.parse(dataLines.join("\n"));
            } catch {
              continue;
            }

            if (eventName === "meta") {
              if (payload.conversation_id && payload.conversation_id !== conversationId) {
                setConversationId(payload.conversation_id);
              }
              if (payload.primary) {
                setProviderInfo((prev) => ({ ...prev, primary: payload.primary }));
              }
            } else if (eventName === "status") {
              setStatusText(payload.message ?? "Working…");
            } else if (eventName === "delta") {
              answer += payload.text ?? "";
              scheduleFlush();
            } else if (eventName === "done") {
              cancelFlush();
              answer = payload.message ?? answer;
              meta = payload.source_info ?? null;
              toolsUsed = payload.tools_used ?? [];
              updateMessage(assistantId, {
                content: answer,
                pending: false,
                toolsUsed,
                sourceInfo: meta ?? undefined,
                timestamp: payload.timestamp ?? new Date().toISOString(),
              });
            } else if (eventName === "error") {
              throw new Error(payload.message ?? "The assistant could not answer.");
            }
          }
        }

        cancelFlush();
        if (!answer) {
          updateMessage(assistantId, {
            content: "The assistant did not return an answer. Please try again.",
            pending: false,
            error: true,
          });
        } else {
          updateMessage(assistantId, { pending: false });
        }
      } catch (err) {
        cancelFlush();
        const aborted = (err as Error)?.name === "AbortError";
        if (aborted) {
          updateMessage(assistantId, {
            content: answer || "Generation stopped.",
            pending: false,
            stopped: true,
          });
        } else {
          const message = (err as Error)?.message || "Network error.";
          setError(message);
          updateMessage(assistantId, {
            content: answer || `I could not answer this time. ${message}`,
            pending: false,
            error: true,
          });
        }
      } finally {
        abortRef.current = null;
        setBusy(false);
        setStatusText("");
        textareaRef.current?.focus();
      }
    },
    [busy, conversationId, language, token, updateMessage]
  );

  function handleKeyDown(event: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void send(input);
    }
  }

  function newChat() {
    abortRef.current?.abort();
    setMessages([]);
    setConversationId(null);
    setInput("");
    setError(null);
    setSidebarOpen(false);
    textareaRef.current?.focus();
  }

  async function clearChat() {
    if (conversationId) {
      try {
        await fetch(`${API}/assistant/conversations/${conversationId}/clear`, {
          method: "POST",
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
      } catch {
        // local clear still applies
      }
    }
    newChat();
  }

  function openConversation(entry: StoredConversation) {
    abortRef.current?.abort();
    setConversationId(entry.id);
    setMessages(entry.messages ?? []);
    setError(null);
    setSidebarOpen(false);
  }

  function deleteConversation(id: string) {
    setHistory((prev) => {
      const next = prev.filter((item) => item.id !== id);
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
    if (id === conversationId) newChat();
  }

  async function copyMessage(message: Message) {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopiedId(message.id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      // clipboard blocked
    }
  }

  function regenerate() {
    if (busy) return;
    const lastUserIndex = [...messages].reverse().findIndex((m) => m.role === "user");
    if (lastUserIndex === -1) return;
    const index = messages.length - 1 - lastUserIndex;
    const lastUser = messages[index];
    setMessages(messages.slice(0, index));
    void send(lastUser.content);
  }

  const hasConversation = messages.length > 0;
  const providerLabel =
    providerInfo.configured.length > 0
      ? providerInfo.primary
        ? `${providerInfo.primary} · ${providerInfo.configured.length} provider${
            providerInfo.configured.length > 1 ? "s" : ""
          }`
        : `${providerInfo.configured.length} provider(s)`
      : "No AI key";

  return (
    <div className="flex h-[calc(100dvh-108px)] bg-midnight-950">
      {/* Conversation history, desktop */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-midnight-600 bg-midnight-900/60 lg:flex">
        <div className="p-3">
          <button
            onClick={newChat}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 px-3 py-2 text-sm font-semibold text-midnight-950 transition hover:bg-cyan-400"
          >
            <Plus className="h-4 w-4" /> New conversation
          </button>
        </div>
        <div className="flex items-center gap-2 px-4 pb-2 pt-1 text-[11px] uppercase tracking-wider text-slate-500">
          <History className="h-3.5 w-3.5" /> History
        </div>
        <div className="flex-1 space-y-1 overflow-y-auto px-2 pb-4">
          {history.length === 0 && (
            <p className="px-2 py-3 text-xs leading-relaxed text-slate-500">
              Your conversations appear here. They are stored in this browser.
            </p>
          )}
          {history.map((entry) => (
            <div
              key={entry.id}
              className={`group flex items-center gap-1 rounded-lg px-2 py-2 text-xs transition ${
                entry.id === conversationId
                  ? "bg-cyan-500/10 text-cyan-200"
                  : "text-slate-300 hover:bg-midnight-800"
              }`}
            >
              <button
                onClick={() => openConversation(entry)}
                className="min-w-0 flex-1 truncate text-left"
                title={entry.title}
              >
                {entry.title}
              </button>
              <button
                onClick={() => deleteConversation(entry.id)}
                aria-label="Delete conversation"
                className="opacity-0 transition group-hover:opacity-100"
              >
                <Trash2 className="h-3.5 w-3.5 text-slate-500 hover:text-rose-400" />
              </button>
            </div>
          ))}
        </div>
        <div className="border-t border-midnight-600 p-3 text-[11px] leading-relaxed text-slate-500">
          <div className="flex items-center gap-1.5">
            <Cpu className="h-3 w-3 text-cyan-400" />
            <span className="truncate">{providerLabel}</span>
          </div>
          <p className="mt-1.5">{providerInfo.tools} railway tools available</p>
          <p className="mt-1.5">
            Live position appears only when the railway provider returns it.
          </p>
        </div>
      </aside>

      {/* Main panel */}
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <header className="sticky top-16 z-10 border-b border-midnight-600 bg-midnight-900/95 backdrop-blur">
          <div className="mx-auto flex max-w-4xl items-center justify-between gap-3 px-4 py-3">
            <div className="flex min-w-0 items-center gap-3">
              <button
                onClick={() => setSidebarOpen(true)}
                aria-label="Open conversation history"
                className="rounded-lg border border-midnight-600 p-2 text-slate-300 lg:hidden"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-cyan-400 to-violet-600 shadow-glow">
                <Bot className="h-5 w-5 text-midnight-950" />
              </div>
              <div className="min-w-0">
                <h1 className="truncate font-display text-lg font-bold text-white">RAILSETU AI</h1>
                <p className="truncate text-[11px] text-slate-400">Your intelligent railway companion</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span
                className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] sm:flex ${
                  providerInfo.configured.length > 0
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                    : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                }`}
              >
                <Cpu className="h-3 w-3" />
                {providerLabel}
              </span>
              <button
                onClick={clearChat}
                disabled={!hasConversation}
                className="rounded-lg border border-midnight-600 p-2 text-slate-400 transition hover:border-rose-500/40 hover:text-rose-400 disabled:opacity-40"
                aria-label="Clear conversation"
              >
                <Trash2 className="h-4 w-4" />
              </button>
              <button
                onClick={newChat}
                className="rounded-lg border border-midnight-600 p-2 text-slate-400 transition hover:border-cyan-500/40 hover:text-cyan-300"
                aria-label="New conversation"
              >
                <Plus className="h-4 w-4" />
              </button>
            </div>
          </div>
        </header>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto">
          <div className="mx-auto max-w-4xl px-4 py-6">
            {!hasConversation ? (
              <div className="py-4">
                <div className="text-center">
                  <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-400/20 to-violet-500/20 ring-1 ring-cyan-500/20">
                    <Bot className="h-8 w-8 text-cyan-300" />
                  </div>
                  <h2 className="mt-4 font-display text-2xl font-bold text-white">
                    Namaste. I am your railway companion.
                  </h2>
                  <p className="mx-auto mt-2 max-w-xl text-sm leading-relaxed text-slate-400">
                    Ask about trains, live running status, PNR, routes, stations or
                    journey plans. Railway facts come from the RAILSETU services, and
                    every answer says where its data came from.
                  </p>
                </div>

                <div className="mx-auto mt-7 grid max-w-2xl grid-cols-2 gap-2.5 sm:grid-cols-3">
                  {QUICK_ACTIONS.map((action) => (
                    <button
                      key={action.label}
                      onClick={() => void send(action.prompt)}
                      className="group flex flex-col items-start gap-2 rounded-xl border border-midnight-600 bg-midnight-800 p-3 text-left transition hover:border-cyan-500/40 hover:bg-midnight-800/80"
                    >
                      <action.icon className="h-4 w-4 text-cyan-400" />
                      <span className="text-xs font-medium text-slate-200">{action.label}</span>
                    </button>
                  ))}
                </div>

                <div className="mx-auto mt-6 max-w-2xl rounded-xl border border-midnight-600 bg-midnight-900/60 p-4">
                  <div className="flex items-center gap-2 text-xs font-medium text-slate-300">
                    <Globe2 className="h-3.5 w-3.5 text-cyan-400" />
                    Ask in English, हिन्दी, தமிழ், ಕನ್ನಡ or తెలుగు
                  </div>
                  <p className="mt-1.5 text-[11px] leading-relaxed text-slate-500">
                    The answer stays in your language. Live position data needs a
                    configured railway provider; without it the assistant says the
                    information could not be verified.
                  </p>
                </div>
              </div>
            ) : (
              <div className="space-y-5">
                {messages.map((message) => (
                  <div
                    key={message.id}
                    className={`flex gap-3 ${message.role === "user" ? "flex-row-reverse" : ""}`}
                  >
                    <div
                      className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${
                        message.role === "user"
                          ? "bg-cyan-500/20 text-cyan-300"
                          : "bg-violet-500/20 text-violet-300"
                      }`}
                    >
                      {message.role === "user" ? (
                        <span className="text-xs font-semibold">You</span>
                      ) : (
                        <Bot className="h-4 w-4" />
                      )}
                    </div>

                    <div className={`min-w-0 max-w-[88%] ${message.role === "user" ? "items-end" : ""}`}>
                      <div
                        className={`rounded-2xl border px-4 py-3 ${
                          message.role === "user"
                            ? "border-cyan-500/25 bg-cyan-500/10"
                            : message.error
                            ? "border-rose-500/30 bg-rose-500/5"
                            : "border-midnight-600 bg-midnight-800"
                        }`}
                      >
                        {message.role === "user" ? (
                          <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-100">
                            {message.content}
                          </p>
                        ) : message.pending && !message.content ? (
                          <div className="flex items-center gap-2 text-sm text-slate-400">
                            <span className="flex gap-1">
                              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-cyan-400 [animation-delay:-0.2s]" />
                              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-cyan-400 [animation-delay:-0.1s]" />
                              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-cyan-400" />
                            </span>
                            {statusText || "Thinking…"}
                          </div>
                        ) : (
                          <Markdown content={message.content} />
                        )}

                        {message.pending && message.content && (
                          <span className="mt-1 inline-block h-4 w-0.5 animate-pulse bg-cyan-400 align-text-bottom" />
                        )}

                        {message.stopped && (
                          <p className="mt-2 text-[11px] text-amber-400">Stopped by you.</p>
                        )}

                        {message.toolsUsed && message.toolsUsed.length > 0 && (
                          <div className="mt-3 border-t border-midnight-600 pt-2.5">
                            <div className="flex flex-wrap gap-1.5">
                              {message.toolsUsed.map((tool, toolIndex) => (
                                <span
                                  key={`${tool.name}-${toolIndex}`}
                                  className={`flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] ${
                                    tool.success === false
                                      ? "bg-rose-500/10 text-rose-300"
                                      : "bg-emerald-500/10 text-emerald-300"
                                  }`}
                                >
                                  <Database className="h-2.5 w-2.5" />
                                  {TOOL_LABELS[tool.name] ?? tool.name}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {message.sourceInfo?.sources && message.sourceInfo.sources.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-1.5 text-[10px] text-slate-500">
                            {message.sourceInfo.sources.map((source, sourceIndex) => (
                              <span
                                key={`${source.tool}-${sourceIndex}`}
                                className="rounded border border-midnight-600 px-1.5 py-0.5"
                                title={`${source.tool}${source.timestamp ? ` · ${source.timestamp}` : ""}`}
                              >
                                {source.source ?? source.data_status ?? source.tool}
                              </span>
                            ))}
                          </div>
                        )}

                        {message.sourceInfo?.note && (
                          <p className="mt-2 rounded-lg bg-midnight-950/60 px-2.5 py-2 text-[11px] leading-relaxed text-amber-300/90">
                            {message.sourceInfo.note}
                          </p>
                        )}
                      </div>

                      {message.role === "assistant" && !message.pending && (
                        <div className="mt-1.5 flex items-center gap-3 px-1 text-[10px] text-slate-500">
                          <span>
                            {message.timestamp
                              ? new Date(message.timestamp).toLocaleTimeString([], {
                                  hour: "2-digit",
                                  minute: "2-digit",
                                })
                              : ""}
                          </span>
                          {message.sourceInfo?.provider && (
                            <span className="flex items-center gap-1">
                              <Cpu className="h-2.5 w-2.5" />
                              {message.sourceInfo.provider}
                              {message.sourceInfo.model ? ` · ${message.sourceInfo.model}` : ""}
                            </span>
                          )}
                          {message.sourceInfo?.language_name &&
                            message.sourceInfo.language_name !== "English" && (
                              <span>{message.sourceInfo.language_name}</span>
                            )}
                          <button
                            onClick={() => void copyMessage(message)}
                            className="flex items-center gap-1 hover:text-cyan-300"
                          >
                            {copiedId === message.id ? (
                              <>
                                <Check className="h-3 w-3" /> Copied
                              </>
                            ) : (
                              <>
                                <Copy className="h-3 w-3" /> Copy
                              </>
                            )}
                          </button>
                          <button
                            onClick={regenerate}
                            className="flex items-center gap-1 hover:text-cyan-300"
                          >
                            <RefreshCw className="h-3 w-3" /> Regenerate
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
                <div ref={endRef} />
              </div>
            )}
          </div>
        </div>

        {/* Composer */}
        <div className="border-t border-midnight-600 bg-midnight-900/95 backdrop-blur">
          <div className="mx-auto max-w-4xl px-4 py-3">
            {error && (
              <div className="mb-2 flex items-center gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
                <AlertTriangle className="h-3.5 w-3.5" />
                <span className="min-w-0 flex-1">{error}</span>
                <button onClick={() => setError(null)} aria-label="Dismiss">
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            )}
            <div className="flex items-end gap-2">
              <div className="flex flex-1 flex-col rounded-xl border border-midnight-600 bg-midnight-800 focus-within:border-cyan-500/60">
                <textarea
                  ref={textareaRef}
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Ask about a train, PNR, route, station or journey…"
                  rows={1}
                  maxLength={2000}
                  className="max-h-40 min-h-[46px] w-full resize-none bg-transparent px-3.5 py-3 text-sm text-white placeholder-slate-500 focus:outline-none"
                />
                <div className="flex items-center justify-between gap-2 px-2 pb-1.5">
                  <div className="flex items-center gap-2">
                    <Globe2 className="h-3.5 w-3.5 text-slate-500" />
                    <select
                      value={language}
                      onChange={(event) => setLanguage(event.target.value)}
                      aria-label="Answer language"
                      className="rounded border border-midnight-600 bg-midnight-900 px-1.5 py-0.5 text-[11px] text-slate-300 focus:outline-none"
                    >
                      {LANGUAGES.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                    {busy && statusText && (
                      <span className="flex items-center gap-1 text-[11px] text-cyan-300">
                        <RefreshCw className="h-3 w-3 animate-spin" /> {statusText}
                      </span>
                    )}
                  </div>
                  <span className="text-[10px] text-slate-600">{input.length}/2000</span>
                </div>
              </div>
              {busy ? (
                <button
                  onClick={stop}
                  className="flex h-[46px] items-center justify-center gap-1.5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 text-sm font-medium text-rose-300 transition hover:bg-rose-500/20"
                >
                  <Square className="h-4 w-4" /> Stop
                </button>
              ) : (
                <button
                  onClick={() => void send(input)}
                  disabled={!input.trim()}
                  className="flex h-[46px] items-center justify-center gap-1.5 rounded-xl bg-cyan-500 px-4 text-sm font-semibold text-midnight-950 transition hover:bg-cyan-400 disabled:opacity-40"
                >
                  <Send className="h-4 w-4" /> Send
                </button>
              )}
            </div>
            <p className="mt-1.5 text-center text-[10px] text-slate-600">
              Railway facts come from RAILSETU services and are labelled with their source.
              Predictions are not live data.{" "}
              <Link href="/pnr" className="text-slate-500 underline hover:text-cyan-300">
                PNR page
              </Link>
            </p>
          </div>
        </div>
      </div>

      {/* Mobile history drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-midnight-950/70 backdrop-blur-sm"
            onClick={() => setSidebarOpen(false)}
          />
          <div className="absolute left-0 top-0 flex h-full w-72 flex-col border-r border-midnight-600 bg-midnight-900">
            <div className="flex items-center justify-between px-4 py-3">
              <span className="font-display text-sm font-semibold text-white">Conversations</span>
              <button onClick={() => setSidebarOpen(false)} aria-label="Close history">
                <X className="h-4 w-4 text-slate-400" />
              </button>
            </div>
            <div className="px-3 pb-2">
              <button
                onClick={newChat}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 px-3 py-2 text-sm font-semibold text-midnight-950"
              >
                <Plus className="h-4 w-4" /> New conversation
              </button>
            </div>
            <div className="flex-1 space-y-1 overflow-y-auto px-2 py-2">
              {history.length === 0 && (
                <p className="px-2 text-xs text-slate-500">No conversations yet.</p>
              )}
              {history.map((entry) => (
                <button
                  key={entry.id}
                  onClick={() => openConversation(entry)}
                  className={`flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left text-xs ${
                    entry.id === conversationId
                      ? "bg-cyan-500/10 text-cyan-200"
                      : "text-slate-300 hover:bg-midnight-800"
                  }`}
                >
                  <MessageSquare className="h-3.5 w-3.5 shrink-0" />
                  <span className="min-w-0 flex-1 truncate">{entry.title}</span>
                  <ChevronRight className="h-3 w-3 shrink-0 opacity-60" />
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
