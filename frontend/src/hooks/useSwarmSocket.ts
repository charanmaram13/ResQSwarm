import { useEffect, useRef, useState } from "react";

interface SocketOptions {
  onEvent: (type: string, payload: unknown) => void;
  token?: string | null;
}

export function useSwarmSocket({ onEvent, token }: SocketOptions) {
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let pingTimer: number | null = null;
    let unmounted = false;
    let attempt = 0;

    const clearTimers = () => {
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
      if (pingTimer !== null) {
        window.clearInterval(pingTimer);
        pingTimer = null;
      }
    };

    const detachHandlers = (socket: WebSocket) => {
      socket.onopen = null;
      socket.onmessage = null;
      socket.onclose = null;
      socket.onerror = null;
    };

    const getWsUrl = () => {
      const configuredWs = import.meta.env.VITE_WS_BASE_URL?.trim();
      let basePath: string;
      if (configuredWs) {
        basePath = `${configuredWs.replace(/\/+$/, "")}/api/ws`;
      } else {
        const configuredApi =
          import.meta.env.VITE_API_BASE_URL?.trim() ||
          (import.meta.env.PROD ? "https://resqswarm.onrender.com" : "");
        if (configuredApi) {
          const wsBase = configuredApi
            .replace(/\/+$/, "")
            .replace(/^https:\/\//i, "wss://")
            .replace(/^http:\/\//i, "ws://");
          basePath = `${wsBase}/api/ws`;
        } else {
          const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
          basePath = `${proto}//${window.location.host}/api/ws`;
        }
      }
      return token ? `${basePath}?token=${encodeURIComponent(token)}` : basePath;
    };

    const scheduleReconnect = () => {
      if (unmounted || reconnectTimer !== null) return;
      const delay = Math.min(10000, 2500 * Math.pow(1.5, Math.min(attempt, 4)));
      attempt += 1;
      reconnectTimer = window.setTimeout(() => {
        reconnectTimer = null;
        connect();
      }, delay);
    };

    const connect = () => {
      if (unmounted) return;
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
      if (
        ws &&
        (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)
      ) {
        return;
      }
      try {
        const socket = new WebSocket(getWsUrl());
        ws = socket;
        socket.onopen = () => {
          if (unmounted) {
            detachHandlers(socket);
            socket.close();
            return;
          }
          attempt = 0;
          setConnected(true);
          setError(null);
          if (pingTimer !== null) {
            window.clearInterval(pingTimer);
          }
          pingTimer = window.setInterval(() => {
            if (socket.readyState === WebSocket.OPEN) {
              socket.send("ping");
            }
          }, 25000);
        };
        socket.onmessage = (event) => {
          if (unmounted) return;
          let msg: { type?: unknown; payload?: unknown } | null = null;
          try {
            msg = JSON.parse(event.data) as { type?: unknown; payload?: unknown };
          } catch {
            return;
          }
          if (msg && typeof msg.type === "string") {
            onEventRef.current(msg.type, msg.payload);
          }
        };
        socket.onclose = () => {
          if (pingTimer !== null) {
            window.clearInterval(pingTimer);
            pingTimer = null;
          }
          if (ws === socket) {
            ws = null;
          }
          if (unmounted) return;
          setConnected(false);
          scheduleReconnect();
        };
        socket.onerror = () => {
          if (!unmounted) {
            setError("WebSocket connection interrupted; reconnecting...");
          }
          if (socket.readyState === WebSocket.OPEN) {
            socket.close();
          }
        };
      } catch (err) {
        if (!unmounted) {
          setError(err instanceof Error ? err.message : "WebSocket connection failed");
          scheduleReconnect();
        }
      }
    };

    connect();

    return () => {
      unmounted = true;
      clearTimers();
      if (ws) {
        const activeSocket = ws;
        ws = null;
        if (activeSocket.readyState === WebSocket.OPEN) {
          detachHandlers(activeSocket);
          activeSocket.close();
        } else if (activeSocket.readyState === WebSocket.CONNECTING) {
          // Allow handshake to complete then close immediately without console warning
          activeSocket.onmessage = null;
          activeSocket.onerror = null;
          activeSocket.onclose = null;
          activeSocket.onopen = () => {
            activeSocket.onopen = null;
            activeSocket.close();
          };
        }
      }
    };
  }, [token]);

  return { connected, error };
}
