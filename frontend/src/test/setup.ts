import "@testing-library/jest-dom/vitest";

// jsdom has no matchMedia. Report "prefers reduced motion" so the typewriter
// reveal is instant in tests (deterministic, no timers to wait on).
if (typeof window.matchMedia !== "function") {
  window.matchMedia = ((query: string) => ({
    matches: true,
    media: query,
    onchange: null,
    addEventListener: () => {},
    removeEventListener: () => {},
    addListener: () => {},
    removeListener: () => {},
    dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia;
}
