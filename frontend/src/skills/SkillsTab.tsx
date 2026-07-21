import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  addSkill,
  fetchSkills,
  importSkills,
  removeSkill,
  type Skill,
} from "../api";

type LoadState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; skills: Skill[] };

const INPUT_CLASS =
  "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500 dark:border-slate-700 dark:bg-slate-900";
const MAX_IMPORT_FILES = 5;

function readText(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result ?? ""));
    reader.onerror = () => reject(reader.error ?? new Error("read failed"));
    reader.readAsText(file);
  });
}

export function SkillsTab() {
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [importError, setImportError] = useState<string | null>(null);
  const [importBusy, setImportBusy] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  function load(): void {
    fetchSkills()
      .then((data) => setState({ status: "ready", skills: data.skills }))
      .catch((error: unknown) =>
        setState({ status: "error", message: String(error) }),
      );
  }

  useEffect(() => {
    load();
  }, []);

  async function onAdd(event: FormEvent): Promise<void> {
    event.preventDefault();
    if (!name.trim() || !body.trim() || busy) return;
    setBusy(true);
    setFormError(null);
    try {
      await addSkill(name.trim(), body, description.trim() || undefined);
      setName("");
      setDescription("");
      setBody("");
      load();
    } catch (error: unknown) {
      setFormError(String(error));
    } finally {
      setBusy(false);
    }
  }

  async function onImport(files: FileList | null): Promise<void> {
    if (!files) return;
    setImportError(null);
    const selected = Array.from(files);
    if (fileInputRef.current) fileInputRef.current.value = "";
    if (selected.length > MAX_IMPORT_FILES) {
      setImportError(`Please select at most ${MAX_IMPORT_FILES} files at a time.`);
      return;
    }
    setImportBusy(true);
    try {
      const payload = await Promise.all(
        selected.map(async (file) => ({
          filename: file.name,
          content: await readText(file),
        })),
      );
      await importSkills(payload);
      load();
    } catch (error: unknown) {
      setImportError(error instanceof Error ? error.message : String(error));
    } finally {
      setImportBusy(false);
    }
  }

  async function onRemove(skillName: string): Promise<void> {
    await removeSkill(skillName);
    load();
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 overflow-y-auto p-6">
      <section>
        <div className="mb-2 flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-slate-700 dark:text-slate-200">
            Add a skill
          </h2>
          <div>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".md,.markdown"
              className="hidden"
              onChange={(event) => void onImport(event.target.files)}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={importBusy}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-600 transition hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {importBusy ? "Importing…" : `Import .md file(s) (max ${MAX_IMPORT_FILES})`}
            </button>
          </div>
        </div>
        {importError && (
          <p className="mb-2 text-xs text-red-600" role="alert">
            {importError}
          </p>
        )}
        <form
          onSubmit={(event) => void onAdd(event)}
          className="space-y-2 rounded-lg border border-slate-200 p-4 dark:border-slate-800"
        >
          <input
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Skill name (e.g. code-style)"
            aria-label="Skill name"
            className={INPUT_CLASS}
          />
          <input
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            maxLength={200}
            placeholder="Description (optional — the agent writes one if left blank)"
            aria-label="Skill description"
            className={INPUT_CLASS}
          />
          <textarea
            value={body}
            onChange={(event) => setBody(event.target.value)}
            rows={5}
            placeholder="Skill instructions (markdown body)…"
            aria-label="Skill body"
            className={INPUT_CLASS}
          />
          {formError && (
            <p className="text-xs text-red-600" role="alert">
              {formError}
            </p>
          )}
          <button
            type="submit"
            disabled={busy}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-50"
          >
            {busy ? "Adding…" : "Add skill"}
          </button>
        </form>
      </section>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-700 dark:text-slate-200">
          Your skills
        </h2>
        {state.status === "loading" && (
          <p className="text-sm text-slate-500">Loading…</p>
        )}
        {state.status === "error" && (
          <p className="text-sm text-red-600" role="alert">
            Could not load skills: {state.message}
          </p>
        )}
        {state.status === "ready" && state.skills.length === 0 && (
          <p className="text-sm text-slate-400">No skills yet.</p>
        )}
        {state.status === "ready" && state.skills.length > 0 && (
          <ul className="space-y-2">
            {state.skills.map((skill) => (
              <li
                key={skill.name}
                className="rounded-lg border border-slate-200 p-3 dark:border-slate-800"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-sm font-medium">{skill.name}</p>
                    <p className="truncate text-xs text-slate-500">
                      {skill.description || "(no description)"}
                    </p>
                  </div>
                  <button
                    onClick={() => void onRemove(skill.name)}
                    aria-label={`Remove ${skill.name}`}
                    className="shrink-0 text-xs text-red-600 hover:underline"
                  >
                    Remove
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
