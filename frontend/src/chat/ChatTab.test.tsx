import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { ChatResponse } from "../api";
import { ChatTab } from "./ChatTab";

afterEach(() => {
  vi.restoreAllMocks();
});

function fastReply(text: string): ChatResponse {
  return {
    response: text,
    trace_id: "t-1",
    conversation_id: "c-1",
    state: "idle",
    pending_plan_id: null,
    plan: null,
    awaiting_approval: false,
  };
}

function deepPause(): ChatResponse {
  return {
    response: "Here's my plan.",
    trace_id: "t-2",
    conversation_id: "c-1",
    state: "awaiting_input",
    pending_plan_id: "plan-1",
    plan: {
      plan_id: "plan-1",
      summary: "migrate the service",
      status: "proposed",
      steps: [
        { id: 1, agent: "researcher", task: "read the repo", required: true, depends_on: [] },
        { id: 2, agent: "writer", task: "write the change", required: true, depends_on: [1] },
      ],
    },
    awaiting_approval: true,
  };
}

// One SSE response body from a list of frame objects (progress + a final result).
function sseResponse(frames: object[]): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream({
    start(controller) {
      for (const frame of frames) {
        controller.enqueue(encoder.encode(`data: ${JSON.stringify(frame)}\n\n`));
      }
      controller.close();
    },
  });
  return new Response(body, {
    status: 200,
    headers: { "Content-Type": "text/event-stream" },
  });
}

function result(cr: ChatResponse): object {
  return { type: "result", data: cr };
}

function progress(kind: string, extra: object = {}): object {
  return { type: "progress", kind, ...extra };
}

// Queue one streamed response per fetch call.
function mockStreams(...framesPerCall: object[][]): void {
  const queue = [...framesPerCall];
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => sseResponse(queue.shift()!)),
  );
}

test("streams a fast turn and shows the assistant reply", async () => {
  mockStreams([progress("thinking"), result(fastReply("because it was empty"))]);
  const user = userEvent.setup();
  render(<ChatTab />);

  await user.type(screen.getByLabelText("Message"), "why the error?");
  await user.click(screen.getByRole("button", { name: "Send" }));

  expect(await screen.findByText("because it was empty")).toBeInTheDocument();
  expect(screen.getAllByText("why the error?").length).toBeGreaterThanOrEqual(1);
});

test("renders progress milestones then a plan card on a deep pause", async () => {
  mockStreams([progress("plan_proposed"), result(deepPause())]);
  const user = userEvent.setup();
  render(<ChatTab />);

  await user.type(screen.getByLabelText("Message"), "plan a migration");
  await user.click(screen.getByRole("button", { name: "Send" }));

  // the plan card appears once the result frame arrives
  expect(await screen.findByText("Proposed plan")).toBeInTheDocument();
  expect(screen.getByText(/migrate the service/)).toBeInTheDocument();
  expect(screen.getByText(/read the repo/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /approve/i })).toBeInTheDocument();
});

test("approving sends a follow-up and clears the plan card", async () => {
  mockStreams(
    [progress("plan_proposed"), result(deepPause())],
    [result(fastReply("Done — migration complete."))],
  );
  const user = userEvent.setup();
  render(<ChatTab />);

  await user.type(screen.getByLabelText("Message"), "plan a migration");
  await user.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByText("Proposed plan");

  await user.click(screen.getByRole("button", { name: /approve/i }));

  expect(
    await screen.findByText("Done — migration complete."),
  ).toBeInTheDocument();
  await waitFor(() =>
    expect(screen.queryByText("Proposed plan")).not.toBeInTheDocument(),
  );
});

test("a handoff message prefills the composer", async () => {
  mockStreams([result(fastReply("ok"))]);
  render(<ChatTab handoff={'Regarding FOO-1 — "a bug" (http://x/FOO-1): '} />);

  const input = screen.getByLabelText("Message") as HTMLInputElement;
  await waitFor(() => expect(input.value).toContain("FOO-1"));
});
