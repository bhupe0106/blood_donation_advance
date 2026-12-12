"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  BookOpen,
  Bot,
  ExternalLink,
  Send,
  ShieldAlert,
  Sparkles,
  UserRound,
  Copy,
  Check,
  Plus,
} from "lucide-react";

import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  PageHeader,
  Select,
  Skeleton,
  Textarea,
} from "@/components/ui/primitives";

import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/lib/store";
import type { FAQ } from "@/lib/types";
import { titleCase } from "@/lib/utils";

interface ChatSource {
  title?: string;
  source_title?: string;
  url?: string;
  source_url?: string;
}

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: ChatSource[] | null;
  escalation?: boolean | null;
}

interface AskResponse {
  session_id: string;
  message: {
    id: string;
    content: string;
    sources: ChatSource[];
    escalation: boolean;
    created_at: string;
  };
  suggestions: string[];
  disclaimer: string;
}

const LANGUAGES = [
  { value: "en", label: "English" },
  { value: "ta", label: "தமிழ் (Tamil)" },
];

const WELCOME = `
### Welcome to LifeLink AI

I'm your blood donation assistant.

I can help you with:

- Blood donor registration
- Donation appointments
- Blood request tracking
- Consent and privacy settings
- Blood donation camps
- General donation information

**How can I help you today?**

> I provide educational information using reviewed articles. Medical decisions must be made by qualified healthcare professionals.
`;

const DEFAULT_DISCLAIMER =
  "Educational information only. Not medical advice. Final decisions belong to qualified clinicians.";

function safeLink(url?: string): string | undefined {
  if (!url) return undefined;

  const value = url.trim();

  if (!value || /[\u0000-\u001F\u007F\\]/.test(value)) {
    return undefined;
  }

  if (value.startsWith("/") && !value.startsWith("//")) {
    return value;
  }

  if (/^https?:\/\//i.test(value)) {
    try {
      const parsed = new URL(value);

      if (
        (parsed.protocol === "https:" ||
          parsed.protocol === "http:") &&
        !parsed.username &&
        !parsed.password
      ) {
        return parsed.href;
      }
    } catch {
      return undefined;
    }
  }

  return undefined;
}

