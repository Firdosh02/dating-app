import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import CallsHistoryPage from "@/app/calls/page";
import { CallOverlay } from "@/features/calls/components/CallOverlay";
import { CallButton } from "@/features/calls/components/CallButton";
import { GameCallBar } from "@/features/calls/components/GameCallBar";
import { useCall, type CallContextValue } from "@/features/calls/CallProvider";
import { getCallAnalytics, getCallHistory } from "@/lib/api/calls";
import type { CallRecord } from "@/types/calls";

vi.mock("@/components/AppNav", () => ({ AppNav: () => <nav>Nav</nav> }));
vi.mock("@/features/calls/CallProvider", () => ({ useCall: vi.fn() }));
vi.mock("@/lib/api/calls", () => ({
  getCallHistory: vi.fn(),
  getCallAnalytics: vi.fn(),
}));

const baseCall: CallRecord = {
  id: "call-1",
  couple_id: "couple-1",
  caller_id: "u1",
  receiver_id: "u2",
  room_name: "together-call-1",
  call_type: "audio",
  status: "ringing",
  created_at: "2026-12-29T10:00:00Z",
  accepted_at: null,
  ended_at: null,
  duration_seconds: null,
  end_reason: null,
  last_state_update: "2026-12-29T10:00:00Z",
  caller: { id: "u1", display_name: "Riley" },
  receiver: { id: "u2", display_name: "Sam" },
};

function mockCtx(overrides: Partial<CallContextValue> = {}): CallContextValue {
  const ctx: CallContextValue = {
    currentUserId: "u1",
    activeCall: null,
    mediaState: "idle",
    isMuted: false,
    isExpanded: false,
    durationSeconds: 0,
    error: "",
    micError: "",
    busy: false,
    partnerReconnecting: false,
    startOutgoingCall: vi.fn().mockResolvedValue(undefined),
    acceptIncomingCall: vi.fn().mockResolvedValue(undefined),
    declineIncomingCall: vi.fn().mockResolvedValue(undefined),
    cancelOutgoingCall: vi.fn().mockResolvedValue(undefined),
    hangUpCall: vi.fn().mockResolvedValue(undefined),
    toggleMute: vi.fn().mockResolvedValue(undefined),
    setExpanded: vi.fn(),
    clearError: vi.fn(),
    cleanupOnLogout: vi.fn(),
    syncActiveCall: vi.fn().mockResolvedValue(undefined),
    ...overrides,
  };
  vi.mocked(useCall).mockReturnValue(ctx);
  return ctx;
}

describe("Voice calling UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockCtx();
    vi.mocked(getCallHistory).mockResolvedValue({
      items: [{ ...baseCall, status: "ended", duration_seconds: 95, end_reason: "caller_ended" }],
      page: 1,
      page_size: 15,
      total: 1,
      total_pages: 1,
    });
    vi.mocked(getCallAnalytics).mockResolvedValue({
      total_calls: 1,
      completed_calls: 1,
      missed_calls: 0,
      declined_calls: 0,
      average_call_duration_seconds: 95,
    });
  });

  it("starts an outgoing call from CallButton and shows outgoing modal with Cancel", () => {
    const ctx = mockCtx();
    render(<CallButton />);
    fireEvent.click(screen.getByRole("button", { name: /call partner/i }));
    expect(ctx.startOutgoingCall).toHaveBeenCalledOnce();

    mockCtx({ activeCall: baseCall, currentUserId: "u1" });
    render(<CallOverlay />);
    expect(screen.getByText("Calling…")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /cancel call/i }));
  });

  it("shows incoming call modal with Accept and Decline for receiver", () => {
    const ctx = mockCtx({ activeCall: baseCall, currentUserId: "u2" });
    render(<CallOverlay />);
    expect(screen.getByText("Incoming voice call")).toBeInTheDocument();
    expect(screen.getByText("Riley")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /accept call/i }));
    expect(ctx.acceptIncomingCall).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByRole("button", { name: /decline call/i }));
    expect(ctx.declineIncomingCall).toHaveBeenCalledOnce();
  });

  it("does not show Accept/Decline modal before currentUserId is resolved", () => {
    mockCtx({ activeCall: baseCall, currentUserId: null });
    render(<CallOverlay />);
    expect(screen.getByText(/connecting call state/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /accept call/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /decline call/i })).not.toBeInTheDocument();
  });

  it("shows expanded active call with mute, mic error, minimize, and end call", () => {
    const ctx = mockCtx({
      activeCall: { ...baseCall, status: "accepted", accepted_at: "2026-12-29T10:00:00Z" },
      mediaState: "connected",
      isExpanded: true,
      durationSeconds: 72,
      micError: "Microphone access was blocked.",
    });
    render(<CallOverlay />);
    expect(screen.getByText("01:12")).toBeInTheDocument();
    expect(screen.getByText("Connected")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Microphone access was blocked.");
    fireEvent.click(screen.getByRole("button", { name: /mute microphone/i }));
    expect(ctx.toggleMute).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByRole("button", { name: /minimize call/i }));
    expect(ctx.setExpanded).toHaveBeenCalledWith(false);
    fireEvent.click(screen.getByRole("button", { name: /end call/i }));
    expect(ctx.hangUpCall).toHaveBeenCalledOnce();
  });

  it("renders floating mini-call widget and compact GameCallBar during gameplay", () => {
    const ctx = mockCtx({
      activeCall: { ...baseCall, status: "accepted", accepted_at: "2026-12-29T10:00:00Z" },
      mediaState: "connected",
      isExpanded: false,
      durationSeconds: 15,
    });
    render(
      <>
        <CallOverlay />
        <GameCallBar />
      </>
    );
    expect(screen.getByRole("complementary", { name: /active call controls/i })).toBeInTheDocument();
    expect(screen.getByRole("status", { name: /voice call active during game/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /expand call/i }));
    expect(ctx.setExpanded).toHaveBeenCalledWith(true);
  });

  it("loads call history and analytics and supports filter switching", async () => {
    render(<CallsHistoryPage />);
    expect(await screen.findByText("Sam")).toBeInTheDocument();
    expect(screen.getByText("01:35")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Missed" }));
    await waitFor(() =>
      expect(getCallHistory).toHaveBeenCalledWith({ filter: "missed", page: 1, page_size: 15 })
    );
  });
});
