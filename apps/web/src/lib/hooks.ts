"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { api, type ApiError } from "@/lib/api";
import { useAuthStore, useCurrentUser } from "@/lib/store";
import type { DonorProfile, Facility, Notification, PublicStats } from "@/lib/types";
import { unwrapList } from "@/lib/utils";

export function useDebounce<T>(value: T, delay = 300): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delay);
    return () => window.clearTimeout(timer);
  }, [delay, value]);
  return debounced;
}

export function usePublicFacilities(params?: { search?: string; city?: string; type?: string; page?: number }) {
  const query = new URLSearchParams({ page_size: "100" });
  if (params?.search) query.set("search", params.search);
  if (params?.city) query.set("city", params.city);
  if (params?.type) query.set("type", params.type);
  if (params?.page) query.set("page", String(params.page));
  return useQuery({
    queryKey: ["facilities", "public", params],
    queryFn: async () => {
      const data = await api.get<{ results: Facility[]; count: number }>(`/facilities/?${query}`);
      return { items: unwrapList(data), count: data.count ?? 0, raw: data };
    },
  });
}

export function useMyFacilities() {
  return useQuery({
    queryKey: ["facilities", "mine"],
    queryFn: () => api.get<Facility[]>("/facilities/mine/"),
  });
}

export function usePublicStats() {
  return useQuery({
    queryKey: ["analytics", "public"],
    queryFn: () => api.get<PublicStats>("/analytics/public/"),
    staleTime: 60_000,
  });
}

export function useDonorProfile(enabled = true) {
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: ["donor", "me"],
    queryFn: async () => {
      try {
        return await api.get<DonorProfile>("/donors/me/");
      } catch (error) {
        if ((error as ApiError).status === 404) {
          queryClient.setQueryData(["donor", "me"], null);
          return null;
        }
        throw error;
      }
    },
    enabled,
    retry: false,
  });
}

export function useUnreadCount(enabled = true) {
  return useQuery({
    queryKey: ["notifications", "unread-count"],
    queryFn: () => api.get<{ unread: number; critical_unread: number }>("/notifications/unread-count/"),
    enabled,
    refetchInterval: 60_000,
  });
}

export function useNotifications(unreadOnly = false) {
  return useQuery({
    queryKey: ["notifications", "list", unreadOnly],
    queryFn: async () => {
      const data = await api.get<{ results: Notification[]; count: number }>(
        `/notifications/?page_size=50${unreadOnly ? "&unread=true" : ""}`,
      );
      return { items: unwrapList(data), count: data.count ?? 0 };
    },
  });
}

export function useLogout() {
  const router = useRouter();
  const clear = useAuthStore((state) => state.clear);
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      try {
        await api.post("/auth/logout/");
      } catch {
        // Local sign-out must still work if the API is unreachable.
      }
    },
    onSettled: () => {
      clear();
      queryClient.clear();
      router.replace("/login");
    },
  });
}

export function useCurrentRoleLabel() {
  const user = useCurrentUser();
  return user?.roles?.[0] ?? "guest";
}

export function useIsAuthenticated() {
  const status = useAuthStore((state) => state.status);
  return status === "authenticated";
}
