import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { Board } from "../api";
import { BoardTab } from "./BoardTab";

const BOARD: Board = {
  columns: [
    {
      status: "Open",
      issues: [
        { key: "FOO-1", title: "an open ticket", url: "http://x/FOO-1", status: "Open" },
      ],
    },
    { status: "In Progress", issues: [] },
    {
      status: "Done",
      issues: [
        { key: "FOO-9", title: "a done ticket", url: "http://x/FOO-9", status: "Done" },
      ],
    },
  ],
};

afterEach(() => {
  vi.restoreAllMocks();
});

function mockFetch(board: Board): void {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify(board), { status: 200 })),
  );
}

test("renders a column per status with its issues", async () => {
  mockFetch(BOARD);
  render(<BoardTab onDiscuss={() => {}} />);

  await waitFor(() => expect(screen.getByText("an open ticket")).toBeInTheDocument());
  // column headings (the issue cards also have an "Open" link, so scope to role)
  expect(screen.getByRole("heading", { name: "Open" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "In Progress" })).toBeInTheDocument();
  expect(screen.getByText("a done ticket")).toBeInTheDocument();
});

test("an issue card links to the ticket url", async () => {
  mockFetch(BOARD);
  render(<BoardTab onDiscuss={() => {}} />);

  const card = (await screen.findByText("an open ticket")).parentElement!;
  const link = within(card).getByRole("link", { name: "Open" });
  expect(link).toHaveAttribute("href", "http://x/FOO-1");
});

test("discuss-in-chat hands the issue off", async () => {
  mockFetch(BOARD);
  const onDiscuss = vi.fn();
  render(<BoardTab onDiscuss={onDiscuss} />);

  const card = (await screen.findByText("an open ticket")).parentElement!;
  await userEvent.click(within(card).getByRole("button", { name: /discuss in chat/i }));

  expect(onDiscuss).toHaveBeenCalledWith(
    expect.objectContaining({ key: "FOO-1", url: "http://x/FOO-1" }),
  );
});

test("shows an error message when the board fails to load", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response("nope", { status: 500 })),
  );
  render(<BoardTab onDiscuss={() => {}} />);

  expect(await screen.findByRole("alert")).toHaveTextContent(/could not load/i);
});
