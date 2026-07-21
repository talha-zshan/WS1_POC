import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import * as api from "../api";
import { SkillsTab } from "./SkillsTab";

vi.mock("../api");

afterEach(() => {
  vi.restoreAllMocks();
});

beforeEach(() => {
  vi.mocked(api.fetchSkills).mockResolvedValue({ skills: [] });
});

test("adds a skill via the form and refreshes the list", async () => {
  const user = userEvent.setup();
  vi.mocked(api.addSkill).mockResolvedValue({
    name: "brevity",
    description: "Short.",
    body: "Be concise.",
  });
  vi.mocked(api.fetchSkills)
    .mockResolvedValueOnce({ skills: [] })
    .mockResolvedValueOnce({
      skills: [{ name: "brevity", description: "Short.", body: "Be concise." }],
    });

  render(<SkillsTab />);
  await user.type(screen.getByLabelText("Skill name"), "brevity");
  await user.type(screen.getByLabelText("Skill body"), "Be concise.");
  await user.click(screen.getByRole("button", { name: "Add skill" }));

  // no description typed -> passed as undefined so the backend generates one
  expect(api.addSkill).toHaveBeenCalledWith("brevity", "Be concise.", undefined);
  expect(await screen.findByText("brevity")).toBeInTheDocument();
});

test("removes a skill", async () => {
  const user = userEvent.setup();
  vi.mocked(api.removeSkill).mockResolvedValue();
  vi.mocked(api.fetchSkills)
    .mockResolvedValueOnce({
      skills: [{ name: "brevity", description: "d", body: "b" }],
    })
    .mockResolvedValueOnce({ skills: [] });

  render(<SkillsTab />);
  expect(await screen.findByText("brevity")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Remove brevity" }));

  expect(api.removeSkill).toHaveBeenCalledWith("brevity");
  await waitFor(() =>
    expect(screen.queryByText("brevity")).not.toBeInTheDocument(),
  );
});

test("imports selected .md files", async () => {
  const user = userEvent.setup();
  vi.mocked(api.importSkills).mockResolvedValue([
    { name: "brevity", description: "d", body: "b" },
  ]);
  vi.mocked(api.fetchSkills)
    .mockResolvedValueOnce({ skills: [] })
    .mockResolvedValueOnce({
      skills: [{ name: "brevity", description: "d", body: "b" }],
    });

  const { container } = render(<SkillsTab />);
  const input = container.querySelector(
    'input[type="file"]',
  ) as HTMLInputElement;
  const file = new File(
    ['---\nname: brevity\nversion: "1"\n---\nBe concise.\n'],
    "brevity.md",
    { type: "text/markdown" },
  );
  await user.upload(input, file);

  await waitFor(() => expect(api.importSkills).toHaveBeenCalled());
  const files = vi.mocked(api.importSkills).mock.calls[0][0];
  expect(files[0].filename).toBe("brevity.md");
  expect(files[0].content).toContain("name: brevity");
  expect(await screen.findByText("brevity")).toBeInTheDocument();
});

test("rejects more than five files without calling the API", async () => {
  const user = userEvent.setup();
  const { container } = render(<SkillsTab />);
  const input = container.querySelector(
    'input[type="file"]',
  ) as HTMLInputElement;
  const files = Array.from(
    { length: 6 },
    (_, index) => new File(["x"], `${index}.md`),
  );
  await user.upload(input, files);

  expect(await screen.findByText(/at most 5/i)).toBeInTheDocument();
  expect(api.importSkills).not.toHaveBeenCalled();
});
