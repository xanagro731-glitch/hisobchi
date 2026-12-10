import { useEffect, type ReactNode } from "react";
import { haptic, useBackButton } from "../lib/telegram";
import { CloseIcon, Spinner } from "./Icons";
import type { Category } from "../types";

export const CATEGORY_STYLE: Record<Category, { emoji: string; bg: string }> = {
  food: { emoji: "🍽️", bg: "bg-orange-500/12" },
  transport: { emoji: "🚕", bg: "bg-sky-500/12" },
  salary: { emoji: "💼", bg: "bg-emerald-500/12" },
  sales: { emoji: "🛍️", bg: "bg-violet-500/12" },
  other: { emoji: "📦", bg: "bg-slate-500/12" },
};

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-3xl bg-card shadow-[0_1px_2px_rgba(15,23,42,0.04)] ${className}`}>{children}</div>;
}

export function Button({
  children,
  onClick,
  variant = "primary",
  disabled,
  loading,
  className = "",
  type = "button",
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: "primary" | "soft" | "danger" | "ghost";
  disabled?: boolean;
  loading?: boolean;
  className?: string;
  type?: "button" | "submit";
}) {
  const styles = {
    primary: "bg-accent text-white active:bg-accent-strong shadow-[0_6px_16px_-6px_rgba(22,163,74,0.6)]",
    soft: "bg-accent-soft text-accent",
    danger: "bg-danger-soft text-danger",
    ghost: "bg-transparent text-hint",
  }[variant];
  return (
    <button
      type={type}
      disabled={disabled || loading}
      onClick={() => {
        haptic.light();
        onClick?.();
      }}
      className={`flex h-13 items-center justify-center gap-2 rounded-2xl px-5 text-[15px] font-semibold transition active:scale-[0.98] disabled:opacity-50 ${styles} ${className}`}
    >
      {loading ? <Spinner /> : children}
    </button>
  );
}

export function Segmented<T extends string>({
  value,
  options,
  onChange,
}: {
  value: T;
  options: { value: T; label: ReactNode; activeClass?: string }[];
  onChange: (v: T) => void;
}) {
  return (
    <div className="flex rounded-2xl bg-bg p-1">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            onClick={() => {
              if (!active) haptic.select();
              onChange(o.value);
            }}
            className={`flex h-10 flex-1 items-center justify-center gap-1.5 rounded-xl text-sm font-semibold transition ${
              active ? o.activeClass ?? "bg-card text-ink shadow-sm" : "text-hint"
            }`}
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

export function Switch({ checked, onChange }: { checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => {
        haptic.select();
        onChange(!checked);
      }}
      className={`relative h-7 w-12 shrink-0 rounded-full transition ${checked ? "bg-accent" : "bg-line"}`}
    >
      <span className={`absolute top-0.5 h-6 w-6 rounded-full bg-white shadow transition-all ${checked ? "left-[22px]" : "left-0.5"}`} />
    </button>
  );
}

export function BottomSheet({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode }) {
  useBackButton(open, onClose);
  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prev;
    };
  }, [open]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-40 flex items-end justify-center">
      <div className="animate-fade absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="animate-sheet safe-bottom relative max-h-[92vh] w-full max-w-lg overflow-y-auto rounded-t-[28px] bg-card px-5 pb-5 pt-3">
        <div className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-line" />
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-bold">{title}</h2>
          <button onClick={onClose} className="flex h-9 w-9 items-center justify-center rounded-full bg-bg text-hint" aria-label="close">
            <CloseIcon size={18} />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Toast({ message, kind }: { message: string; kind: "ok" | "error" | "info" }) {
  const color = kind === "error" ? "bg-danger text-white" : kind === "ok" ? "bg-ink text-card" : "bg-ink text-card";
  return (
    <div className="safe-top pointer-events-none fixed left-1/2 top-3 z-50 w-[calc(100%-32px)] max-w-md -translate-x-1/2">
      <div className={`animate-toast mt-2 rounded-2xl px-4 py-3 text-center text-sm font-medium shadow-lg ${color}`}>{message}</div>
    </div>
  );
}
