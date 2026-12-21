/**
 * Reference React hook for subscribing to FIRELINE real-time simulation WebSockets.
 * Implements monotonic `seq` deduplication and exponential backoff reconnection.
 */

import { useEffect, useRef, useState } from "react";
import { WsEventType, type FirelineWsEvent } from "../../schemas/typescript";

const WS_BASE_URL =
  (typeof import.meta !== "undefined" && (import.meta as any).env?.VITE_WS_BASE_URL) ||
  "ws://localhost:8000/api/v1";

export function useSimulationSocket(sessionId: string | null, playbackSpeed = 2.0) {
  const [events, setEvents] = useState<FirelineWsEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const [completed, setCompleted] = useState(false);
  const lastSeqRef = useRef(0);

  useEffect(() => {
    if (!sessionId) return;
    let cancelled = false;
    let ws: WebSocket | null = null;
    let retryMs = 500;
    let timer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      if (cancelled) return;
      const url = `${WS_BASE_URL}/ws/simulations/${sessionId}?playback_speed=${playbackSpeed}&last_seq=${lastSeqRef.current}`;
      ws = new WebSocket(url);

      ws.onopen = () => {
        setConnected(true);
        retryMs = 500;
      };

      ws.onmessage = (msg) => {
        const ev = JSON.parse(msg.data) as FirelineWsEvent;
        if (ev.seq > 0 && ev.seq <= lastSeqRef.current) return; // Deduplicate
        if (ev.seq > 0) lastSeqRef.current = ev.seq;
        setEvents((prev) => [...prev, ev]);
        if (
          ev.event_type === WsEventType.SIMULATION_COMPLETED ||
          ev.event_type === WsEventType.SIMULATION_FAILED
        ) {
          setCompleted(true);
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (!cancelled && !completed) {
          timer = setTimeout(connect, retryMs);
          retryMs = Math.min(15000, retryMs * 2);
        }
      };
    };

    connect();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
      ws?.close();
    };
  }, [sessionId, playbackSpeed, completed]);

  return { events, connected, completed, lastSeq: lastSeqRef.current };
}
