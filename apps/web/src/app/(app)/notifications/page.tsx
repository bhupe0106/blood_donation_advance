"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, BellRing, CheckCheck, CheckCircle2, Mail } from "lucide-react";
import { useState } from "react";

import { EmptyPanel, QueryError } from "@/components/feedback";
import { Alert, Badge, Button, Card, CardContent, PageHeader, Skeleton, Switch, Tabs } from "@/components/ui/primitives";
import { api, ApiError } from "@/lib/api";
import { useNotifications } from "@/lib/hooks";
import type { Notification } from "@/lib/types";
import { formatDateTime, titleCase } from "@/lib/utils";
import { useToast } from "@/providers/toast-provider";

const TYPES = [
  "emergency",
  "request.invitation",
  "request.verification_needed",
  "request.updated",
  "request.donor_response",
  "appointment.confirmed",
  "appointment.reminder",
  "appointment.cancelled",
  "inventory.low",
  "inventory.expiry",
  "security",
  "account",
] as const;

const CHANNELS = ["in_app", "email"] as const;

interface Preference {
  id: string;
  notification_type: string;
  channel: string;
  enabled: boolean;
}

export default function NotificationsPage() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [tab, setTab] = useState<"inbox" | "preferences">("inbox");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [error, setError] = useState("");
  const notifications = useNotifications(unreadOnly);

  const markRead = useMutation({
    mutationFn: (id: string) => api.post(`/notifications/${id}/read/`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  const markAll = useMutation({
    mutationFn: () => api.post<{ count: number }>("/notifications/read-all/"),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
      toast({ title: "Inbox cleared", description: `${data.count} notification(s) marked read.`, variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  const openNotification = (item: Notification) => {
    if (!item.is_read) markRead.mutate(item.id);
  };

  return (
    <div>
      <PageHeader
        eyebrow="Your account"
        title="Notifications"
        description="Emergency, invitation, appointment and security updates. Critical alerts cannot be silently disabled by the platform."
        actions={
          tab === "inbox" ? (
            <Button variant="outline" loading={markAll.isPending} onClick={() => markAll.mutate()}>
              <CheckCheck className="h-4 w-4" /> Mark all read
            </Button>
          ) : null
        }
      />

      <Tabs
        className="mb-4"
        value={tab}
        onChange={(value) => setTab(value as "inbox" | "preferences")}
        tabs={[
          { value: "inbox", label: "Inbox" },
          { value: "preferences", label: "Preferences" },
        ]}
      />

      {tab === "inbox" ? (
        <>
          {error ? <Alert tone="red" className="mb-3">{error}</Alert> : null}
          <div className="mb-3 flex items-center justify-between">
            <label className="flex cursor-pointer items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="h-4 w-4 rounded border-input"
                checked={unreadOnly}
                onChange={(event) => setUnreadOnly(event.target.checked)}
              />
              Unread only
            </label>
            {notifications.data ? <p className="text-xs text-muted-foreground">{notifications.data.count} notification(s)</p> : null}
          </div>

          {notifications.isLoading ? (
            <div className="space-y-3">
              {Array.from({ length: 5 }).map((_, index) => (
                <Skeleton key={index} className="h-20 w-full" />
              ))}
            </div>
          ) : notifications.isError ? (
            <QueryError error={notifications.error} retry={() => notifications.refetch()} />
          ) : notifications.data?.items.length ? (
            <Card>
              <CardContent className="divide-y p-0">
                {notifications.data.items.map((item) => (
                  <button
                    key={item.id}
                    onClick={() => openNotification(item)}
                    className={`flex w-full items-start gap-3 px-5 py-4 text-left transition hover:bg-muted/40 ${item.is_read ? "" : "bg-[#DC2626]/[0.03]"}`}
                  >
                    <span className={`mt-0.5 rounded-xl p-2 ${item.priority === "critical" ? "bg-red-100 text-red-600 dark:bg-red-950/50 dark:text-red-300" : "bg-muted text-muted-foreground"}`}>
                      {item.is_read ? <Bell className="h-4 w-4" /> : <BellRing className="h-4 w-4" />}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-medium">{item.title}</p>
                        <Badge tone={item.priority === "critical" ? "red" : item.priority === "high" ? "amber" : "slate"}>
                          {titleCase(item.priority)}
                        </Badge>
                        {!item.is_read ? <Badge tone="red">New</Badge> : null}
                      </div>
                      <p className="mt-1 text-sm text-muted-foreground">{item.body}</p>
                      <p className="mt-1 text-[11px] text-muted-foreground">
                        {titleCase(item.notification_type)} · {formatDateTime(item.created_at)}
                      </p>
                    </div>
                    {item.is_read ? <CheckCircle2 className="mt-1 h-4 w-4 shrink-0 text-emerald-500" /> : null}
                  </button>
                ))}
              </CardContent>
            </Card>
          ) : (
            <EmptyPanel
              icon={<Bell className="h-5 w-5" />}
              title={unreadOnly ? "No unread notifications" : "No notifications yet"}
              description="Updates about your requests, invitations, appointments and account security will appear here."
            />
          )}
        </>
      ) : (
        <PreferencesPanel />
      )}
    </div>
  );
}

function PreferencesPanel() {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const prefs = useQuery({
    queryKey: ["notifications", "preferences"],
    queryFn: () => api.get<Preference[]>("/notifications/preferences/"),
  });
  const [local, setLocal] = useState<Record<string, boolean>>({});
  const [error, setError] = useState("");

  const valueFor = (type: string, channel: string) => {
    const key = `${type}:${channel}`;
    if (key in local) return local[key];
    const existing = prefs.data?.find((item) => item.notification_type === type && item.channel === channel);
    return existing ? existing.enabled : true;
  };

  const save = useMutation({
    mutationFn: () => {
      const payload = TYPES.flatMap((type) =>
        CHANNELS.map((channel) => ({
          notification_type: type,
          channel,
          enabled: valueFor(type, channel),
        })),
      );
      return api.put<Preference[]>("/notifications/preferences/", payload);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications", "preferences"] });
      setLocal({});
      toast({ title: "Preferences saved", description: "Delivery channels were updated.", variant: "success" });
    },
    onError: (caught) => setError((caught as ApiError).message),
  });

  return (
    <Card>
      <CardContent className="space-y-4 p-5">
        <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 dark:border-amber-900/50 dark:bg-amber-950/40 dark:text-amber-100">
          <BellRing className="mt-0.5 h-4 w-4 shrink-0" />
          <p>
            Critical emergency and security notifications will still appear in-app even if email is disabled. Email
            delivery depends on the deployment's mail provider.
          </p>
        </div>
        {error ? <Alert tone="red">{error}</Alert> : null}
        {prefs.isLoading ? (
          <Skeleton className="h-72 w-full" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[560px] text-sm">
              <thead>
                <tr className="border-b text-left text-xs uppercase tracking-wide text-muted-foreground">
                  <th className="py-2 pr-3 font-medium">Notification type</th>
                  <th className="px-3 py-2 text-center font-medium">
                    <span className="inline-flex items-center gap-1"><Bell className="h-3.5 w-3.5" /> In-app</span>
                  </th>
                  <th className="px-3 py-2 text-center font-medium">
                    <span className="inline-flex items-center gap-1"><Mail className="h-3.5 w-3.5" /> Email</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {TYPES.map((type) => (
                  <tr key={type} className="border-b last:border-0">
                    <td className="py-2.5 pr-3">{titleCase(type)}</td>
                    {CHANNELS.map((channel) => {
                      const key = `${type}:${channel}`;
                      return (
                        <td key={channel} className="px-3 py-2.5 text-center">
                          <Switch
                            checked={valueFor(type, channel)}
                            onCheckedChange={(checked) => setLocal((current) => ({ ...current, [key]: checked }))}
                            label={`${titleCase(type)} via ${channel}`}
                          />
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <Button loading={save.isPending} onClick={() => save.mutate()}>Save preferences</Button>
      </CardContent>
    </Card>
  );
}
