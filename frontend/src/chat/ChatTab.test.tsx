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
      version: 1,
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

// Queue one streamed response per chat POST. The mount's conversation-history
// GET is answered with a 404 so the conversation starts empty (new conversation).
function mockStreams(...framesPerCall: object[][]): void {
  const queue = [...framesPerCall];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (String(url).includes("/api/conversations/")) {
        return new Response("null", { status: 404 });
      }
      return sseResponse(queue.shift()!);
    }),
  );
}

// The JSON body of the nth fetch call (default: the most recent).
function fetchBody(index = -1): { message: string; intent?: string } {
  const calls = (globalThis.fetch as unknown as { mock: { calls: unknown[][] } })
    .mock.calls;
  const call = calls.at(index)!;
  return JSON.parse((call[1] as { body: string }).body);
}

test("streams a fast turn and shows the assistant reply", async () => {
  mockStreams([progress("thinking"), result(fastReply("because it was empty"))]);
  const user = userEvent.setup();
  render(<ChatTab conversationId="c-1" />);

  await user.type(screen.getByLabelText("Message"), "why the error?");
  await user.click(screen.getByRole("button", { name: "Send" }));

  expect(await screen.findByText("because it was empty")).toBeInTheDocument();
  expect(screen.getAllByText("why the error?").length).toBeGreaterThanOrEqual(1);
});

test("renders progress milestones then a plan card on a deep pause", async () => {
  mockStreams([progress("plan_proposed"), result(deepPause())]);
  const user = userEvent.setup();
  render(<ChatTab conversationId="c-1" />);

  await user.type(screen.getByLabelText("Message"), "plan a migration");
  await user.click(screen.getByRole("button", { name: "Send" }));

  // the plan card appears once the result frame arrives, with all four actions
  expect(await screen.findByText("Proposed plan")).toBeInTheDocument();
  expect(screen.getByText(/migrate the service/)).toBeInTheDocument();
  expect(screen.getByText(/read the repo/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /approve/i })).toBeInTheDocument();
  expect(
    screen.getByRole("button", { name: /suggest changes/i }),
  ).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /ask a question/i })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /cancel/i })).toBeInTheDocument();
});

test("approving sends the approve intent and clears the plan card", async () => {
  mockStreams(
    [progress("plan_proposed"), result(deepPause())],
    [result(fastReply("Done — migration complete."))],
  );
  const user = userEvent.setup();
  render(<ChatTab conversationId="c-1" />);

  await user.type(screen.getByLabelText("Message"), "plan a migration");
  await user.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByText("Proposed plan");

  await user.click(screen.getByRole("button", { name: /approve/i }));

  expect(
    await screen.findByText("Done — migration complete."),
  ).toBeInTheDocument();
  expect(fetchBody().intent).toBe("approve"); // the ONLY gate-opening action
  await waitFor(() =>
    expect(screen.queryByText("Proposed plan")).not.toBeInTheDocument(),
  );
});

test("free text during a pause refines the plan — it never approves", async () => {
  // THE FOOTGUN: typing a message while a plan is pending must send
  // "suggest_changes", not approval, so the plan is never silently executed.
  mockStreams(
    [progress("plan_proposed"), result(deepPause())],
    [progress("plan_revised"), result(deepPause())],
  );
  const user = userEvent.setup();
  render(<ChatTab conversationId="c-1" />);

  await user.type(screen.getByLabelText("Message"), "plan a migration");
  await user.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByText("Proposed plan");

  await user.type(screen.getByLabelText("Message"), "do it in Rust instead");
  await user.click(screen.getByRole("button", { name: "Send" }));

  await waitFor(() => expect(fetchBody().intent).toBe("suggest_changes"));
  expect(fetchBody().message).toBe("do it in Rust instead");
  // still paused for approval — not executed
  expect(await screen.findByText("Proposed plan")).toBeInTheDocument();
});

