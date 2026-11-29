import { FormEvent, useState } from "react";

import { ApiError } from "../api/client";
import { authApi } from "../api/endpoints";
import { Button, ErrorBanner, Field, WarningBanner, Wordmark } from "../components/ui";
import { navigate } from "../lib/router";
import { useSession } from "../lib/session";

export default function VerifyOtpPage() {
  const { setUser } = useSession();
  const params = new URLSearchParams(window.location.search);
  const email = params.get("email") ?? "";
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(
    params.get("failed") ? "تعذّر إرسال الرمز. اضغط إعادة الإرسال بعد قليل." : `أرسلنا رمزًا من 6 أرقام إلى ${email}`,
  );
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      setUser(await authApi.verifyOtp(email, code.trim()));
      navigate("/");
    } catch (verifyError) {
      setError(verifyError instanceof ApiError ? verifyError.message : "تعذّر التحقق.");
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleResend() {
    setError(null);
    try {
      const result = await authApi.resendOtp(email);
      setInfo(result.otp_sent ? "أرسلنا رمزًا جديدًا." : "تعذّر إرسال الرمز. حاول لاحقًا.");
    } catch (resendError) {
      setError(resendError instanceof ApiError ? resendError.message : "تعذّر الإرسال.");
    }
  }

  return (
    <main className="min-h-screen flex flex-col items-center justify-center gap-6 bg-gray-100 px-4 py-12">
      <Wordmark />
      <section className="w-full max-w-sm bg-white rounded-lg shadow-lg p-6">
        <h1 className="text-title-3 font-bold text-gray-1000 mb-4">تفعيل الحساب</h1>
        {info && <WarningBanner>{info}</WarningBanner>}
        <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4 mt-4">
          <Field
            id="otp"
            label="رمز التفعيل"
            inputMode="numeric"
            dir="ltr"
            maxLength={6}
            autoComplete="one-time-code"
            value={code}
            onChange={(event) => setCode(event.target.value.replace(/\D/g, ""))}
            placeholder="000000"
          />
          <ErrorBanner message={error} />
          <Button type="submit" disabled={isSubmitting || code.length !== 6}>
            {isSubmitting ? "جارٍ التحقق..." : "تفعيل"}
          </Button>
          <Button variant="ghost" onClick={handleResend}>
            إعادة إرسال الرمز
          </Button>
        </form>
      </section>
    </main>
  );
}
