import { useEffect, useState, useCallback } from "react";
import { useWebSocket, WebSocketMessage } from "./useWebSocket";

export interface PredictionUpdate {
  type: "started" | "progress" | "model_completed" | "completed" | "failed";
  sessionId: string;
  progress?: number;
  currentModel?: string;
  results?: any;
  error?: string;
  timestamp: string;
}

export interface PredictionUpdatesHookResult {
  isConnected: boolean;
  connectionStatus: string;
  updates: PredictionUpdate[];
  latestUpdate: PredictionUpdate | null;
  subscribeToSession: (sessionId: string) => void;
  unsubscribeFromSession: (sessionId: string) => void;
  clearUpdates: () => void;
  getSessionProgress: (sessionId: string) => number;
  getSessionStatus: (sessionId: string) => string | null;
}

export const usePredictionUpdates = (): PredictionUpdatesHookResult => {
  const { isConnected, lastMessage, subscribe, unsubscribe, connectionStatus } =
    useWebSocket();

  const [updates, setUpdates] = useState<PredictionUpdate[]>([]);
  const [latestUpdate, setLatestUpdate] = useState<PredictionUpdate | null>(
    null,
  );

  // Process incoming WebSocket messages
  useEffect(() => {
    if (!lastMessage) return;

    const { type, session_id, data, timestamp } = lastMessage;

    let update: PredictionUpdate | null = null;

    switch (type) {
      case "prediction_started":
        update = {
          type: "started",
          sessionId: session_id!,
          timestamp,
          progress: 0,
        };
        break;

      case "prediction_progress":
        update = {
          type: "progress",
          sessionId: session_id!,
          progress: data.progress_percentage,
          currentModel: data.current_model,
          timestamp,
        };
        break;

      case "model_completed":
        update = {
          type: "model_completed",
          sessionId: session_id!,
          currentModel: data.model_name,
          results: data.metrics,
          timestamp,
        };
        break;

      case "prediction_completed":
        update = {
          type: "completed",
          sessionId: session_id!,
          progress: 100,
          results: data.results,
          timestamp,
        };
        break;

      case "prediction_failed":
        update = {
          type: "failed",
          sessionId: session_id!,
          error: data.error,
          timestamp,
        };
        break;
    }

    if (update) {
      setUpdates((prev) => {
        // Keep only the last 100 updates to prevent memory issues
        const newUpdates = [...prev, update!];
        return newUpdates.length > 100 ? newUpdates.slice(-100) : newUpdates;
      });
      setLatestUpdate(update);
    }
  }, [lastMessage]);

  const subscribeToSession = useCallback(
    (sessionId: string) => {
      subscribe(sessionId);
    },
    [subscribe],
  );

  const unsubscribeFromSession = useCallback(
    (sessionId: string) => {
      unsubscribe(sessionId);
    },
    [unsubscribe],
  );

  const clearUpdates = useCallback(() => {
    setUpdates([]);
    setLatestUpdate(null);
  }, []);

  const getSessionProgress = useCallback(
    (sessionId: string): number => {
      // Find the latest progress update for this session
      const sessionUpdates = updates
        .filter((u) => u.sessionId === sessionId)
        .reverse(); // Most recent first

      for (const update of sessionUpdates) {
        if (update.progress !== undefined) {
          return update.progress;
        }
      }

      return 0;
    },
    [updates],
  );

  const getSessionStatus = useCallback(
    (sessionId: string): string | null => {
      // Find the latest status update for this session
      const sessionUpdates = updates
        .filter((u) => u.sessionId === sessionId)
        .reverse(); // Most recent first

      if (sessionUpdates.length === 0) return null;

      const latestUpdate = sessionUpdates[0];

      switch (latestUpdate.type) {
        case "started":
          return "running";
        case "progress":
          return "running";
        case "model_completed":
          return "running";
        case "completed":
          return "completed";
        case "failed":
          return "failed";
        default:
          return null;
      }
    },
    [updates],
  );

  return {
    isConnected,
    connectionStatus,
    updates,
    latestUpdate,
    subscribeToSession,
    unsubscribeFromSession,
    clearUpdates,
    getSessionProgress,
    getSessionStatus,
  };
};

export default usePredictionUpdates;
