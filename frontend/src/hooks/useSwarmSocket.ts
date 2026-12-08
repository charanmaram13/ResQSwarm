import { useEffect, useRef, useState } from "react";

interface SocketOptions {
  onEvent: (type: string, payload: unknown) => void;
}

export function useSwarmSocket({ onEvent }: SocketOptions) {
  const [connected, setConnected] = useState(false);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let pingTimer: number | null = null;
    let unmounted = false;

    const getWsUrl = () => {
      const configuredWs = import.meta.env.VITE_WS_BASE_URL?.trim();
      if (configuredWs) {
        return `${configuredWs.replace(/\/+$/, "")}/api/ws`;
      }
      const configuredApi =
        import.meta.env.VITE_API_BASE_URL?.trim() ||
        (import.meta.env.PROD ? "https://resqswarm.onrender.com" : "");
      if (configuredApi) {
        const wsBase = configuredApi
          .replace(/\/+$/, "")
          .replace(/^https:\/\//i, "wss://")
          .replace(/^http:\/\//i, "ws://");
        return `${wsBase}/api/ws`;
      }
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      return `${proto}//${window.location.host}/api/ws`;
    };

    const connect = () => {
      if (unmounted) return;
      try {
        ws = new WebSocket(getWsUrl());
        ws.onopen = () => {
          setConnected(true);
          pingTimer = window.setInterval(() => {
            if (ws?.readyState === WebSocket.OPEN) {
              ws.send("ping");
            }
          }, 25000);
        };
        ws.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data);
            if (msg?.type) {
              onEventRef.current(msg.type, msg.payload);
            }
          } catch {
            // ignore non-JSON frame
          }
        };
        ws.onclose = () => {
          setConnected(false);
          if (pingTimer) window.clearInterval(pingTimer);
          if (!unmounted) {
            reconnectTimer = window.setTimeout(connect, 2500);
          }
        };
        ws.onerror = () => {
          ws?.close();
        };
      } catch {
        if (!unmounted) {
          reconnectTimer = window.setTimeout(connect, 3000);
        }
      }
    };

    connect();

    return () => {
      unmounted = true;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      if (pingTimer) window.clearInterval(pingTimer);
      ws?.close();
    };
  }, []);

  return { connected };
}
