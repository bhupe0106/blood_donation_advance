"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, MessageSquare } from "lucide-react";
import Link from "next/link";

import { EmptyPanel, QueryError } from "@/components/feedback";
import { StatusBadge } from "@/components/domain/status";
import { Badge, Card, CardContent, PageHeader, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import type { Conversation } from "@/lib/types";
import { timeAgo, unwrapList } from "@/lib/utils";

export default function MessagesPage() {
  const conversations = useQuery({
    queryKey: ["conversations"],
    queryFn: async () => {
      const data = await api.get<Conversation[]>("/messages/conversations/");
      return unwrapList(data);
    },
  });

  return (
    <div>
      <PageHeader
        eyebrow="Coordination"
        title="Messages"
        description="One private conversation per blood request. Patient identifiers and one-time codes must never be shared."
      />

      {conversations.isLoading ? (
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, index) => (
            <Skeleton key={index} className="h-20 w-full" />
          ))}
        </div>
      ) : conversations.isError ? (
        <QueryError error={conversations.error} retry={() => conversations.refetch()} />
      ) : conversations.data?.length ? (
        <Card>
          <CardContent className="divide-y p-0">
            {conversations.data.map((conversation) => (
              <Link
                key={conversation.id}
                href={`/messages/${conversation.id}`}
                className="flex items-center gap-4 px-5 py-4 transition hover:bg-muted/40"
              >
                <span className="rounded-xl bg-[#DC2626]/10 p-2.5 text-[#DC2626]">
                  <MessageSquare className="h-5 w-5" />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-semibold">{conversation.request_code}</p>
                    <StatusBadge status={conversation.request_status} />
                    {conversation.unread_count > 0 ? (
                      <Badge tone="red">{conversation.unread_count} unread</Badge>
                    ) : null}
                  </div>
                  <p className="mt-0.5 truncate text-xs text-muted-foreground">
                    {conversation.facility_name}
                    {conversation.last_message ? ` · ${conversation.last_message.sender}: ${conversation.last_message.body}` : " · No messages yet"}
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-2 text-xs text-muted-foreground">
                  {timeAgo(conversation.updated_at)}
                  <ArrowUpRight className="h-4 w-4" />
                </div>
              </Link>
            ))}
          </CardContent>
        </Card>
      ) : (
        <EmptyPanel
          icon={<MessageSquare className="h-5 w-5" />}
          title="No conversations yet"
          description="A conversation opens when you coordinate on a verified blood request."
        />
      )}
    </div>
  );
}
