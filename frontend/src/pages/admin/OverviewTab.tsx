import { useEffect, useState } from "react";

import { adminApi } from "../../api/endpoints";
import type { Overview } from "../../api/types";
import { ErrorBanner, Spinner } from "../../components/ui";
import { formatPrice } from "../../lib/format";

function StatTile({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="bg-white rounded-lg shadow-sm p-4 flex flex-col gap-1">
      <span className="text-caption-1 text-gray-700">{label}</span>
      <span className="text-title-2 font-bold text-gray-1000" dir="ltr">{value}</span>
      {hint && <span className="text-caption-1 text-gray-600">{hint}</span>}
    </div>
  );
}

export default function OverviewTab() {
  const [days, setDays] = useState(14);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setOverview(null);
    adminApi.overview(days).then(setOverview).catch(() => setError("تعذّر تحميل الأرقام."));
  }, [days]);

  if (error) return <ErrorBanner message={error} />;
  if (!overview) return <Spinner />;
  const traces = overview.traces;
  const rate = (count: number) => (traces.replies ? `${((count / traces.replies) * 100).toFixed(1)}%` : "—");

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-2">
        <label htmlFor="overview-days" className="text-footnote font-bold">الفترة</label>
        <select id="overview-days" value={days} onChange={(event) => setDays(Number(event.target.value))}
          className="h-9 px-2 rounded-lg border border-gray-500 text-footnote">
          {[1, 7, 14, 30, 90].map((value) => <option key={value} value={value}>آخر {value} يوم</option>)}
        </select>
      </div>

      <section aria-label="أداء الذكاء الاصطناعي" className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <StatTile label="ردود المساعد" value={String(traces.replies)} />
        <StatTile label="متوسط زمن الرد" value={traces.avg_latency_ms ? `${(Number(traces.avg_latency_ms) / 1000).toFixed(1)} s` : "—"}
          hint={traces.p95_latency_ms ? `p95: ${(Number(traces.p95_latency_ms) / 1000).toFixed(1)} s` : undefined} />
        <StatTile label="التكلفة" value={`$${Number(traces.cost_usd).toFixed(4)}`}
          hint={`${traces.prompt_tokens.toLocaleString("en")} in · ${traces.completion_tokens.toLocaleString("en")} out tokens`} />
        <StatTile label="رفض وكيل السلامة" value={String(traces.safety_rejections)} hint={`ردود مُعلَّمة: ${rate(traces.safety_flagged_replies)}`} />
        <StatTile label="ردود فيها أخطاء" value={String(traces.replies_with_errors)} hint={rate(traces.replies_with_errors)} />
        <StatTile label="ردود احتياطية" value={String(traces.fallback_replies)} hint={rate(traces.fallback_replies)} />
        {overview.business.map((row) => (
          <StatTile key={row.currency} label={`الطلبات (${row.currency})`} value={String(row.orders)}
            hint={`متوسط الفاتورة ${formatPrice(row.average_bill, row.currency)}`} />
        ))}
      </section>

      <section className="bg-white rounded-lg shadow-sm overflow-x-auto">
        <h2 className="text-body font-bold p-3">يوميًا</h2>
        <table className="w-full text-footnote">
          <thead className="bg-gray-100 text-gray-700">
            <tr>
              {["اليوم", "الردود", "متوسط الزمن", "التكلفة", "رفض السلامة", "أخطاء"].map((header) => (
                <th key={header} className="text-start p-3">{header}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {overview.daily.length === 0 && (
              <tr><td colSpan={6} className="p-3 text-gray-600">لا توجد ردود في هذه الفترة.</td></tr>
            )}
            {overview.daily.map((row) => (
              <tr key={row.day} className="border-t border-gray-200">
                <td className="p-3" dir="ltr">{row.day}</td>
                <td className="p-3">{row.replies}</td>
                <td className="p-3" dir="ltr">{row.avg_latency_ms ? `${(Number(row.avg_latency_ms) / 1000).toFixed(1)} s` : "—"}</td>
                <td className="p-3" dir="ltr">${Number(row.cost_usd).toFixed(4)}</td>
                <td className="p-3">{row.safety_rejections}</td>
                <td className="p-3">{row.errors}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
