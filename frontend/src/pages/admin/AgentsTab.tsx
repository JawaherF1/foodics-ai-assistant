import { useEffect, useState } from "react";

import { ApiError } from "../../api/client";
import { adminApi } from "../../api/endpoints";
import type { AgentSettingsView } from "../../api/types";
import { Button, ErrorBanner, inputClassName, Spinner } from "../../components/ui";
import { formatDate } from "../../lib/format";

const AGENT_LABELS: Record<string, string> = {
  chat: "وكيل المحادثة",
  safety: "وكيل السلامة",
  trend: "وكيل الترندات",
  segment: "تقارير الشرائح",
  manager: "وكيل المدير",
};

function AgentRow({ settings, onSaved }: { settings: AgentSettingsView; onSaved: (all: AgentSettingsView[]) => void }) {
  const [draft, setDraft] = useState(settings);
  const [error, setError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  useEffect(() => setDraft(settings), [settings]);

  async function save() {
    setError(null);
    setIsSaving(true);
    try {
      onSaved(await adminApi.updateAgentSettings(settings.agent, {
        model: draft.model.trim(),
        temperature: draft.temperature === "" ? null : draft.temperature,
        top_p: draft.top_p === "" ? null : draft.top_p,
        max_tokens: draft.max_tokens,
        summaries_count: draft.summaries_count,
      }));
    } catch (saveError) {
      setError(saveError instanceof ApiError ? saveError.message : "تعذّر الحفظ.");
    } finally {
      setIsSaving(false);
    }
  }

  const numberInput = (label: string, value: string | number | null, onChange: (value: string) => void, step: string) => (
    <label className="flex flex-col gap-1 text-caption-1 font-bold text-gray-700">
      {label}
      <input type="number" step={step} dir="ltr" value={value ?? ""} onChange={(event) => onChange(event.target.value)} className={`${inputClassName} h-9`} />
    </label>
  );

  return (
    <article className="bg-white rounded-lg shadow-sm p-4 flex flex-col gap-3">
      <header className="flex items-center justify-between gap-2">
        <h3 className="text-body font-bold">{AGENT_LABELS[settings.agent] ?? settings.agent}</h3>
        <span className="text-caption-1 text-gray-600">
          آخر تعديل: {settings.updated_by === "admin" ? "الأدمن" : "المدير"} · {formatDate(settings.updated_at)}
        </span>
      </header>
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <label className="flex flex-col gap-1 text-caption-1 font-bold text-gray-700 col-span-2 md:col-span-1">
          الموديل
          <input dir="ltr" value={draft.model} onChange={(event) => setDraft({ ...draft, model: event.target.value })} className={`${inputClassName} h-9`} />
        </label>
        {numberInput("temperature", draft.temperature, (value) => setDraft({ ...draft, temperature: value }), "0.05")}
        {numberInput("top_p", draft.top_p, (value) => setDraft({ ...draft, top_p: value }), "0.05")}
        {numberInput("max tokens", draft.max_tokens, (value) => setDraft({ ...draft, max_tokens: value ? Number(value) : null }), "100")}
        {numberInput("عدد الملخصات", draft.summaries_count, (value) => setDraft({ ...draft, summaries_count: Number(value || 0) }), "1")}
      </div>
      <ErrorBanner message={error} />
      <Button className="self-start" onClick={save} disabled={isSaving}>{isSaving ? "جارٍ الحفظ..." : "حفظ"}</Button>
    </article>
  );
}

export default function AgentsTab() {
  const [settings, setSettings] = useState<AgentSettingsView[] | null>(null);
  useEffect(() => {
    adminApi.agentSettings().then(setSettings).catch(console.error);
  }, []);
  if (!settings) return <Spinner />;
  return (
    <div className="flex flex-col gap-3">
      <p className="text-footnote text-gray-700">
        تعديلاتك تُطبَّق فورًا دون إعادة نشر، ولا يتجاوزها وكيل المدير. البرومبتات في تبويب «البرومبتات».
      </p>
      {settings.map((row) => <AgentRow key={row.agent} settings={row} onSaved={setSettings} />)}
    </div>
  );
}
