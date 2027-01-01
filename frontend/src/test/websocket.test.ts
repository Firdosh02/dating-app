import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getToken } from "@/lib/api/client";
import { SessionSocketClient } from "@/lib/websocket/client";
import { parseServerEvent } from "@/lib/websocket/events";

vi.mock("@/lib/api/client", () => ({ getToken: vi.fn(), clearToken: vi.fn() }));

class FakeWebSocket {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSING = 2;
  static readonly CLOSED = 3;
  static instances: FakeWebSocket[] = [];
  readyState = FakeWebSocket.CONNECTING;
  onopen: ((event: Event) => void) | null = null;
  onmessage: ((event: MessageEvent<string>) => void) | null = null;
  onerror: ((event: Event) => void) | null = null;
  onclose: ((event: CloseEvent) => void) | null = null;
  sent: string[] = [];

  constructor(readonly url: string, readonly protocols: string[]) {
    FakeWebSocket.instances.push(this);
  }

  send(value: string) { this.sent.push(value); }
  close(code = 1000, reason = "") {
    this.readyState = FakeWebSocket.CLOSED;
    this.onclose?.(new CloseEvent("close", { code, reason }));
  }
  open() {
    this.readyState = FakeWebSocket.OPEN;
    this.onopen?.(new Event("open"));
  }
  message(data: string) {
    this.onmessage?.(new MessageEvent("message", { data }));
  }
}

describe("authenticated gameplay WebSocket client", () => {
  beforeEach(() => {
    vi.stubGlobal("WebSocket", FakeWebSocket);
    vi.mocked(getToken).mockReturnValue("signed.jwt.token");
    FakeWebSocket.instances = [];
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("authenticates through a subprotocol and sends state recovery on connect", () => {
    const onStatus = vi.fn();
    const client = new SessionSocketClient("session-1", { onStatus, onEvent: vi.fn(), onError: vi.fn() });
    client.connect();
    const socket = FakeWebSocket.instances[0];
    expect(socket.url).not.toContain("signed.jwt.token");
    expect(socket.url).not.toContain("?");
    expect(socket.protocols).toEqual(["togetherai.v1", "bearer.signed.jwt.token"]);
    socket.open();
    expect(JSON.parse(socket.sent[0])).toEqual({ event: "request_session_state" });
    expect(onStatus).toHaveBeenLastCalledWith("connected");
  });

  it("reconnects with exponential backoff and validates incoming event envelopes", () => {
    vi.useFakeTimers();
    const onEvent = vi.fn();
    const onStatus = vi.fn();
    const onError = vi.fn();
    const client = new SessionSocketClient("session-1", { onStatus, onEvent, onError });
    client.connect();
    FakeWebSocket.instances[0].open();
    FakeWebSocket.instances[0].close(1006, "network lost");
    expect(onStatus).toHaveBeenLastCalledWith("reconnecting");
    vi.advanceTimersByTime(500);
    expect(FakeWebSocket.instances).toHaveLength(2);
    FakeWebSocket.instances[1].open();
    const update = { event: "partner_joined", session_id: "session-1", payload: {}, timestamp: new Date().toISOString() };
    FakeWebSocket.instances[1].message(JSON.stringify(update));
    expect(onEvent).toHaveBeenCalledWith(update);
    FakeWebSocket.instances[1].message("not-json");
    expect(onError).toHaveBeenCalledWith("TogetherAI sent an unreadable gameplay update.");
    client.close();
  });

  it("rejects malformed server event objects", () => {
    expect(parseServerEvent(JSON.stringify({ event: "answer_reveal", payload: {} }))).toBeNull();
  });

  it("does not open a socket when the user has no token", () => {
    const assign = vi.fn();
    vi.stubGlobal("window", { location: { assign } });
    vi.mocked(getToken).mockReturnValue(null);
    const onStatus = vi.fn();
    const onError = vi.fn();
    const client = new SessionSocketClient("session-1", { onStatus, onEvent: vi.fn(), onError });
    client.connect();
    expect(FakeWebSocket.instances).toHaveLength(0);
    expect(onStatus).toHaveBeenCalledWith("failed");
    expect(onError).toHaveBeenCalledWith("Your sign-in has expired. Please sign in again.");
    expect(assign).toHaveBeenCalledWith("/login?expired=1");
  });
});
