import { render, screen, waitFor } from "@testing-library/react";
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
  render(<BoardTab />);

  await waitFor(() => expect(screen.getByText("an open ticket")).toBeInTheDocument());
  expect(screen.getByText("Open")).toBeInTheDocument();
  expect(screen.getByText("In Progress")).toBeInTheDocument();
  expect(screen.getByText("a done ticket")).toBeInTheDocument();
});

test("an issue card links to the ticket url", async () => {
  mockFetch(BOARD);
  render(<BoardTab />);

  const link = await screen.findByRole("link", { name: /an open ticket/ });
  expect(link).toHaveAttribute("href", "http://x/FOO-1");
});

test("shows an error message when the board fails to load", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response("nope", { status: 500 })),
  );
  render(<BoardTab />);

  expect(await screen.findByRole("alert")).toHaveTextContent(/could not load/i);
});
