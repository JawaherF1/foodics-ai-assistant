import { FormEvent, useEffect, useState } from "react";

import { ApiError } from "../../api/client";
import { adminApi } from "../../api/endpoints";
import type { AdminRestaurant, Cuisine } from "../../api/types";
import { Button, ErrorBanner, Field, Icon, inputClassName, Spinner } from "../../components/ui";

const COUNTRIES = [
  { code: "SA", name: "السعودية" },
  { code: "EG", name: "مصر" },
  { code: "KW", name: "الكويت" },
  { code: "AE", name: "الإمارات" },
];

export default function RestaurantsTab() {
  const [restaurants, setRestaurants] = useState<AdminRestaurant[] | null>(null);
  const [cuisines, setCuisines] = useState<Cuisine[]>([]);
  const [name, setName] = useState("");
  const [countryCode, setCountryCode] = useState("SA");
  const [cuisineId, setCuisineId] = useState("");
  const [logoUrl, setLogoUrl] = useState("");
  const [ownerName, setOwnerName] = useState("");
  const [ownerEmail, setOwnerEmail] = useState("");
  const [ownerPassword, setOwnerPassword] = useState("");
  const [created, setCreated] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    adminApi.restaurants().then(setRestaurants).catch(console.error);
    adminApi.cuisines().then((list) => {
      setCuisines(list);
      setCuisineId(list[0]?.id ?? "");
    }).catch(console.error);
  }, []);

  async function run(action: () => Promise<AdminRestaurant[]>) {
    setError(null);
    try {
      setRestaurants(await action());
      return true;
    } catch (actionError) {
      setError(actionError instanceof ApiError ? actionError.message : "تعذّر التنفيذ.");
      return false;
    }
  }

  async function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreated(null);
    if (ownerPassword.length < 8) {
      setError("كلمة مرور صاحب المطعم 8 أحرف على الأقل.");
      return;
    }
    const ok = await run(() =>
      adminApi.addRestaurant({
        name: name.trim(),
        country_code: countryCode,
        cuisine_id: cuisineId,
        logo_url: logoUrl.trim() || null,
        owner_name: ownerName.trim(),
        owner_email: ownerEmail.trim(),
        owner_password: ownerPassword,
      }),
    );
    if (ok) {
      setCreated(`تمت إضافة ${name.trim()}. يدخل صاحب المطعم بالبريد ${ownerEmail.trim()} وكلمة المرور التي حددتها.`);
      setName("");
      setLogoUrl("");
      setOwnerName("");
      setOwnerEmail("");
      setOwnerPassword("");
    }
  }

  async function handleDelete(restaurant: AdminRestaurant) {
    if (window.confirm(`حذف ${restaurant.name} وكل أطباقه وحساب صاحبه؟`)) {
      await run(() => adminApi.deleteRestaurant(restaurant.id));
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <form onSubmit={handleAdd} className="bg-white rounded-lg shadow-sm p-4 grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
        <h2 className="md:col-span-4 text-body font-bold">مطعم جديد</h2>
        <Field id="restaurant-name" label="اسم المطعم" value={name} onChange={(event) => setName(event.target.value)} />
        <label className="flex flex-col gap-2 text-body font-bold">
          الدولة
          <select value={countryCode} onChange={(event) => setCountryCode(event.target.value)} className={inputClassName}>
            {COUNTRIES.map((country) => <option key={country.code} value={country.code}>{country.name}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-2 text-body font-bold">
          النوع
          <select value={cuisineId} onChange={(event) => setCuisineId(event.target.value)} className={inputClassName}>
            {cuisines.map((cuisine) => <option key={cuisine.id} value={cuisine.id}>{cuisine.name}</option>)}
          </select>
        </label>
        <Field id="restaurant-logo" label="رابط الشعار" type="url" dir="ltr" value={logoUrl} onChange={(event) => setLogoUrl(event.target.value)} />
        <h2 className="md:col-span-4 text-body font-bold mt-2">حساب صاحب المطعم</h2>
        <Field id="owner-name" label="الاسم" value={ownerName} onChange={(event) => setOwnerName(event.target.value)} />
        <Field id="owner-email" label="البريد الإلكتروني" type="email" dir="ltr" autoComplete="off" value={ownerEmail} onChange={(event) => setOwnerEmail(event.target.value)} />
        <Field id="owner-password" label="كلمة المرور (8 أحرف على الأقل)" type="password" dir="ltr" autoComplete="new-password" value={ownerPassword} onChange={(event) => setOwnerPassword(event.target.value)} />
        <Button type="submit" disabled={!name.trim() || !cuisineId || !ownerName.trim() || !ownerEmail.trim() || !ownerPassword}>
          <Icon name="fa-solid fa-plus" /> إضافة المطعم والحساب
        </Button>
      </form>
      <ErrorBanner message={error} />
      {created && <p role="status" className="rounded-lg bg-positive-400 text-positive-500 text-footnote px-3 py-2">{created}</p>}
      {!restaurants ? <Spinner /> : (
        <div className="bg-white rounded-lg shadow-sm overflow-x-auto">
          <table className="w-full text-footnote">
            <thead className="bg-gray-100 text-gray-700">
              <tr>{["المطعم", "الدولة", "النوع", "الأطباق", "الطلبات", "صاحب المطعم", ""].map((header) => <th key={header} className="text-start p-3">{header}</th>)}</tr>
            </thead>
            <tbody>
              {restaurants.map((restaurant) => (
                <tr key={restaurant.id} className="border-t border-gray-200">
                  <td className="p-3 font-bold">{restaurant.name}</td>
                  <td className="p-3">{restaurant.country_code}</td>
                  <td className="p-3 text-gray-700">{restaurant.cuisine_name}</td>
                  <td className="p-3">{restaurant.dish_count}</td>
                  <td className="p-3">{restaurant.order_count}</td>
                  <td className="p-3 text-gray-700" dir="ltr">{restaurant.owner_emails.join(", ") || "—"}</td>
                  <td className="p-3">
                    <button type="button" onClick={() => handleDelete(restaurant)} className="text-negative-500 text-caption-1 font-bold">
                      <Icon name="fa-solid fa-trash" /> حذف
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
