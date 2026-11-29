import { useEffect, useState } from "react";

import { ApiError } from "../api/client";
import { cartApi } from "../api/endpoints";
import type { CartItem, PlacedOrder } from "../api/types";
import CustomerLayout from "../components/CustomerLayout";
import { Button, EmptyState, ErrorBanner, Icon, inputClassName, Spinner } from "../components/ui";
import { useCustomer } from "../lib/customerStore";
import { formatDate, formatPrice } from "../lib/format";
import { navigate } from "../lib/router";

function CartItemRow({ item, currency, onError }: { item: CartItem; currency: string | null; onError: (message: string) => void }) {
  const { setCart } = useCustomer();
  const [note, setNote] = useState(item.modification_note ?? "");

  useEffect(() => setNote(item.modification_note ?? ""), [item.modification_note]);

  async function run(action: () => Promise<Awaited<ReturnType<typeof cartApi.get>>>) {
    try {
      setCart(await action());
    } catch (error) {
      onError(error instanceof ApiError ? error.message : "تعذّر تحديث السلة.");
    }
  }

  return (
    <li className="bg-white rounded-lg shadow-sm p-3 flex gap-3">
      {item.image_url && <img src={item.image_url} alt="" className="w-20 h-20 rounded-lg object-cover shrink-0" />}
      <div className="flex-1 flex flex-col gap-2 min-w-0">
        <div className="flex items-start justify-between gap-2">
          <h3 className="text-body font-bold text-gray-1000">{item.dish_name}</h3>
          <span className="text-callout font-bold text-primary-400 whitespace-nowrap">
            {formatPrice(Number(item.unit_price) * item.quantity, currency)}
          </span>
        </div>
        {item.allergy_warnings.length > 0 && (
          <p className="text-caption-1 text-warning-600 bg-warning-400 rounded-lg px-2 py-1">
            <Icon name="fa-solid fa-triangle-exclamation" /> يحتوي على: {item.allergy_warnings.join("، ")}
          </p>
        )}
        <input
          value={note}
          onChange={(event) => setNote(event.target.value)}
          onBlur={() => note !== (item.modification_note ?? "") && run(() => cartApi.updateItem(item.id, { modification_note: note }))}
          placeholder="ملاحظة على الطبق (مثلًا: بدون بصل)"
          aria-label={`ملاحظة ${item.dish_name}`}
          maxLength={300}
          className={`${inputClassName} h-9 text-caption-1`}
        />
        <div className="flex items-center gap-2">
          <button
            type="button"
            aria-label="إنقاص"
            disabled={item.quantity <= 1}
            onClick={() => run(() => cartApi.updateItem(item.id, { quantity: item.quantity - 1 }))}
            className="h-8 w-8 rounded-lg border border-gray-300 disabled:text-gray-400"
          >
            <Icon name="fa-solid fa-minus" />
          </button>
          <span className="w-6 text-center text-footnote font-bold">{item.quantity}</span>
          <button
            type="button"
            aria-label="زيادة"
            onClick={() => run(() => cartApi.updateItem(item.id, { quantity: item.quantity + 1 }))}
            className="h-8 w-8 rounded-lg border border-gray-300"
          >
            <Icon name="fa-solid fa-plus" />
          </button>
          <Button variant="danger" className="ms-auto h-8" onClick={() => run(() => cartApi.removeItem(item.id))}>
            <Icon name="fa-solid fa-trash" /> حذف
          </Button>
        </div>
      </div>
    </li>
  );
}

export default function CartPage() {
  const { cart, setCart, refreshCart } = useCustomer();
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isPlacing, setIsPlacing] = useState(false);
  const [placedOrder, setPlacedOrder] = useState<PlacedOrder | null>(null);

  useEffect(() => setNotes(cart?.notes ?? ""), [cart?.notes]);

  async function handleCheckout() {
    setError(null);
    setIsPlacing(true);
    try {
      if (notes !== (cart?.notes ?? "")) {
        setCart(await cartApi.setNotes(notes));
      }
      setPlacedOrder(await cartApi.checkout());
      await refreshCart();
    } catch (checkoutError) {
      setError(checkoutError instanceof ApiError ? checkoutError.message : "تعذّر إتمام الطلب.");
    } finally {
      setIsPlacing(false);
    }
  }

  async function handleClear() {
    try {
      setCart(await cartApi.clear());
    } catch (clearError) {
      setError(clearError instanceof ApiError ? clearError.message : "تعذّر إفراغ السلة.");
    }
  }

  if (placedOrder) {
    return (
      <CustomerLayout>
        <section className="bg-white rounded-lg shadow-lg p-6 flex flex-col items-center gap-3 text-center">
          <Icon name="fa-solid fa-circle-check" className="text-large-title text-positive-500" />
          <h1 className="text-title-2 font-bold text-gray-1000">تم استلام طلبك</h1>
          <p className="text-body text-gray-700">
            الإجمالي {formatPrice(placedOrder.total, placedOrder.currency)} · {formatDate(placedOrder.placed_at)}
          </p>
          <div className="flex gap-2">
            <Button onClick={() => navigate("/profile")}>طلباتي</Button>
            <Button variant="outline" onClick={() => navigate("/")}>
              الرئيسية
            </Button>
          </div>
        </section>
      </CustomerLayout>
    );
  }

  return (
    <CustomerLayout restaurantId={cart?.restaurant_id ?? null}>
      <h1 className="text-title-2 font-bold text-gray-1000">السلة</h1>
      <ErrorBanner message={error} />
      {!cart && <Spinner />}
      {cart && cart.items.length === 0 && (
        <EmptyState icon="fa-solid fa-basket-shopping" title="سلتك فارغة">
          <Button onClick={() => navigate("/")}>تصفح المطاعم</Button>
        </EmptyState>
      )}
      {cart && cart.items.length > 0 && (
        <>
          <div className="flex items-center gap-3 bg-white rounded-lg shadow-sm p-3">
            {cart.restaurant_logo_url && <img src={cart.restaurant_logo_url} alt="" className="w-10 h-10 object-contain" />}
            <span className="text-body font-bold">{cart.restaurant_name}</span>
            <Button variant="danger" className="ms-auto" onClick={handleClear}>
              إفراغ السلة
            </Button>
          </div>
          <ul className="flex flex-col gap-3">
            {cart.items.map((item) => (
              <CartItemRow key={item.id} item={item} currency={cart.currency} onError={setError} />
            ))}
          </ul>
          <section className="bg-white rounded-lg shadow-sm p-4 flex flex-col gap-3">
            <label htmlFor="order-notes" className="text-body font-bold text-gray-1000">
              ملاحظات الطلب
            </label>
            <textarea
              id="order-notes"
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              maxLength={500}
              rows={2}
              className="w-full p-2 rounded-lg border border-gray-500 text-footnote focus:outline-none focus:border-primary-400"
            />
            <div className="flex items-center justify-between">
              <span className="text-body font-bold">الإجمالي</span>
              <span className="text-title-3 font-bold text-primary-400">{formatPrice(cart.subtotal, cart.currency)}</span>
            </div>
            <Button onClick={handleCheckout} disabled={isPlacing}>
              {isPlacing ? "جارٍ الطلب..." : "ادفع وأكمل الطلب"}
            </Button>
            <p className="text-caption-1 text-gray-600 text-center">نسخة تجريبية: يُسجَّل الطلب فقط دون دفع فعلي.</p>
          </section>
        </>
      )}
    </CustomerLayout>
  );
}
