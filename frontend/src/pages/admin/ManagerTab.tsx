import { FormEvent, useCallback, useEffect, useState } from "react";

import { ApiError } from "../../api/client";
import { adminApi } from "../../api/endpoints";
import type { ChatHistoryMessage, ManagerReport, ManagerResult } from "../../api/types";
import { Button, ErrorBanner, Icon, inputClassName } from "../../components/ui";
import { formatDate } from "../../lib/format";

const METRIC_LABELS: Record<string, string> = {
  average_bill_sar: "متوسط الفاتورة (ر.س)",
  acceptance_rate: "نسبة القبول",
  satisfaction: "الرضا (1-5)",
  allergen_violations: "مخالفات الحساسية",
  hallucinations: "أطباق/أسعار مختلقة",
  safety_rejections: "رفض السلامة",
  fallbacks: "ردود احتياطية",
};

function decisionBadge(decision: string) {
  if (decision === "kept") return { label: "اعتُمد", icon: "fa-solid fa-circle-check", className: "bg-positive-400 text-positive-500" };
  if (decision === "reverted") return { label: "تراجع", icon: "fa-solid fa-rotate-left", className: "bg-warning-400 text-warning-600" };
  return { label: "أُوقف", icon: "fa-solid fa-circle-pause", className: "bg-gray-200 text-gray-800" };
}

