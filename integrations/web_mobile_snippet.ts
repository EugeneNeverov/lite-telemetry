// Lightweight Web / Mobile offline queue & batch sender compatible with lite-telemetry
export interface TelemetryEventInput {
  user_id: string;
  event_name: string;
  timestamp: number; // seconds or milliseconds
  props?: Record<string, unknown>;
}

export class LiteTelemetryClient {
  private queue: TelemetryEventInput[] = [];

  constructor(
    private readonly endpoint: string,
    private readonly platform: "web" | "ios" | "android" = "web",
    private readonly appVersion: string = "0.1.0"
  ) {}

  track(userId: string, eventName: string, props: Record<string, unknown> = {}): void {
    this.queue.push({
      user_id: userId,
      event_name: eventName,
      timestamp: Math.floor(Date.now() / 1000),
      props,
    });
  }

  async flush(): Promise<void> {
    if (this.queue.length === 0) return;
    const batch = this.queue.splice(0, this.queue.length);
    const body = JSON.stringify({
      platform: this.platform,
      app_version: this.appVersion,
      sent_at: Math.floor(Date.now() / 1000),
      events: batch,
    });

    if (typeof navigator !== "undefined" && typeof navigator.sendBeacon === "function") {
      navigator.sendBeacon(this.endpoint, new Blob([body], { type: "application/json" }));
      return;
    }

    await fetch(this.endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body,
      keepalive: true,
    });
  }
}
