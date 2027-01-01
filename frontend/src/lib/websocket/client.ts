import { clearToken, getToken } from "@/lib/api/client";
import { parseServerEvent, type ClientSessionEvent, type ServerSessionEvent } from "./events";

export type SocketStatus = "connecting" | "connected" | "reconnecting" | "failed" | "closed";
type Handlers = {
  onStatus: (status: SocketStatus) => void;
  onEvent: (event: ServerSessionEvent) => void;
  onError: (message: string) => void;
};

const MAX_RETRIES = 8;

export class SessionSocketClient {
  private socket: WebSocket | null = null;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private heartbeat: ReturnType<typeof setInterval> | null = null;
  private retries = 0;
  private generation = 0;
  private closedByCaller = false;

  constructor(private readonly sessionId: string, private readonly handlers: Handlers) {}

  connect(): void {
    if (this.socket && (this.socket.readyState === WebSocket.OPEN || this.socket.readyState === WebSocket.CONNECTING)) return;
    const token = getToken();
    if (!token) {
      this.handlers.onStatus("failed");
      this.handlers.onError("Your sign-in has expired. Please sign in again.");
      if (typeof window !== "undefined") window.location.assign("/login?expired=1");
      return;
    }
    this.closedByCaller = false;
    const currentGeneration = ++this.generation;
    this.handlers.onStatus(this.retries ? "reconnecting" : "connecting");
    const socket = new WebSocket(this.url(), ["togetherai.v1", `bearer.${token}`]);
    this.socket = socket;
    socket.onopen = () => {
      if (currentGeneration !== this.generation) return;
      this.retries = 0;
      this.handlers.onStatus("connected");
      this.send({ event: "request_session_state" });
      if (this.heartbeat) clearInterval(this.heartbeat);
      this.heartbeat = setInterval(() => this.send({ event: "heartbeat" }), 20_000);
    };
    socket.onmessage = (message) => {
      if (currentGeneration !== this.generation || typeof message.data !== "string") return;
      const event = parseServerEvent(message.data);
      if (!event) {
        this.handlers.onError("TogetherAI sent an unreadable gameplay update.");
        return;
      }
      this.handlers.onEvent(event);
    };
    socket.onerror = () => {
      if (currentGeneration === this.generation) this.handlers.onError("The live connection encountered a problem.");
    };
    socket.onclose = (event) => {
      if (currentGeneration !== this.generation || this.closedByCaller) return;
      if (this.heartbeat) clearInterval(this.heartbeat);
      this.heartbeat = null;
      this.socket = null;
      if (event.code === 4401) {
        clearToken();
        this.handlers.onStatus("failed");
        this.handlers.onError("Your sign-in has expired. Please sign in again.");
        if (typeof window !== "undefined") window.location.assign("/login?expired=1");
        return;
      }
      if (event.code === 4403) {
        this.handlers.onStatus("failed");
        this.handlers.onError("You do not have access to this game session.");
        return;
      }
      if (this.retries >= MAX_RETRIES) {
        this.handlers.onStatus("failed");
        this.handlers.onError("The live connection could not be restored. Try reconnecting.");
        return;
      }
      this.handlers.onStatus("reconnecting");
      const delay = Math.min(500 * 2 ** this.retries, 10_000);
      this.retries += 1;
      this.timer = setTimeout(() => this.connect(), delay);
    };
  }

  send(event: ClientSessionEvent): boolean {
    if (!this.socket || this.socket.readyState !== WebSocket.OPEN) return false;
    this.socket.send(JSON.stringify(event));
    return true;
  }

  reconnect(): void {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    if (this.heartbeat) clearInterval(this.heartbeat);
    this.heartbeat = null;
    this.retries = 0;
    const previousSocket = this.socket;
    this.socket = null;
    this.generation += 1;
    previousSocket?.close();
    this.closedByCaller = false;
    this.connect();
  }

  close(): void {
    this.closedByCaller = true;
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    if (this.heartbeat) clearInterval(this.heartbeat);
    this.heartbeat = null;
    this.generation += 1;
    this.socket?.close(1000, "Leaving game");
    this.socket = null;
    this.handlers.onStatus("closed");
  }

  private url(): string {
    const base = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000/api/v1";
    const apiUrl = new URL(base);
    apiUrl.protocol = apiUrl.protocol === "https:" ? "wss:" : "ws:";
    apiUrl.pathname = `${apiUrl.pathname.replace(/\/$/, "")}/ws/sessions/${encodeURIComponent(this.sessionId)}`;
    apiUrl.search = "";
    apiUrl.hash = "";
    return apiUrl.toString();
  }
}
