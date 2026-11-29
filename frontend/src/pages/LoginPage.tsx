import { FormEvent, useState } from "react";

import { ApiError } from "../api/client";
import { authApi } from "../api/endpoints";
import { Button, ErrorBanner, Field, Wordmark } from "../components/ui";
import { navigate } from "../lib/router";
import { useSession } from "../lib/session";

export default function LoginPage() {
  const { setUser } = useSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMessage(null);
    setIsSubmitting(true);
    try {
      setUser(await authApi.login(email.trim(), password));
      navigate("/");
    } catch (error) {
      if (error instanceof ApiError && error.code === "email_not_verified") {
        navigate(`/verify?email=${encodeURIComponent(email.trim())}`);
        return;
      }
      setErrorMessage(error instanceof ApiError ? error.message : "حدث خطأ غير متوقع.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen flex flex-col items-center justify-center gap-6 bg-gray-100 px-4 py-12">
      <Wordmark />
      <section className="w-full max-w-sm bg-white rounded-lg shadow-lg p-6">
        <h1 className="text-title-3 font-bold text-gray-1000 mb-6">تسجيل الدخول إلى حسابك</h1>
        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
          <Field
            id="email"
            label="البريد الإلكتروني"
            type="email"
            dir="ltr"
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="name@example.com"
          />
          <Field
            id="password"
            label="كلمة المرور"
            type="password"
            dir="ltr"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          <ErrorBanner message={errorMessage} />
          <Button type="submit" disabled={isSubmitting || !email || !password}>
            {isSubmitting ? "جارٍ الدخول..." : "دخول"}
          </Button>
        </form>
        <p className="mt-4 text-footnote text-gray-700 text-center">
          ليس لديك حساب؟{" "}
          <button type="button" onClick={() => navigate("/register")} className="text-primary-400 font-bold underline underline-offset-2">
            أنشئ حسابًا
          </button>
        </p>
      </section>
    </main>
  );
}
