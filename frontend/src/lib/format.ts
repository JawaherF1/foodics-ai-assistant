const CURRENCY_LABELS: Record<string, string> = {
  SAR: "ر.س",
  EGP: "ج.م",
  KWD: "د.ك",
  AED: "د.إ",
};

export function formatPrice(amount: string | number, currency: string | null): string {
  const value = Number(amount);
  const formatted = Number.isInteger(value) ? value.toString() : value.toFixed(2);
  return `${formatted} ${currency ? (CURRENCY_LABELS[currency] ?? currency) : ""}`.trim();
}

export function formatDate(isoDate: string | null): string {
  if (!isoDate) {
    return "";
  }
  return new Intl.DateTimeFormat("ar", { dateStyle: "medium", timeStyle: "short", numberingSystem: "latn" }).format(
    new Date(isoDate),
  );
}
