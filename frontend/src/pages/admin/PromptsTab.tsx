import { useEffect, useState } from "react";

import { ApiError } from "../../api/client";
import { adminApi } from "../../api/endpoints";
import type { PromptView } from "../../api/types";
import { Button, ErrorBanner, Spinner } from "../../components/ui";
import { formatDate } from "../../lib/format";

export default function PromptsTab() {
  const [names, setNames] = useState<string[]>([]);
  const [selected, setSelected] = useState<string>("");
  const [prompt, setPrompt] = useState<PromptView | null>(null);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    adminApi.prompts().then((list) => {
      setNames(list);
      setSelected(list.includes("chat_agent.md") ? "chat_agent.md" : list[0] ?? "");
    }).catch(console.error);
  }, []);

  useEffect(() => {
    if (!selected) return;
    setPrompt(null);
    adminApi.prompt(selected).then((view) => {
      setPrompt(view);
      setDraft(view.content ?? "");
    }).catch(console.error);
  }, [selected]);

  async function run(action: () => Promise<PromptView>, message: string) {
    setError(null);
    setNotice(null);
    try {
      const view = await action();
      setPrompt(view);
      setDraft(view.content ?? "");
      setNotice(message);
    } catch (actionError) {
      setError(actionError instanceof ApiError ? actionError.message : "تعذّر التنفيذ.");
    }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_20rem]">
      <section className="bg-white rounded-lg shadow-sm p-4 flex flex-col gap-3">
        <div className="flex items-center gap-2">
          <label htmlFor="prompt-name" className="text-footnote font-bold">الملف</label>
          <select id="prompt-name" value={selected} onChange={(event) => setSelected(event.target.value)} dir="ltr"
            className="h-9 px-2 rounded-lg border border-gray-500 text-footnote">
            {names.map((name) => <option key={name} value={name}>{name}</option>)}
          </select>
        </div>
        {!prompt ? <Spinner /> : (
          <>
            <textarea value={draft} onChange={(event) => setDraft(event.target.value)} dir="auto" rows={22}
              aria-label={`محتوى ${selected}`}
              className="w-full p-3 rounded-lg border border-gray-500 font-mono text-caption-1 leading-5 focus:outline-none focus:border-primary-400" />
            <ErrorBanner message={error} />
            {notice && <p role="status" className="rounded-lg bg-positive-400 text-positive-500 text-footnote px-3 py-2">{notice}</p>}
            <Button className="self-start" disabled={draft === (prompt.content ?? "") || !draft.trim()}
              onClick={() => run(() => adminApi.savePrompt(selected, draft), "تم الحفظ كتعديل من الأدمن.")}>
              حفظ (commit كأدمن)
            </Button>
          </>
        )}
      </section>
      <section className="bg-white rounded-lg shadow-sm p-4 flex flex-col gap-2">
        <h2 className="text-body font-bold">السجل</h2>
        {prompt?.history.length === 0 && <p className="text-footnote text-gray-600">لا يوجد سجل.</p>}
        <ol className="flex flex-col gap-2">
          {prompt?.history.map((commit, index) => (
            <li key={commit.sha} className="border-t border-gray-200 pt-2 flex flex-col gap-1">
              <span className="text-caption-1 font-bold">{commit.author === "manager" ? "المدير" : "الأدمن"} · <span dir="ltr">{commit.sha.slice(0, 8)}</span></span>
              <span className="text-caption-1 text-gray-700">{commit.message}</span>
              <span className="text-caption-2 text-gray-600">{formatDate(commit.committed_at)}</span>
              {index < (prompt?.history.length ?? 0) - 1 && (
                <button type="button" className="self-start text-caption-1 text-negative-500 underline underline-offset-2"
                  onClick={() => run(() => adminApi.rollbackPrompt(selected, commit.sha), `تم التراجع عن ${commit.sha.slice(0, 8)}.`)}>
                  تراجع عن هذا التغيير
                </button>
              )}
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
