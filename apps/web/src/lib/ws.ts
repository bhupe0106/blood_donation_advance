"use client";

import { useEffect, useRef, useState } from "react";

import { getAccessToken } from "@/lib/api";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL?.replace(/\/$/, "") ?? "ws://localhost:8000/ws";

export function useWebSocket(path: string | null, onMessage?: (payload: unknown) => void) {
  const [status, setStatus] = useState<"idle" | "connecting" | "open" | "closed">("idle");
  const socketRef = useRef<WebSocket | null>(null);
  const onMessageRef = useRef(onMessage);
  onMessageRef.current = onMessage;

  useEffect(() => {
    if (!path) return;
    const token = getAccessToken();
    if (!token) return;

    let closed = false;
    let retry = 0;
    let timer: number | undefined;

    const connect = () => {
      if (closed) return;
      setStatus("connecting");
      const separator = path.includes("?") ? "&" : "?";
      const socket = new WebSocket(`${WS_URL}${path}${separator}token=${encodeURIComponent(token)}`);
      socketRef.current = socket;

      socket.onopen = () => {
        retry = 0;
        setStatus("open");
      };
      socket.onmessage = (event) => {
        try {
          onMessageRef.current?.(JSON.parse(event.data));
        } catch {
          onMessageRef.current?.(event.data);
        }
      };
      socket.onclose = () => {
        setStatus("closed");
        if (closed) return;
        retry = Math.min(retry + 1, 5);
        timer = window.setTimeout(connect, 1000 * 2 ** retry);
      };
      socket.onerror = () => socket.close();
    };

    connect();

    return () => {
      closed = true;
      if (timer) window.clearTimeout(timer);
      socketRef.current?.close();
    };
  }, [path]);

  return { status, socket: socketRef.current };
}