function MarkdownMessage({ content }: { content: string }) {
  return (
    <div className="min-w-0 max-w-full break-words text-sm leading-7">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        disallowedElements={["img"]}
        components={{
          h1: ({ children }) => (
            <h2 className="mb-3 mt-5 text-xl font-bold tracking-tight first:mt-0">
              {children}
            </h2>
          ),

          h2: ({ children }) => (
            <h3 className="mb-3 mt-5 text-lg font-bold tracking-tight first:mt-0">
              {children}
            </h3>
          ),

          h3: ({ children }) => (
            <h4 className="mb-2 mt-4 text-base font-semibold first:mt-0">
              {children}
            </h4>
          ),

          h4: ({ children }) => (
            <h5 className="mb-2 mt-3 text-sm font-semibold">
              {children}
            </h5>
          ),

          p: ({ children }) => (
            <p className="my-2 whitespace-pre-wrap leading-7 first:mt-0 last:mb-0">
              {children}
            </p>
          ),

          strong: ({ children }) => (
            <strong className="font-bold">
              {children}
            </strong>
          ),

          em: ({ children }) => (
            <em className="italic">{children}</em>
          ),

          ul: ({ children }) => (
            <ul className="my-3 list-disc space-y-2 pl-5 marker:text-red-500">
              {children}
            </ul>
          ),

          ol: ({ children, start }) => (
            <ol
              start={start}
              className="my-3 list-decimal space-y-2 pl-5 marker:font-semibold marker:text-red-500"
            >
              {children}
            </ol>
          ),

          li: ({ children }) => (
            <li className="pl-1 leading-7">
              {children}
            </li>
          ),

          blockquote: ({ children }) => (
            <blockquote className="my-4 rounded-r-xl border-l-4 border-amber-500 bg-amber-50 px-4 py-2 text-sm text-amber-900 dark:bg-amber-950/30 dark:text-amber-100">
              {children}
            </blockquote>
          ),

          table: ({ children }) => (
            <div className="my-4 max-w-full overflow-x-auto rounded-xl border">
              <table className="w-full min-w-[320px] border-collapse text-left text-sm">
                {children}
              </table>
            </div>
          ),

          thead: ({ children }) => (
            <thead className="bg-slate-100 dark:bg-slate-800">
              {children}
            </thead>
          ),

          tbody: ({ children }) => (
            <tbody className="divide-y">
              {children}
            </tbody>
          ),

          tr: ({ children }) => (
            <tr className="transition-colors hover:bg-muted/50">
              {children}
            </tr>
          ),

          th: ({ children }) => (
            <th className="whitespace-nowrap border-b px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide">
              {children}
            </th>
          ),

          td: ({ children }) => (
            <td className="px-4 py-3 align-top text-sm leading-6">
              {children}
            </td>
          ),

          pre: ({ children }) => (
            <pre className="my-4 max-w-full overflow-x-auto rounded-xl bg-slate-950 p-4 font-mono text-xs leading-6 text-slate-100">
              {children}
            </pre>
          ),

          code: ({ children, className }) => (
            <code
              className={`${className ?? ""} rounded bg-muted px-1.5 py-0.5 font-mono text-xs [pre_&]:bg-transparent [pre_&]:p-0`}
            >
              {children}
            </code>
          ),

          hr: () => (
            <hr className="my-5 border-t" />
          ),

          a: ({ href, children }) => {
            const url = safeLink(href);

            if (!url) {
              return <span>{children}</span>;
            }

            return (
              <a
                href={url}
                target="_blank"
                rel="noopener noreferrer"
                className="break-all font-medium text-red-600 underline underline-offset-4 hover:text-red-700 dark:text-red-400"
              >
                {children}
              </a>
            );
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}

export default function AssistantPage() {
  const user = useAuthStore((state) => state.user);

  const [language, setLanguage] = useState<"en" | "ta">(
    user?.preferred_language === "ta" ? "ta" : "en"
  );

  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      content: WELCOME,
    },
  ]);

  const [input, setInput] = useState("");

  const [sessionId, setSessionId] = useState<string | null>(
    null
  );

  const [suggestions, setSuggestions] = useState<string[]>(
    []
  );

  const [error, setError] = useState("");

  const [disclaimer, setDisclaimer] = useState(
    DEFAULT_DISCLAIMER
  );

  const [copiedId, setCopiedId] = useState<string | null>(
    null
  );

  const scrollRef = useRef<HTMLDivElement>(null);

  const copyTimerRef = useRef<
    ReturnType<typeof setTimeout> | null
  >(null);

  // Load reviewed articles and suggestions

  const faq = useQuery({
    queryKey: ["assistant", "faq", language],

    queryFn: () =>
      api.get<{
        language: string;
        articles: FAQ[];
        suggestions: string[];
      }>(`/assistant/faq/?language=${language}`),
  });

  useEffect(() => {
    if (faq.data?.suggestions) {
      setSuggestions(faq.data.suggestions);
    }
  }, [faq.data]);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) {
        clearTimeout(copyTimerRef.current);
      }
    };
  }, []);

  // Send question to Django backend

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

      setDisclaimer(
        data.disclaimer || DEFAULT_DISCLAIMER
      );

      setError("");
    },

    onError: (caught, submittedMessage) => {
      setError(
        (caught as ApiError).message ||
          "Unable to generate a response. Please try again."
      );

      setMessages((current) => current.slice(0, -1));

      setInput((current) => current || submittedMessage);
    },
  });

  // Automatically scroll to latest response

  useEffect(() => {
    const container = scrollRef.current;

    if (!container) return;

    container.scrollTo({
      top: container.scrollHeight,
      behavior: window.matchMedia(
        "(prefers-reduced-motion: reduce)"
      ).matches
        ? "auto"
        : "smooth",
    });
  }, [messages, ask.isPending]);

  // Send message

  function send(text: string) {
    const message = text.trim();

    if (!message || ask.isPending) return;

    if (message.length > 1000) {
      setError("Message cannot exceed 1000 characters.");
      return;
    }

    setError("");

    setMessages((current) => [
      ...current,
      {
        id: `local-${Date.now()}`,
        role: "user",
        content: message,
      },
    ]);

    setInput("");

    ask.mutate(message);
  }

  // Start a new conversation

  function resetChat() {
    if (ask.isPending) return;

    setMessages([
      {
        id: "welcome",
        role: "assistant",
        content: WELCOME,
      },
    ]);

    setSessionId(null);
    setInput("");
    setError("");
    setCopiedId(null);
    setDisclaimer(DEFAULT_DISCLAIMER);

    setSuggestions(faq.data?.suggestions ?? []);
  }

  // Copy AI response

  async function copyMessage(
    content: string,
    id: string
  ) {
    try {
      await navigator.clipboard.writeText(content);

      setCopiedId(id);

      if (copyTimerRef.current) {
        clearTimeout(copyTimerRef.current);
      }

      copyTimerRef.current = setTimeout(() => {
        setCopiedId(null);
      }, 2000);
    } catch {
      setError(
        "Unable to copy the response. Please check clipboard permissions."
      );
    }
  }

  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Reviewed knowledge"
        title="LifeLink AI Assistant"
        description="Ask questions about blood donation, appointments, requests and platform features."
        actions={
          <Select
            value={language}
            disabled={ask.isPending}
            onChange={(event) => {
              setLanguage(
                event.target.value as "en" | "ta"
              );

              setSuggestions([]);
            }}
            aria-label="Assistant language"
            className="w-40"
          >
            {LANGUAGES.map((item) => (
              <option
                key={item.value}
                value={item.value}
              >
                {item.label}
              </option>
            ))}
          </Select>
        }
      />

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,0.6fr)]">
        {/* Chat container */}

        <Card className="flex h-[700px] min-w-0 flex-col overflow-hidden">
          {/* Chat header */}

          <div className="flex items-center gap-3 border-b bg-navy px-5 py-4 text-white">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/10">
              <Bot className="h-5 w-5" />
            </div>

            <div className="min-w-0">
              <p className="text-sm font-semibold">
                LifeLink AI
              </p>

              <div className="mt-1 flex items-center gap-1.5">
                <BookOpen className="h-3 w-3 text-white/70" />

                <span className="text-[11px] text-white/70">
                  Reviewed knowledge
                </span>
              </div>
            </div>

            <button
              type="button"
              onClick={resetChat}
              disabled={ask.isPending}
              className="ml-auto flex items-center gap-1.5 rounded-lg border border-white/20 px-3 py-2 text-xs font-medium text-white transition hover:bg-white/10 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Plus className="h-4 w-4" />
              New chat
            </button>
          </div>

          {/* Chat messages */}

          <div
            ref={scrollRef}
            role="log"
            aria-label="Chat messages"
            aria-live="polite"
            className="min-h-0 flex-1 space-y-6 overflow-y-auto overflow-x-hidden bg-muted/10 p-3 sm:p-5"
          >
            {messages.map((message) => {
              const mine = message.role === "user";

              return (
                <div
                  key={message.id}
                  className={
                    mine
                      ? "flex justify-end"
                      : "flex justify-start"
                  }
                >
                  <div
                    className={`min-w-0 max-w-[96%] rounded-2xl px-4 py-3 text-sm shadow-sm sm:max-w-[90%] ${
                      mine
                        ? "rounded-br-md bg-[#DC2626] text-white"
                        : "rounded-bl-md border bg-card"
                    }`}
                  >
                    {/* Message header */}

                    <div className="mb-2 flex items-center gap-2">
                      {mine ? (
                        <UserRound className="h-3.5 w-3.5" />
                      ) : (
                        <Sparkles className="h-4 w-4 text-red-500" />
                      )}

                      <span
                        className={`text-[11px] font-semibold uppercase tracking-wider ${
                          mine
                            ? "text-white/80"
                            : "text-muted-foreground"
                        }`}
                      >
                        {mine
                          ? "You"
                          : "LifeLink AI Assistant"}
                      </span>
                    </div>

                    {/* Message content */}

                    {mine ? (
                      <p className="whitespace-pre-wrap break-words leading-7">
                        {message.content}
                      </p>
                    ) : (
                      <MarkdownMessage
                        content={message.content}
                      />
                    )}

                    {/* Medical escalation */}

                    {message.escalation ? (
                      <div className="mt-4 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-100">
                        <p className="flex items-center gap-2 font-semibold">
                          <ShieldAlert className="h-4 w-4 shrink-0" />
                          Speak to a professional
                        </p>

                        <p className="mt-2 leading-6">
                          This question needs a clinician
                          or the facility directly. In an
                          emergency call local emergency
                          services.
                        </p>
                      </div>
                    ) : null}

                    {/* Reviewed sources */}

                    {message.sources?.length ? (
                      <div className="mt-4 space-y-2 border-t pt-3">
                        <p className="flex items-center gap-1.5 text-xs font-semibold text-muted-foreground">
                          <BookOpen className="h-3.5 w-3.5" />
                          Sources
                        </p>

                        {message.sources
                          .slice(0, 4)
                          .map((source, index) => {
                            const url = safeLink(
                              source.url ??
                                source.source_url
                            );

                            const label =
                              source.title ??
                              source.source_title ??
                              `Source ${index + 1}`;

                            return url ? (
                              <a
                                key={`${label}-${index}`}
                                href={url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="flex items-center gap-1.5 break-words text-xs font-medium text-red-600 hover:underline dark:text-red-400"
                              >
                                {index + 1}. {label}

                                <ExternalLink className="h-3 w-3 shrink-0" />
                              </a>
                            ) : (
                              <p
                                key={`${label}-${index}`}
                                className="text-xs text-muted-foreground"
                              >
                                {index + 1}. {label}
                              </p>
                            );
                          })}
                      </div>
                    ) : null}

                    {/* Copy response button */}

                    {!mine &&
                    message.id !== "welcome" ? (
                      <div className="mt-3 flex items-center border-t pt-2">
                        <button
                          type="button"
                          onClick={() =>
                            copyMessage(
                              message.content,
                              message.id
                            )
                          }
                          className="flex items-center gap-1.5 rounded-md px-2 py-1 text-xs text-muted-foreground transition hover:bg-muted hover:text-foreground"
                        >
                          {copiedId === message.id ? (
                            <>
                              <Check className="h-3.5 w-3.5 text-green-500" />
                              Copied
                            </>
                          ) : (
                            <>
                              <Copy className="h-3.5 w-3.5" />
                              Copy response
                            </>
                          )}
                        </button>
                      </div>
                    ) : null}
                  </div>
                </div>
              );
            })}

            {/* AI loading animation */}

            {ask.isPending ? (
              <div className="flex justify-start">
                <div className="flex items-center gap-3 rounded-2xl rounded-bl-md border bg-card px-5 py-4 shadow-sm">
                  <Bot className="h-5 w-5 text-red-500" />

                  <div className="flex items-center gap-1">
                    <span className="h-2 w-2 animate-bounce rounded-full bg-red-500 [animation-delay:-0.3s] motion-reduce:animate-none" />

                    <span className="h-2 w-2 animate-bounce rounded-full bg-red-500 [animation-delay:-0.15s] motion-reduce:animate-none" />

                    <span className="h-2 w-2 animate-bounce rounded-full bg-red-500 motion-reduce:animate-none" />
                  </div>

                  <span className="text-xs text-muted-foreground">
                    Generating response...
                  </span>
                </div>
              </div>
            ) : null}
          </div>

          {/* Message input */}

          <div className="border-t bg-card p-4">
            {error ? (
              <Alert tone="red" className="mb-3">
                {error}
              </Alert>
            ) : null}

            <form
              onSubmit={(event) => {
                event.preventDefault();
                send(input);
              }}
              className="flex items-end gap-3"
            >
              <div className="min-w-0 flex-1">
                <Textarea
                  value={input}
                  onChange={(event) =>
                    setInput(event.target.value)
                  }
                  placeholder={
                    language === "ta"
                      ? "உங்கள் கேள்வியைக் கேளுங்கள்..."
                      : "Ask LifeLink AI anything about blood donation..."
                  }
                  aria-label="Enter your message"
                  className="min-h-[56px] resize-none rounded-xl text-sm"
                  maxLength={1000}
                  onKeyDown={(event) => {
                    if (
                      event.key === "Enter" &&
                      !event.shiftKey &&
                      !event.nativeEvent.isComposing
                    ) {
                      event.preventDefault();
                      send(input);
                    }
                  }}
                />
              </div>

              <Button
                type="submit"
                size="icon"
                disabled={!input.trim() || ask.isPending}
                aria-label="Send message"
                className="h-12 w-12 shrink-0 rounded-xl bg-red-600 text-white hover:bg-red-700"
              >
                <Send className="h-5 w-5" />
              </Button>
            </form>

            <div className="mt-2 flex items-center justify-between gap-2">
              <span className="text-[10px] text-muted-foreground">
                Enter to send · Shift + Enter for new line
              </span>

              <span className="text-[10px] text-muted-foreground">
                {input.length}/1000
              </span>
            </div>

            <p className="mt-2 text-[10px] leading-relaxed text-muted-foreground">
              {disclaimer}
            </p>
          </div>
        </Card>

        {/* Right sidebar */}

        <div className="min-w-0 space-y-4">
          {/* Suggested questions */}

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-sm">
                <Sparkles className="h-4 w-4 text-red-500" />
                Try asking
              </CardTitle>
            </CardHeader>

            <CardContent className="flex flex-col gap-2">
              {suggestions.length ? (
                suggestions.map((suggestion, index) => (
                  <button
                    type="button"
                    key={`${suggestion}-${index}`}
                    onClick={() => send(suggestion)}
                    disabled={ask.isPending}
                    className="rounded-xl border bg-muted/20 px-4 py-3 text-left text-sm leading-6 transition hover:border-red-300 hover:bg-red-50 hover:text-red-700 disabled:cursor-not-allowed disabled:opacity-50 dark:hover:bg-red-950/30 dark:hover:text-red-300"
                  >
                    {suggestion}
                  </button>
                ))
              ) : faq.isLoading ? (
                <>
                  <Skeleton className="h-12 w-full" />
                  <Skeleton className="h-12 w-full" />
                  <Skeleton className="h-12 w-full" />
                </>
              ) : (
                <p className="text-xs text-muted-foreground">
                  Suggestions load with the reviewed
                  articles.
                </p>
              )}
            </CardContent>
          </Card>

          {/* Knowledge base */}

          <Card className="overflow-hidden">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-sm">
                <BookOpen className="h-4 w-4 text-red-500" />
                Reviewed articles
              </CardTitle>
            </CardHeader>

            <CardContent className="max-h-[300px] space-y-3 overflow-y-auto">
              {faq.isLoading ? (
                <Skeleton className="h-24 w-full" />
              ) : faq.isError ? (
                <p className="text-xs text-red-500">
                  Unable to load reviewed articles.
                </p>
              ) : faq.data?.articles.length ? (
                faq.data.articles.map((article) => {
                  const articleUrl = safeLink(
                    article.source_url ?? undefined
                  );

                  return (
                    <div
                      key={article.id}
                      className="rounded-xl border p-3 transition hover:bg-muted/30"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-sm font-semibold">
                          {article.title}
                        </p>

                        <Badge tone="slate">
                          {titleCase(article.category)}
                        </Badge>
                      </div>

                      <p className="mt-2 text-xs leading-5 text-muted-foreground">
                        {article.summary}
                      </p>

                      {articleUrl ? (
                        <a
                          href={articleUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:underline dark:text-red-400"
                        >
                          {article.source_title ||
                            "View source"}

                          <ExternalLink className="h-3 w-3" />
                        </a>
                      ) : null}
                    </div>
                  );
                })
              ) : (
                <p className="text-xs text-muted-foreground">
                  No reviewed articles are available in
                  this language yet.
                </p>
              )}
            </CardContent>
          </Card>

          {/* Privacy reminder */}

          <div className="flex items-start gap-3 rounded-xl border border-blue-200 bg-blue-50 p-4 text-xs text-blue-900 dark:border-blue-900/50 dark:bg-blue-950/30 dark:text-blue-100">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />

            <div>
              <p className="font-semibold">
                Protect your privacy
              </p>

              <p className="mt-1 leading-5">
                Avoid sharing phone numbers, passwords,
                medical reports or identifiable patient
                information in this chat.
              </p>
            </div>
          </div>

          {/* Medical safety warning */}

          <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-100">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />

            <div>
              <p className="font-semibold">
                Medical safety
              </p>

              <p className="mt-1 leading-5">
                The assistant cannot confirm eligibility,
                interpret test results or guarantee blood
                inventory. Contact the facility or a
                clinician for medical decisions.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
