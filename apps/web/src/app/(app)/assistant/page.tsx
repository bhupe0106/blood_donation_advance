"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { AlertTriangle, BookOpen, Bot, ExternalLink, Send, ShieldAlert, Sparkles, UserRound } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, PageHeader, Select, Skeleton, Textarea } from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/lib/store";
import type { FAQ } from "@/lib/types";
import { titleCase } from "@/lib/utils";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Array<{ title?: string; source_title?: string; url?: string; source_url?: string }> | null;
  escalation?: boolean | null;
}

interface AskResponse {
  session_id: string;
  message: { id: string; content: string; sources: Array<{ title?: string; source_title?: string; url?: string; source_url?: string }>; escalation: boolean; created_at: string };
  suggestions: string[];
  disclaimer: string;
}

const LANGUAGES = [
  { value: "en", label: "English" },
  { value: "ta", label: "தமிழ் (Tamil)" },
];

const WELCOME =
  "Hello. I answer general questions about blood donation, requests and this platform using reviewed articles. I cannot assess your eligibility or give medical advice.";

export default function AssistantPage() {
  const user = useAuthStore((state) => state.user);
  const [language, setLanguage] = useState<"en" | "ta">(user?.preferred_language === "ta" ? "ta" : "en");
  const [messages, setMessages] = useState<ChatMessage[]>([
    { id: "welcome", role: "assistant", content: WELCOME },
  ]);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [disclaimer, setDisclaimer] = useState(
    "Educational information only. Not medical advice. Final decisions belong to qualified clinicians.",
  );
  const scrollRef = useRef<HTMLDivElement>(null);

  const faq = useQuery({
    queryKey: ["assistant", "faq", language],
    queryFn: () =>
      api.get<{ language: string; articles: FAQ[]; suggestions: string[] }>(`/assistant/faq/?language=${language}`),
  });

  useEffect(() => {
    if (faq.data?.suggestions) setSuggestions(faq.data.suggestions);
  }, [faq.data]);

  const ask = useMutation({
    mutationFn: (message: string) =>
      api.post<AskResponse>("/assistant/ask/", {
        message,
        language,
        session_id: sessionId,
      }),
    onSuccess: (data) => {
      setSessionId(data.session_id);
      setMessages((current) => [
        ...current,
        {
          id: data.message.id,
          role: "assistant",
          content: data.message.content,
          sources: data.message.sources,
          escalation: data.message.escalation,
        },
      ]);
      setSuggestions(data.suggestions ?? []);
      setDisclaimer(data.disclaimer);
      setError("");
    },
    onError: (caught) => {
      setError((caught as ApiError).message);
      setMessages((current) => current.slice(0, -1));
    },
  });

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, ask.isPending]);

  function send(text: string) {
    const message = text.trim();
    if (!message || ask.isPending) return;
    setMessages((current) => [
      ...current,
      { id: `local-${Date.now()}`, role: "user", content: message },
    ]);
    setInput("");
    ask.mutate(message);
  }

  function resetChat() {
    setMessages([{ id: "welcome", role: "assistant", content: WELCOME }]);
    setSessionId(null);
    setError("");
    setSuggestions(faq.data?.suggestions ?? []);
  }

  return (
    <div>
      <PageHeader
        eyebrow="Reviewed knowledge"
        title="LifeLink assistant"
        description="A retrieval-based assistant over reviewed articles. It never diagnoses, determines eligibility or replaces a clinician."
        actions={
          <Select value={language} onChange={(event) => setLanguage(event.target.value as "en" | "ta")} aria-label="Assistant language" className="w-40">
            {LANGUAGES.map((item) => (
              <option key={item.value} value={item.value}>{item.label}</option>
            ))}
          </Select>
        }
      />

      <div className="grid gap-4 lg:grid-cols-[1.4fr_0.6fr]">
        <Card className="flex h-[620px] flex-col overflow-hidden">
          <div className="flex items-center gap-2 border-b bg-navy px-4 py-3 text-white">
            <span className="rounded-lg bg-white/10 p-1.5"><Bot className="h-4 w-4" /></span>
            <div>
              <p className="text-sm font-semibold">Assistant</p>
              <p className="text-[11px] text-white/70">
                {user?.preferred_language ? `Preferred language: ${titleCase(language)}` : "Reviewed knowledge only"}
              </p>
            </div>
            <button onClick={resetChat} className="ml-auto rounded-lg border border-white/20 px-2.5 py-1 text-[11px] font-medium text-white/80 hover:bg-white/10">
              New chat
            </button>
          </div>

          <div ref={scrollRef} className="flex-1 space-y-4 overflow-y-auto p-4">
            {messages.map((message) => {
              const mine = message.role === "user";
              return (
                <div key={message.id} className={mine ? "flex justify-end" : "flex justify-start"}>
                  <div className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm ${mine ? "bg-[#DC2626] text-white" : "border bg-card"}`}>
                    <div className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide opacity-70">
                      {mine ? <UserRound className="h-3 w-3" /> : <Sparkles className="h-3 w-3" />}
                      {mine ? "You" : "LifeLink assistant"}
                    </div>
                    <p className="whitespace-pre-wrap leading-relaxed">{message.content}</p>
                    {message.escalation ? (
                      <div className="mt-2 rounded-lg border border-amber-300 bg-amber-50 p-2 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-100">
                        <p className="flex items-center gap-1 font-semibold"><ShieldAlert className="h-3.5 w-3.5" /> Speak to a professional</p>
                        <p className="mt-1">This question needs a clinician or the facility directly. In an emergency call local emergency services.</p>
                      </div>
                    ) : null}
                    {message.sources?.length ? (
                      <div className="mt-2 space-y-1 border-t pt-2 text-[11px]">
                        <p className="font-semibold text-muted-foreground">Sources</p>
                        {message.sources.slice(0, 4).map((source, index) => {
                          const url = source.url ?? source.source_url;
                          const label = source.title ?? source.source_title ?? `Source ${index + 1}`;
                          return url ? (
                            <a key={`${label}-${index}`} href={url} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-[#DC2626] hover:underline">
                              {label} <ExternalLink className="h-2.5 w-2.5" />
                            </a>
                          ) : (
                            <p key={`${label}-${index}`} className="text-muted-foreground">{label}</p>
                          );
                        })}
                      </div>
                    ) : null}
                  </div>
                </div>
              );
            })}
            {ask.isPending ? (
              <div className="flex justify-start">
                <div className="rounded-2xl border bg-card px-4 py-3 text-sm text-muted-foreground">
                  <span className="inline-flex items-center gap-2">
                    <span className="h-2 w-2 animate-pulse rounded-full bg-[#DC2626]" />
                    Searching reviewed articles…
                  </span>
                </div>
              </div>
            ) : null}
          </div>

          <div className="border-t p-3">
            {error ? <Alert tone="red" className="mb-2">{error}</Alert> : null}
            <form
              onSubmit={(event) => {
                event.preventDefault();
                send(input);
              }}
              className="flex items-end gap-2"
            >
              <Textarea
                value={input}
                onChange={(event) => setInput(event.target.value)}
                placeholder="Ask about donation, requests, consent or appointments…"
                className="min-h-[52px] resize-none"
                maxLength={1000}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    send(input);
                  }
                }}
              />
              <Button type="submit" size="icon" disabled={!input.trim() || ask.isPending} aria-label="Send message">
                <Send className="h-4 w-4" />
              </Button>
            </form>
            <p className="mt-2 text-[10px] leading-relaxed text-muted-foreground">{disclaimer}</p>
          </div>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Try asking</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {suggestions.length ? (
                suggestions.map((suggestion) => (
                  <button
                    key={suggestion}
                    onClick={() => send(suggestion)}
                    className="rounded-full border bg-muted/30 px-3 py-1.5 text-left text-xs transition hover:bg-muted"
                  >
                    {suggestion}
                  </button>
                ))
              ) : (
                <p className="text-xs text-muted-foreground">Suggestions load with the reviewed articles.</p>
              )}
            </CardContent>
          </Card>

          <Card className="max-h-[320px] overflow-hidden">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-sm">
                <BookOpen className="h-4 w-4 text-[#DC2626]" /> Reviewed articles
              </CardTitle>
            </CardHeader>
            <CardContent className="max-h-[230px] space-y-2 overflow-y-auto">
              {faq.isLoading ? (
                <Skeleton className="h-24 w-full" />
              ) : faq.data?.articles.length ? (
                faq.data.articles.map((article) => (
                  <div key={article.id} className="rounded-xl border p-3">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-medium">{article.title}</p>
                      <Badge tone="slate">{titleCase(article.category)}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">{article.summary}</p>
                    {article.source_url ? (
                      <a href={article.source_url} target="_blank" rel="noreferrer" className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-[#DC2626] hover:underline">
                        {article.source_title || "Source"} <ExternalLink className="h-2.5 w-2.5" />
                      </a>
                    ) : null}
                  </div>
                ))
              ) : (
                <p className="text-xs text-muted-foreground">No reviewed articles are available in this language yet.</p>
              )}
            </CardContent>
          </Card>

          <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-100">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <p>
              The assistant cannot confirm eligibility, interpret test results or guarantee inventory. Contact the
              facility or a clinician for medical decisions.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
