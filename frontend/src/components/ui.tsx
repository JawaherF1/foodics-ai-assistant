import { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from "react";

type ButtonVariant = "primary" | "outline" | "ghost" | "danger";

const BUTTON_VARIANTS: Record<ButtonVariant, string> = {
  primary: "bg-primary-400 text-white shadow-md hover:bg-primary-500 disabled:bg-primary-200",
  outline:
    "border-2 border-primary-400 text-primary-400 hover:bg-primary-500 hover:border-primary-500 hover:text-white " +
    "disabled:border-primary-200 disabled:text-primary-200 disabled:hover:bg-transparent",
  ghost: "text-gray-1000 hover:bg-gray-100 disabled:text-gray-500",
  danger: "text-negative-500 hover:bg-negative-400 disabled:text-gray-500",
};

export function Button({
  variant = "primary",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant }) {
  return (
    <button
      type="button"
      className={`h-10 px-4 rounded-lg text-callout font-bold transition-colors disabled:cursor-not-allowed
                  inline-flex items-center justify-center gap-2 ${BUTTON_VARIANTS[variant]} ${className}`}
      {...props}
    />
  );
}

export const inputClassName =
  "w-full h-10 p-2 rounded-lg border border-gray-500 bg-white text-footnote text-gray-1000 " +
  "placeholder:text-gray-600 focus:outline-none focus:border-primary-400 transition-colors";

export function Field({
  id,
  label,
  ...inputProps
}: InputHTMLAttributes<HTMLInputElement> & { id: string; label: string }) {
  return (
    <div>
      <label htmlFor={id} className="block mb-2 text-body font-bold text-gray-1000">
        {label}
      </label>
      <input id={id} className={inputClassName} {...inputProps} />
    </div>
  );
}

export function Icon({ name, className = "" }: { name: string | null; className?: string }) {
  return <i aria-hidden="true" className={`${name ?? "fa-solid fa-utensils"} ${className}`} />;
}

export function ErrorBanner({ message }: { message: string | null }) {
  if (!message) {
    return null;
  }
  return (
    <p role="alert" className="rounded-lg bg-negative-400 text-negative-500 text-footnote px-3 py-2">
      {message}
    </p>
  );
}

export function WarningBanner({ children }: { children: ReactNode }) {
  return (
    <p role="status" className="rounded-lg bg-warning-400 text-warning-600 text-footnote px-3 py-2 flex gap-2 items-start">
      <Icon name="fa-solid fa-triangle-exclamation" className="mt-1" />
      <span>{children}</span>
    </p>
  );
}

export function Spinner({ label = "جارٍ التحميل..." }: { label?: string }) {
  return (
    <div role="status" className="flex items-center justify-center gap-2 py-10 text-gray-600 text-footnote">
      <Icon name="fa-solid fa-circle-notch" className="animate-spin text-primary-400" />
      {label}
    </div>
  );
}

export function EmptyState({ icon, title, children }: { icon: string; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center text-center gap-2 py-12 text-gray-600">
      <Icon name={icon} className="text-title-1 text-gray-400" />
      <p className="text-body font-bold text-gray-900">{title}</p>
      {children}
    </div>
  );
}

export function Wordmark() {
  return <span className="text-title-3 font-bold text-primary-400">فودكس</span>;
}
