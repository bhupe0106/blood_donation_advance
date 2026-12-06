"use client";

import { useEffect } from "react";

import { refreshSession, setAccessToken } from "@/lib/api";
import { useAuthStore } from "@/lib/store";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const status = useAuthStore((state) => state.status);
  const setStatus = useAuthStore((state) => state.setStatus);

  useEffect(() => {
    let cancelled = false;
    async function restore() {
      try {
        const user = await refreshSession();
        if (cancelled) return;
        if (user) {
          setAccessToken(useAuthStore.getState().accessToken);
          setStatus("authenticated");
        } else {
          setStatus("guest");
        }
      } catch {
        if (!cancelled) setStatus("guest");
      }
    }
    if (status === "loading") void restore();
    return () => {
      cancelled = true;
    };
  }, [setStatus, status]);

  return <>{children}</>;
}
