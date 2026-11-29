import { useEffect, useState } from "react";

import { ApiError } from "../api/client";
import { cartApi, preferencesApi } from "../api/endpoints";
import type { PastOrder } from "../api/types";
import CustomerLayout from "../components/CustomerLayout";
import { EmptyState, ErrorBanner, Icon, Spinner } from "../components/ui";
import { useCustomer } from "../lib/customerStore";
import { formatDate, formatPrice } from "../lib/format";
import { useSession } from "../lib/session";

const PREFERENCE_LABELS: Record<string, string> = {
  allergy: "حساسية",
  like: "يحب",
  dislike: "لا يحب",
  diet: "نظام غذائي",
  budget: "الميزانية",
};

const STATUS_LABELS: Record<string, string> = {
  placed: "تم الطلب",
  preparing: "قيد التحضير",
  completed: "مكتمل",
  cancelled: "ملغي",
};

export default function ProfilePage() {
  const { user } = useSession();
  const { preferences, setPreferences, refreshCart } = useCustomer();
  const [orders, setOrders] = useState<PastOrder[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    cartApi.orders().then(setOrders).catch(() => setOrders([]));
  }, []);

  async function handleDeactivate(preferenceId: string) {
    try {
      setPreferences(await preferencesApi.deactivate(preferenceId));
      await refreshCart();
    } catch (deactivateError) {
      setError(deactivateError instanceof ApiError ? deactivateError.message : "تعذّر التحديث.");
    }
  }

  return (
    <CustomerLayout>
      <section className="bg-white rounded-lg shadow-sm p-4 flex items-center gap-3">
        <span className="w-12 h-12 rounded-full bg-primary-tint text-primary-400 inline-flex items-center justify-center text-title-3">
          <Icon name="fa-solid fa-user" />
        </span>
        <div>
          <h1 className="text-title-3 font-bold text-gray-1000">{user?.full_name}</h1>
          <p className="text-footnote text-gray-600" dir="ltr">
            {user?.email}
          </p>
        </div>
      </section>

      <section className="bg-white rounded-lg shadow-sm p-4 flex flex-col gap-3">
        <h2 className="text-title-3 font-bold text-gray-1000">تفضيلاتي</h2>
        <ErrorBanner message={error} />
        {preferences.length === 0 && <p className="text-footnote text-gray-600">لا توجد تفضيلات محفوظة بعد.</p>}
        <ul className="flex flex-wrap gap-2">
          {preferences.map((preference) => (
            <li
              key={preference.id}
              className="inline-flex items-center gap-2 rounded-full bg-gray-100 px-3 py-1 text-caption-1"
            >
              <span className="font-bold text-gray-700">{PREFERENCE_LABELS[preference.type]}:</span>
              <span>{preference.allergen_name ?? preference.value}</span>
              <button
                type="button"
                onClick={() => handleDeactivate(preference.id)}
                aria-label={`إلغاء ${preference.value}`}
                className="text-gray-600 hover:text-negative-500"
              >
                <Icon name="fa-solid fa-xmark" />
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="flex flex-col gap-3">
        <h2 className="text-title-3 font-bold text-gray-1000">طلباتي السابقة</h2>
        {!orders && <Spinner />}
        {orders?.length === 0 && <EmptyState icon="fa-solid fa-receipt" title="لا توجد طلبات بعد" />}
        {orders?.map((order) => (
          <article key={order.id} className="bg-white rounded-lg shadow-sm p-4 flex flex-col gap-2">
            <div className="flex items-center gap-3">
              {order.restaurant_logo_url && <img src={order.restaurant_logo_url} alt="" className="w-10 h-10 object-contain" />}
              <div className="flex-1">
                <h3 className="text-body font-bold">{order.restaurant_name}</h3>
                <p className="text-caption-1 text-gray-600">{formatDate(order.placed_at)}</p>
              </div>
              <span className="px-2 py-0.5 rounded-full text-caption-1 bg-positive-400 text-positive-500">
                {STATUS_LABELS[order.status] ?? order.status}
              </span>
            </div>
            <ul className="text-footnote text-gray-800">
              {order.items.map((item, index) => (
                <li key={index}>
                  {item.quantity} × {item.dish_name}
                  {item.modification_note && <span className="text-gray-600"> ({item.modification_note})</span>}
                </li>
              ))}
            </ul>
            <p className="text-callout font-bold text-primary-400 text-end">{formatPrice(order.total, order.currency)}</p>
          </article>
        ))}
      </section>
    </CustomerLayout>
  );
}
