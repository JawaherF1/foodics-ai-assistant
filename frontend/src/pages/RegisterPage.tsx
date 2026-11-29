import { FormEvent, useEffect, useState } from "react";

import { ApiError } from "../api/client";
import { authApi, metaApi } from "../api/endpoints";
import type { Allergen, Country } from "../api/types";
import { Button, ErrorBanner, Field, Icon, inputClassName, Wordmark } from "../components/ui";
import { navigate } from "../lib/router";

export default function RegisterPage() {
  const [countries, setCountries] = useState<Country[]>([]);
  const [allergens, setAllergens] = useState<Allergen[]>([]);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [gender, setGender] = useState<"male" | "female" | "">("");
  const [birthDate, setBirthDate] = useState("");
  const [countryCode, setCountryCode] = useState("");
  const [selectedAllergens, setSelectedAllergens] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    metaApi.countries().then(setCountries).catch(console.error);
    metaApi.allergens().then(setAllergens).catch(console.error);
  }, []);

  function toggleAllergen(code: string) {
    setSelectedAllergens((current) => (current.includes(code) ? current.filter((value) => value !== code) : [...current, code]));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!gender || !countryCode || !birthDate) {
      setError("أكمل كل الحقول.");
      return;
    }
    if (password.length < 8) {
      setError("كلمة المرور 8 أحرف على الأقل.");
      return;
    }
    setError(null);
    setIsSubmitting(true);
    try {
      const result = await authApi.register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        gender,
        birth_date: birthDate,
        country_code: countryCode,
        allergen_codes: selectedAllergens,
      });
      navigate(`/verify?email=${encodeURIComponent(result.email)}${result.otp_sent ? "" : "&failed=1"}`);
    } catch (registerError) {
      setError(registerError instanceof ApiError ? registerError.message : "تعذّر إنشاء الحساب.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen flex flex-col items-center justify-center gap-6 bg-gray-100 px-4 py-12">
      <Wordmark />
      <section className="w-full max-w-lg bg-white rounded-lg shadow-lg p-6">
        <h1 className="text-title-3 font-bold text-gray-1000 mb-6">إنشاء حساب جديد</h1>
        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
          <Field id="full-name" label="الاسم" value={fullName} onChange={(event) => setFullName(event.target.value)} autoComplete="name" />
          <Field id="email" label="البريد الإلكتروني" type="email" dir="ltr" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" />
          <Field id="password" label="كلمة المرور" type="password" dir="ltr" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="new-password" />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label htmlFor="gender" className="block mb-2 text-body font-bold text-gray-1000">الجنس</label>
              <select id="gender" value={gender} onChange={(event) => setGender(event.target.value as "male" | "female")} className={inputClassName}>
                <option value="">اختر</option>
                <option value="female">أنثى</option>
                <option value="male">ذكر</option>
              </select>
            </div>
            <Field id="birth-date" label="تاريخ الميلاد" type="date" value={birthDate} onChange={(event) => setBirthDate(event.target.value)} />
          </div>

          <div>
            <label htmlFor="country" className="block mb-2 text-body font-bold text-gray-1000">الدولة</label>
            <select id="country" value={countryCode} onChange={(event) => setCountryCode(event.target.value)} className={inputClassName}>
              <option value="">اختر الدولة</option>
              {countries.map((country) => (
                <option key={country.code} value={country.code}>{country.name}</option>
              ))}
            </select>
          </div>

          <fieldset>
            <legend className="mb-2 text-body font-bold text-gray-1000">هل لديك حساسية؟</legend>
            <div className="grid grid-cols-3 gap-2">
              {allergens.map((allergen) => {
                const isSelected = selectedAllergens.includes(allergen.code);
                return (
                  <button
                    key={allergen.code}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => toggleAllergen(allergen.code)}
                    className={`py-2 rounded-lg flex flex-col items-center gap-1 text-caption-1 font-bold border transition-colors
                      ${isSelected ? "bg-warning-400 border-warning-500 text-warning-600" : "bg-white border-gray-200 text-gray-900 hover:bg-gray-100"}`}
                  >
                    <Icon name={allergen.icon ?? "fa-solid fa-circle-exclamation"} className="text-title-3" />
                    {allergen.name}
                  </button>
                );
              })}
            </div>
          </fieldset>

          <ErrorBanner message={error} />
          <Button type="submit" disabled={isSubmitting || !fullName || !email || !password}>
            {isSubmitting ? "جارٍ الإنشاء..." : "إنشاء الحساب"}
          </Button>
        </form>
        <p className="mt-4 text-footnote text-gray-700 text-center">
          لديك حساب؟{" "}
          <button type="button" onClick={() => navigate("/login")} className="text-primary-400 font-bold underline underline-offset-2">
            سجّل الدخول
          </button>
        </p>
      </section>
    </main>
  );
}
