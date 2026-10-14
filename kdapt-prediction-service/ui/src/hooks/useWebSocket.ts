import { useEffect, useRef, useState, useCallback } from "react";

export interface WebSocketMessage {
  type: string;
  session_id?: string;
  question_id?: number;
  timestamp: string;
  data: any;
}

export interface WebSocketHookResult {
  isConnected: boolean;
  lastMessage: WebSocketMessage | null;
  sendMessage: (message: any) => void;
  subscribe: (sessionId: string) => void;
  unsubscribe: (sessionId: string) => void;
  connectionStatus: "connecting" | "connected" | "disconnected" | "error";
}

export const useWebSocket = (url?: string): WebSocketHookResult => {
  const [isConnected, setIsConnected] = useState(false);
  const [lastMessage, setLastMessage] = useState<WebSocketMessage | null>(null);
  const [connectionStatus, setConnectionStatus] = useState<
    "connecting" | "connected" | "disconnected" | "error"
  >("disconnected");

  const ws = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const reconnectAttempts = useRef(0);
  const maxReconnectAttempts = 5;
  const subscribedSessions = useRef<Set<string>>(new Set());

  const wsUrl = url || `ws://${window.location.host}/ws`;

  const connect = useCallback(() => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      return;
    }

    setConnectionStatus("connecting");

    try {
      ws.current = new WebSocket(wsUrl);

      ws.current.onopen = () => {
        console.log("WebSocket connected");
        setIsConnected(true);
        setConnectionStatus("connected");
        reconnectAttempts.current = 0;

        // Re-subscribe to all sessions
        subscribedSessions.current.forEach((sessionId) => {
          ws.current?.send(
            JSON.stringify({
              type: "subscribe",
              session_id: sessionId,
            }),
          );
        });
      };

      ws.current.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data);
          setLastMessage(message);

          // Log important message types
          if (
            [
              "prediction_started",
              "prediction_completed",
              "prediction_failed",
            ].includes(message.type)
          ) {
            console.log("WebSocket message:", message.type, message.data);
          }
        } catch (error) {
          console.error("Error parsing WebSocket message:", error);
        }
      };

      ws.current.onclose = (event) => {
        console.log("WebSocket closed", event.code, event.reason);
        setIsConnected(false);
        setConnectionStatus("disconnected");

        // Attempt to reconnect unless it was a clean close
        if (
          event.code !== 1000 &&
          reconnectAttempts.current < maxReconnectAttempts
        ) {
          const delay = Math.min(
            1000 * Math.pow(2, reconnectAttempts.current),
            30000,
          );
          console.log(
            `Reconnecting in ${delay}ms (attempt ${reconnectAttempts.current + 1})`,
          );

          reconnectTimeoutRef.current = setTimeout(() => {
            reconnectAttempts.current++;
            connect();
          }, delay);
        }
      };

      ws.current.onerror = (error) => {
        console.error("WebSocket error:", error);
        setConnectionStatus("error");
      };
    } catch (error) {
      console.error("Failed to create WebSocket connection:", error);
      setConnectionStatus("error");
    }
  }, [wsUrl]);

  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
    }

    if (ws.current) {
      ws.current.close(1000, "Component unmounting");
      ws.current = null;
    }

    setIsConnected(false);
    setConnectionStatus("disconnected");
  }, []);

  const sendMessage = useCallback((message: any) => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify(message));
    } else {
      console.warn("WebSocket not connected, message not sent:", message);
    }
  }, []);

  const subscribe = useCallback(
    (sessionId: string) => {
      subscribedSessions.current.add(sessionId);
      sendMessage({
        type: "subscribe",
        session_id: sessionId,
      });
    },
    [sendMessage],
  );

  const unsubscribe = useCallback(
    (sessionId: string) => {
      subscribedSessions.current.delete(sessionId);
      sendMessage({
        type: "unsubscribe",
        session_id: sessionId,
      });
    },
    [sendMessage],
  );

  useEffect(() => {
    connect();

    // Cleanup on unmount
    return () => {
      disconnect();
    };
  }, [connect, disconnect]);

  // Send ping every 30 seconds to keep connection alive
  useEffect(() => {
    if (!isConnected) return;

    const pingInterval = setInterval(() => {
      sendMessage({ type: "ping" });
    }, 30000);

    return () => clearInterval(pingInterval);
  }, [isConnected, sendMessage]);

  return {
    isConnected,
    lastMessage,
    sendMessage,
    subscribe,
    unsubscribe,
    connectionStatus,
  };
};

export default useWebSocket;