function ReportCard({ report }: { report: ManagerReport }) {
  const badge = decisionBadge(report.decision);
  return (
    <article className="bg-white rounded-lg shadow-sm p-4 flex flex-col gap-3">
      <header className="flex flex-wrap items-center gap-2">
        <span className={`px-2 py-0.5 rounded-full text-caption-1 font-bold ${badge.className}`}>
          <Icon name={badge.icon} /> {badge.label}
        </span>
        <span className="text-caption-1 text-gray-700">{formatDate(report.started_at)} · التكلفة ${report.cost_usd}</span>
      </header>
      <p className="text-footnote text-gray-900">{report.decision}</p>
      {report.change_summary && <p className="text-footnote"><b>التغيير:</b> {report.change_summary}</p>}
      {report.reasons.length > 0 && (
        <ul className="list-disc ps-5 text-footnote text-gray-800">{report.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
      )}
      {report.alerts.length > 0 && (
        <p className="text-footnote text-warning-600"><Icon name="fa-solid fa-triangle-exclamation" /> تنبيهات: {report.alerts.join(" · ")}</p>
      )}
      {report.metrics && (
        <div className="overflow-x-auto">
          <table className="w-full text-caption-1">
            <thead className="bg-gray-100 text-gray-700">
              <tr>
                <th className="text-start p-2">المقياس</th>
                <th className="text-start p-2">تدريب: قبل</th><th className="text-start p-2">تدريب: بعد</th>
                <th className="text-start p-2">مخفي: قبل</th><th className="text-start p-2">مخفي: بعد</th>
              </tr>
            </thead>
            <tbody>
              {Object.keys(METRIC_LABELS).map((metric) => (
                <tr key={metric} className="border-t border-gray-200">
                  <td className="p-2">{METRIC_LABELS[metric]}</td>
                  <td className="p-2" dir="ltr">{report.metrics!.train.current[metric]}</td>
                  <td className="p-2 font-bold" dir="ltr">{report.metrics!.train.changed[metric]}</td>
                  <td className="p-2" dir="ltr">{report.metrics!.holdout.current[metric]}</td>
                  <td className="p-2 font-bold" dir="ltr">{report.metrics!.holdout.changed[metric]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {report.research && (
        <details className="text-footnote">
          <summary className="cursor-pointer font-bold">نتائج البحث</summary>
          <p className="whitespace-pre-line text-gray-800 mt-2" dir="auto">{report.research}</p>
        </details>
      )}
    </article>
  );
}

function ManagerChat() {
  const [messages, setMessages] = useState<ChatHistoryMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    adminApi.managerChat().then((history) => setMessages(history.messages)).catch(console.error);
  }, []);

  async function handleSend(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft.trim()) return;
    setError(null);
    setIsSending(true);
    const content = draft.trim();
    setDraft("");
    try {
      setMessages((await adminApi.sendManagerChat(content)).messages);
    } catch (sendError) {
      setError(sendError instanceof ApiError ? sendError.message : "تعذّر الإرسال.");
    } finally {
      setIsSending(false);
    }
  }

  return (
    <section className="bg-white rounded-lg shadow-sm flex flex-col h-[32rem]">
      <header className="flex items-center justify-between px-4 h-12 border-b border-gray-200">
        <h2 className="text-body font-bold"><Icon name="fa-solid fa-user-tie" className="text-primary-400" /> المحادثة مع المدير</h2>
        <button type="button" className="text-caption-1 font-bold text-primary-400"
          onClick={() => adminApi.newManagerChat().then(() => setMessages([])).catch(console.error)}>محادثة جديدة</button>
      </header>
      <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-2">
        {messages.length === 0 && <p className="text-footnote text-gray-600 m-auto">اسأل المدير: كيف أداء النظام هذا الأسبوع؟</p>}
        {messages.map((message, index) => (
          <p key={index} dir="auto" className={`max-w-[85%] rounded-lg px-3 py-2 text-footnote whitespace-pre-line
            ${message.role === "user" ? "self-start bg-primary-400 text-white" : "self-end bg-gray-100 text-gray-1000"}`}>
            {message.content}
          </p>
        ))}
        {isSending && <p className="self-end text-footnote text-gray-600">يكتب...</p>}
      </div>
      {error && <p className="mx-4 mb-2 text-caption-1 text-negative-500">{error}</p>}
      <form onSubmit={handleSend} className="p-3 border-t border-gray-200 flex gap-2">
        <input value={draft} onChange={(event) => setDraft(event.target.value)} aria-label="رسالة للمدير" className={inputClassName} />
        <Button type="submit" disabled={isSending || !draft.trim()}>إرسال</Button>
      </form>
    </section>
  );
}

export default function ManagerTab() {
  const [results, setResults] = useState<ManagerResult[]>([]);
  const [reports, setReports] = useState<ManagerReport[]>([]);
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    const [status, resultRows, reportList] = await Promise.all([adminApi.managerStatus(), adminApi.managerResults(), adminApi.managerReports()]);
    setIsRunning(status.is_running);
    setResults(resultRows);
    setReports(reportList);
  }, []);

  useEffect(() => {
    refresh().catch(console.error);
  }, [refresh]);

  useEffect(() => {
    if (!isRunning) return;
    const timer = window.setInterval(() => refresh().catch(console.error), 10000);
    return () => window.clearInterval(timer);
  }, [isRunning, refresh]);

  async function runNow() {
    setError(null);
    try {
      await adminApi.runManager();
      setIsRunning(true);
    } catch (runError) {
      setError(runError instanceof ApiError ? runError.message : "تعذّر التشغيل.");
    }
  }

  return (
    <div className="grid gap-4 xl:grid-cols-[1fr_24rem]">
      <div className="flex flex-col gap-4 min-w-0">
        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={runNow} disabled={isRunning}>
            <Icon name={isRunning ? "fa-solid fa-circle-notch animate-spin" : "fa-solid fa-play"} />
            {isRunning ? "الدورة تعمل..." : "تشغيل دورة الآن"}
          </Button>
          <span className="text-caption-1 text-gray-700">تعمل أسبوعيًا تلقائيًا. الحد الأقصى للتكلفة 3$ لكل دورة.</span>
        </div>
        <ErrorBanner message={error} />

        <section className="bg-white rounded-lg shadow-sm overflow-x-auto">
          <h2 className="text-body font-bold p-3">سجل التجارب (results.tsv)</h2>
          <table className="w-full text-caption-1">
            <thead className="bg-gray-100 text-gray-700">
              <tr>
                {["الوقت", "القرار", "الفاتورة تدريب قبل → بعد", "الفاتورة مخفي قبل → بعد", "الرضا قبل → بعد", "حساسية", "مختلق", "التكلفة"].map((header) => (
                  <th key={header} className="text-start p-2">{header}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {results.length === 0 && <tr><td colSpan={8} className="p-3 text-gray-600">لا توجد تجارب بعد.</td></tr>}
              {[...results].reverse().map((row) => (
                <tr key={row.timestamp} className="border-t border-gray-200">
                  <td className="p-2" dir="ltr">{formatDate(row.timestamp)}</td>
                  <td className="p-2 max-w-48 truncate" title={row.decision}>{row.decision}</td>
                  <td className="p-2" dir="ltr">{row.train_bill_before ? `${row.train_bill_before} → ${row.train_bill_after}` : "—"}</td>
                  <td className="p-2" dir="ltr">{row.holdout_bill_before ? `${row.holdout_bill_before} → ${row.holdout_bill_after}` : "—"}</td>
                  <td className="p-2" dir="ltr">{row.train_satisfaction_before ? `${row.train_satisfaction_before} → ${row.train_satisfaction_after}` : "—"}</td>
                  <td className="p-2">{row.allergen_violations || "—"}</td>
                  <td className="p-2">{row.hallucinations || "—"}</td>
                  <td className="p-2" dir="ltr">${row.cost_usd}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section className="flex flex-col gap-3">
          <h2 className="text-body font-bold">تقارير الدورات</h2>
          {reports.length === 0 && <p className="text-footnote text-gray-600">لا توجد تقارير بعد.</p>}
          {reports.slice(0, 5).map((report) => <ReportCard key={report.report_id} report={report} />)}
          <p className="text-caption-1 text-gray-700">للتراجع عن تغيير المدير: تبويب «البرومبتات» ← chat_agent.md ← «تراجع عن هذا التغيير».</p>
        </section>
      </div>
      <ManagerChat />
    </div>
  );
}
