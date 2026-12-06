"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, MessageSquare, Send, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { QueryError } from "@/components/feedback";
import { StatusBadge } from "@/components/domain/status";
import { Alert, Button, Card, Input, PageHeader, Skeleton } from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/lib/store";
import type { Conversation, Message } from "@/lib/types";
import { formatDateTime, initials } from "@/lib/utils";
import { useWebSocket } from "@/lib/ws";

interface ThreadResponse {
  conversation: Conversation;
  messages: Message[];
}

export default function ConversationPage() {
  const params = useParams<{ id: string }>();
  const queryClient = useQueryClient();
  const user = useAuthStore((state) => state.user);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);

  const thread = useQuery({
    queryKey: ["conversation", params.id],
    queryFn: () => api.get<ThreadResponse>(`/messages/conversations/${params.id}/messages/`),
  });

  const { status: socketStatus } = useWebSocket(`/conversations/${params.id}/`, (payload) => {
    const event = payload as { type?: string; payload?: Message };
    if (event.type === "message.created" && event.payload) {
      queryClient.setQueryData<ThreadResponse>(["conversation", params.id], (current) => {
        if (!current) return current;
        if (current.messages.some((message) => message.id === event.payload?.id)) return current;
        return { ...current, messages: [...current.messages, event.payload as Message] };
      });
      void api.post(`/messages/conversations/${params.id}/read/`).catch(() => undefined);
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
    }
  });

  useEffect(() => {
    if (!thread.data) return;
    void api.post(`/messages/conversations/${params.id}/read/`).then(() => {
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
    }).catch(() => undefined);
  }, [params.id, queryClient, thread.data]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [thread.data?.messages.length]);

  const send = useMutation({
    mutationFn: (body: string) => api.post<Message>(`/messages/conversations/${params.id}/messages/`, { body }),
    onSuccess: (message) => {
      setDraft("");
      setError("");
      queryClient.setQueryData<ThreadResponse>(["conversation", params.id], (current) =>
        current && !current.messages.some((item) => item.id === message.id)
          ? { ...current, messages: [...current.messages, message] }
          : current,
      );
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  if (thread.isLoading) return <Skeleton className="h-[560px] w-full" />;
  if (thread.isError || !thread.data) {
    return (
      <div className="space-y-4">
        <Link href="/messages" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-4 w-4" /> Back to messages
        </Link>
        <QueryError error={thread.error} retry={() => thread.refetch()} />
      </div>
    );
  }

  const conversation = thread.data.conversation;

  return (
    <div className="space-y-4">
      <Link href="/messages" className="inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> Back to messages
      </Link>

      <PageHeader
        eyebrow={conversation.facility_name}
        title={`Request ${conversation.request_code}`}
        description="Private coordination thread for this request. Do not share patient identifiers or one-time codes."
        actions={
          <div className="flex items-center gap-2">
            <StatusBadge status={conversation.request_status} />
            <span className="inline-flex items-center gap-1 text-[11px] text-muted-foreground">
              <span className={`h-2 w-2 rounded-full ${socketStatus === "open" ? "bg-[#16A34A]" : "bg-slate-400"}`} />
              {socketStatus === "open" ? "Live" : "Reconnecting"}
            </span>
          </div>
        }
      />

      <Card className="flex h-[600px] flex-col overflow-hidden">
        <div className="flex items-center gap-2 border-b bg-muted/30 px-4 py-3">
          <MessageSquare className="h-4 w-4 text-[#DC2626]" />
          <p className="text-sm font-medium">Conversation</p>
          <span className="ml-auto inline-flex items-center gap-1 text-[11px] text-muted-foreground">
            <ShieldCheck className="h-3.5 w-3.5" /> Access checked per participant
          </span>
        </div>

        <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto p-4">
          {thread.data.messages.length ? (
            thread.data.messages.map((message) => {
              const mine = message.sender.id === user?.id;
              return (
                <div key={message.id} className={mine ? "flex justify-end gap-2" : "flex justify-start gap-2"}>
                  {!mine ? (
                    <span className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-muted text-[10px] font-bold">
                      {initials(message.sender.full_name)}
                    </span>
                  ) : null}
                  <div className={`max-w-[80%] rounded-2xl px-3.5 py-2.5 text-sm ${mine ? "bg-[#DC2626] text-white" : "border bg-card"}`}>
                    {!mine ? <p className="mb-1 text-[11px] font-semibold opacity-80">{message.sender.full_name}</p> : null}
                    <p className="whitespace-pre-wrap leading-relaxed">{message.body}</p>
                    <p className={`mt-1 text-[10px] ${mine ? "text-white/70" : "text-muted-foreground"}`}>
                      {formatDateTime(message.created_at)}
                    </p>
                  </div>
                </div>
              );
            })
          ) : (
            <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
              No messages yet. Say hello and confirm coordination details.
            </div>
          )}
        </div>

        <div className="border-t p-3">
          {error ? <Alert tone="red" className="mb-2">{error}</Alert> : null}
          <form
            className="flex items-center gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              if (draft.trim()) send.mutate(draft.trim());
            }}
          >
            <Input
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Write a message…"
              maxLength={2000}
              aria-label="Message"
            />
            <Button type="submit" size="icon" loading={send.isPending} disabled={!draft.trim()} aria-label="Send message">
              <Send className="h-4 w-4" />
            </Button>
          </form>
          <p className="mt-2 text-[10px] text-muted-foreground">
            Messages may be reviewed for abuse and safety. Never share OTPs, passwords or patient identifiers.
          </p>
        </div>
      </Card>
    </div>
  );
}
