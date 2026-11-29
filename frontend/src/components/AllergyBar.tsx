import { FormEvent, useState } from "react";

import { ApiError } from "../api/client";
import { preferencesApi } from "../api/endpoints";
import { useCustomer } from "../lib/customerStore";
import { Icon, inputClassName } from "./ui";

export default function AllergyBar() {
  const { preferences, allergens, setPreferences, refreshCart } = useCustomer();
  const [typedAllergy, setTypedAllergy] = useState("");
  const [error, setError] = useState<string | null>(null);
  const activeAllergies = preferences.filter((preference) => preference.type === "allergy");

  async function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const typed = typedAllergy.trim();
    const match = allergens.find((allergen) => allergen.name === typed || allergen.code === typed.toLowerCase());
    if (!match) {
      setError("اختر نوع حساسية من القائمة.");
      return;
    }
    setError(null);
    try {
      setPreferences(await preferencesApi.addAllergy(match.code));
      await refreshCart();
      setTypedAllergy("");
    } catch (addError) {
      setError(addError instanceof ApiError ? addError.message : "تعذّر حفظ الحساسية.");
    }
  }

  return (
    <section aria-label="الحساسية" className="bg-white border-b border-gray-200">
      <div className="max-w-container mx-auto px-4 py-2 flex flex-wrap items-center gap-2">
        <span className="text-caption-1 font-bold text-gray-700">
          <Icon name="fa-solid fa-shield-heart" className="text-primary-400" /> حساسيتي:
        </span>
        {activeAllergies.length === 0 && <span className="text-caption-1 text-gray-600">لا توجد</span>}
        {activeAllergies.map((allergy) => (
          <span
            key={allergy.id}
            className="inline-flex items-center gap-1 px-2 py-1 rounded-full bg-warning-400 text-warning-600 text-caption-1 font-bold"
          >
            <Icon name={allergy.allergen_icon ?? "fa-solid fa-circle-exclamation"} />
            {allergy.allergen_name ?? allergy.value}
          </span>
        ))}
        <form onSubmit={handleAdd} className="flex items-center gap-1 ms-auto">
          <input
            list="allergen-options"
            value={typedAllergy}
            onChange={(event) => setTypedAllergy(event.target.value)}
            placeholder="أضف حساسية..."
            aria-label="أضف حساسية"
            className={`${inputClassName} h-8 w-40 text-caption-1`}
          />
          <datalist id="allergen-options">
            {allergens.map((allergen) => (
              <option key={allergen.code} value={allergen.name} />
            ))}
          </datalist>
          <button
            type="submit"
            aria-label="إضافة"
            className="h-8 w-8 rounded-lg bg-primary-400 text-white hover:bg-primary-500 transition-colors"
          >
            <Icon name="fa-solid fa-plus" />
          </button>
        </form>
        {error && <p className="w-full text-caption-1 text-negative-500">{error}</p>}
      </div>
    </section>
  );
}
