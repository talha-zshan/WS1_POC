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

function mockResponses(...responses: ChatResponse[]): void {
  const queue = [...responses];
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => {
      const next = queue.shift()!;
      return new Response(JSON.stringify(next), { status: 200 });
    }),
  );
}

test("sends a message and shows the assistant reply", async () => {
  mockResponses(fastReply("because the password was empty"));
  const user = userEvent.setup();
  render(<ChatTab />);

  await user.type(screen.getByLabelText("Message"), "why the error?");
  await user.click(screen.getByRole("button", { name: "Send" }));

  // the assistant reply is unique; the user text also appears in the sidebar
  // preview, so assert at least one message bubble carries it.
  expect(
    await screen.findByText("because the password was empty"),
  ).toBeInTheDocument();
  expect(screen.getAllByText("why the error?").length).toBeGreaterThanOrEqual(1);
});

test("renders a plan card with steps when the deep agent pauses", async () => {
  mockResponses(deepPause());
  const user = userEvent.setup();
  render(<ChatTab />);

  await user.type(screen.getByLabelText("Message"), "plan a migration");
  await user.click(screen.getByRole("button", { name: "Send" }));

  expect(await screen.findByText("Proposed plan")).toBeInTheDocument();
  expect(screen.getByText(/migrate the service/)).toBeInTheDocument();
  expect(screen.getByText(/read the repo/)).toBeInTheDocument();
  expect(screen.getByText(/write the change/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /approve/i })).toBeInTheDocument();
});

test("approving sends a follow-up and clears the plan card", async () => {
  mockResponses(deepPause(), fastReply("Done — migration complete."));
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
