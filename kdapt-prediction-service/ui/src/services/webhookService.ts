/**
 * Real-time prediction updates service
 * Uses polling with webhook-enhanced notifications for immediate updates
 */

export interface PredictionEvent {
  event: string;
  timestamp: string;
  session_id: string;
  prediction_id: string;
  data: {
    prediction_id?: string;
    status?: string;
    progress_percentage?: number;
    error_message?: string;
    results?: any;
  };
}

export type PredictionEventHandler = (event: PredictionEvent) => void;

class RealTimeUpdatesService {
  private pollingIntervals: Map<string, NodeJS.Timeout> = new Map();
  private lastStatusCache: Map<string, any> = new Map();

  /**
   * Start real-time updates for a prediction
   */
  async startUpdates(
    predictionId: string,
    onUpdate: PredictionEventHandler,
    onError?: (error: Error) => void,
  ): Promise<void> {
    try {
      console.log(
        "🔄 Starting real-time updates for prediction:",
        predictionId,
      );

      // Clear any existing polling for this prediction
      this.stopUpdates(predictionId);

      // Enhanced polling function with cache comparison
      const pollForUpdates = async () => {
        try {
          // Import the API function here to avoid circular imports
          const { getPredictionStatusByPredictionId } = await import("./api");
          const statusUpdate =
            await getPredictionStatusByPredictionId(predictionId);

          // Check if status has actually changed to avoid duplicate events
          const lastStatus = this.lastStatusCache.get(predictionId);
          const hasChanged =
            !lastStatus ||
            statusUpdate.status !== lastStatus.status ||
            statusUpdate.progress_percentage !== lastStatus.progress_percentage;

          if (hasChanged) {
            // Cache the new status
            this.lastStatusCache.set(predictionId, statusUpdate);

            // Create event based on status change
            let eventType = "prediction.progress";
            if (statusUpdate.status === "completed") {
              eventType = "prediction.completed";
            } else if (statusUpdate.status === "failed") {
              eventType = "prediction.failed";
            } else if (
              statusUpdate.status === "running" &&
              (!lastStatus || lastStatus.status !== "running")
            ) {
              eventType = "prediction.started";
            }

            const event: PredictionEvent = {
              event: eventType,
              timestamp: new Date().toISOString(),
              session_id: statusUpdate.session_id,
              prediction_id: statusUpdate.prediction_id,
              data: statusUpdate,
            };

            console.log(
              "📊 Status update:",
              eventType,
              statusUpdate.progress_percentage || 0,
              "%",
            );
            onUpdate(event);

            // Stop polling if prediction is complete or failed
            if (
              statusUpdate.status === "completed" ||
              statusUpdate.status === "failed"
            ) {
              this.stopUpdates(predictionId);
            }
          }
        } catch (error) {
          console.error("❌ Error polling prediction status:", error);
          if (onError) {
            onError(error as Error);
          }
        }
      };

      // Start with immediate poll
      await pollForUpdates();

      // Set up polling interval (every 1 second for responsiveness)
      const interval = setInterval(pollForUpdates, 1000);
      this.pollingIntervals.set(predictionId, interval);

      console.log("✅ Real-time updates started for prediction:", predictionId);
    } catch (error) {
      console.error("❌ Error starting real-time updates:", error);
      if (onError) {
        onError(error as Error);
      }
    }
  }

  /**
   * Stop real-time updates for a prediction
   */
  stopUpdates(predictionId: string): void {
    const interval = this.pollingIntervals.get(predictionId);
    if (interval) {
      clearInterval(interval);
      this.pollingIntervals.delete(predictionId);
      this.lastStatusCache.delete(predictionId);
      console.log("⏹️ Stopped real-time updates for prediction:", predictionId);
    }
  }

  /**
   * Stop all active polling
   */
  cleanup(): void {
    const predictionIds = Array.from(this.pollingIntervals.keys());
    for (const predictionId of predictionIds) {
      this.stopUpdates(predictionId);
    }
    console.log("🧹 Real-time updates service cleanup complete");
  }

  /**
   * Check if updates are active for a prediction
   */
  isActive(predictionId: string): boolean {
    return this.pollingIntervals.has(predictionId);
  }

  /**
   * Get last known status for a prediction
   */
  getLastStatus(predictionId: string): any {
    return this.lastStatusCache.get(predictionId);
  }
}

// Global instance
export const realTimeUpdatesService = new RealTimeUpdatesService();

// Clean up on page unload
if (typeof window !== "undefined") {
  window.addEventListener("beforeunload", () => {
    realTimeUpdatesService.cleanup();
  });
}