test("Ask a question sends the ask intent and keeps the plan", async () => {
  mockStreams(
    [progress("plan_proposed"), result(deepPause())],
    [result(deepPause())],
  );
  const user = userEvent.setup();
  render(<ChatTab conversationId="c-1" />);

  await user.type(screen.getByLabelText("Message"), "plan a migration");
  await user.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByText("Proposed plan");

  await user.click(screen.getByRole("button", { name: /ask a question/i }));
  await user.type(screen.getByLabelText("Message"), "why the writer step?");
  await user.click(screen.getByRole("button", { name: "Send" }));

  await waitFor(() => expect(fetchBody().intent).toBe("ask"));
});

test("cancel discards the plan and returns to idle", async () => {
  mockStreams(
    [progress("plan_proposed"), result(deepPause())],
    [result(fastReply("Okay, I've discarded that plan."))],
  );
  const user = userEvent.setup();
  render(<ChatTab conversationId="c-1" />);

  await user.type(screen.getByLabelText("Message"), "plan a migration");
  await user.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByText("Proposed plan");

  await user.click(screen.getByRole("button", { name: /cancel/i }));

  expect(
    await screen.findByText("Okay, I've discarded that plan."),
  ).toBeInTheDocument();
  expect(fetchBody().intent).toBe("cancel");
  await waitFor(() =>
    expect(screen.queryByText("Proposed plan")).not.toBeInTheDocument(),
  );
});

test("a handoff message prefills the composer", async () => {
  mockStreams([result(fastReply("ok"))]);
  render(<ChatTab conversationId="c-1" handoff={'Regarding FOO-1 — "a bug" (http://x/FOO-1): '} />);

  const input = screen.getByLabelText("Message") as HTMLInputElement;
  await waitFor(() => expect(input.value).toContain("FOO-1"));
});

test("loads an existing conversation's history when opened", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (String(url).includes("/api/conversations/")) {
        return new Response(
          JSON.stringify({
            conversation_id: "c-9",
            state: "idle",
            pending_plan_id: null,
            plan: null,
            awaiting_approval: false,
            messages: [
              { role: "user", content: "earlier question" },
              { role: "assistant", content: "earlier answer" },
            ],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return sseResponse([]);
    }),
  );
  render(<ChatTab conversationId="c-9" />);

  expect(await screen.findByText("earlier question")).toBeInTheDocument();
  expect(await screen.findByText("earlier answer")).toBeInTheDocument();
});

test("reopening a paused conversation restores the plan card", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (String(url).includes("/api/conversations/")) {
        return new Response(
          JSON.stringify({
            conversation_id: "c-paused",
            state: "awaiting_input",
            pending_plan_id: "plan-1",
            awaiting_approval: true,
            plan: {
              plan_id: "plan-1",
              summary: "migrate the service",
              status: "proposed",
              version: 1,
              steps: [
                {
                  id: 1,
                  agent: "researcher",
                  task: "read the repo",
                  required: true,
                  depends_on: [],
                },
              ],
            },
            messages: [{ role: "user", content: "plan it" }],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return sseResponse([]);
    }),
  );
  render(<ChatTab conversationId="c-paused" />);

  expect(await screen.findByText("Proposed plan")).toBeInTheDocument();
  expect(screen.getByText(/migrate the service/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /approve/i })).toBeInTheDocument();
});

test("attaches a text file and includes it in the send request", async () => {
  mockStreams([result(fastReply("The log shows a timeout."))]);
  const user = userEvent.setup();
  const { container } = render(<ChatTab conversationId="c-1" />);

  const fileInput = container.querySelector(
    'input[type="file"]',
  ) as HTMLInputElement;
  const file = new File(["ERROR: connection timed out"], "error.log", {
    type: "text/plain",
  });
  await user.upload(fileInput, file);

  // the staged attachment shows as a chip
  expect(await screen.findByText(/error\.log/)).toBeInTheDocument();

  await user.type(screen.getByLabelText("Message"), "what happened?");
  await user.click(screen.getByRole("button", { name: "Send" }));

  expect(await screen.findByText("The log shows a timeout.")).toBeInTheDocument();
  const body = fetchBody() as unknown as {
    attachments?: { name: string; text: string }[];
  };
  expect(body.attachments?.[0].name).toBe("error.log");
  expect(body.attachments?.[0].text).toContain("timed out");
});
