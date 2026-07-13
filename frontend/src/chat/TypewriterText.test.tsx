import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { TypewriterText } from "./TypewriterText";

function setReducedMotion(reduced: boolean): void {
  vi.stubGlobal(
    "matchMedia",
    (query: string) => ({ matches: reduced, media: query }) as MediaQueryList,
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

test("reveals the full text instantly when reduced motion is preferred", () => {
  setReducedMotion(true);
  const onDone = vi.fn();
  render(<TypewriterText text="hello there" onDone={onDone} />);

  expect(screen.getByText("hello there")).toBeInTheDocument();
  expect(onDone).toHaveBeenCalledTimes(1);
});

test("types the text in progressively, then calls onDone once", () => {
  setReducedMotion(false);
  vi.useFakeTimers();
  const onDone = vi.fn();
  const { container } = render(<TypewriterText text="hello" onDone={onDone} />);

  expect(container.textContent).not.toContain("hello"); // not all shown yet
  expect(onDone).not.toHaveBeenCalled();

  act(() => vi.advanceTimersByTime(2000)); // past the bounded reveal window

  expect(container.textContent).toContain("hello");
  expect(onDone).toHaveBeenCalledTimes(1);
});
