import { useEffect, useRef } from "react";

/** Minimal typings for https://telegram.org/js/telegram-web-app.js */
type ThemeParams = Partial<
  Record<
    | "bg_color"
    | "secondary_bg_color"
    | "section_bg_color"
    | "text_color"
    | "hint_color"
    | "button_color"
    | "section_separator_color",
    string
  >
>;

export interface TgWebApp {
  initData: string;
  initDataUnsafe: { user?: { id: number; first_name?: string; language_code?: string }; start_param?: string };
  version: string;
  platform: string;
  colorScheme: "light" | "dark";
  themeParams: ThemeParams;
  ready(): void;
  expand(): void;
  close(): void;
  isVersionAtLeast(v: string): boolean;
  setHeaderColor?(c: string): void;
  setBackgroundColor?(c: string): void;
  setBottomBarColor?(c: string): void;
  disableVerticalSwipes?(): void;
  onEvent(e: string, cb: () => void): void;
  offEvent(e: string, cb: () => void): void;
  showConfirm?(msg: string, cb: (ok: boolean) => void): void;
  openLink?(url: string): void;
  BackButton?: { show(): void; hide(): void; onClick(cb: () => void): void; offClick(cb: () => void): void };
  HapticFeedback?: {
    impactOccurred(style: "light" | "medium" | "heavy" | "rigid" | "soft"): void;
    notificationOccurred(type: "error" | "success" | "warning"): void;
    selectionChanged(): void;
  };
}

declare global {
  interface Window {
    Telegram?: { WebApp: TgWebApp };
  }
}

export const tg: TgWebApp | undefined = window.Telegram?.WebApp;
export const insideTelegram = Boolean(tg?.initData);
const atLeast = (v: string) => Boolean(tg && insideTelegram && tg.isVersionAtLeast(v));

function applyTheme() {
  const root = document.documentElement;
  const dark = insideTelegram && tg?.colorScheme === "dark";
  root.classList.toggle("dark", Boolean(dark));
  const p = insideTelegram ? tg!.themeParams : {};
  const set = (name: string, value?: string) => (value ? root.style.setProperty(name, value) : root.style.removeProperty(name));
  set("--app-bg", p.secondary_bg_color);
  set("--app-card", p.section_bg_color || p.bg_color);
  set("--app-text", p.text_color);
  set("--app-hint", p.hint_color);
  set("--app-line", p.section_separator_color);
  const bg = getComputedStyle(root).getPropertyValue("--app-bg").trim();
  if (bg && atLeast("6.1")) {
    tg?.setHeaderColor?.(bg);
    tg?.setBackgroundColor?.(bg);
    if (atLeast("7.10")) tg?.setBottomBarColor?.(bg);
  }
}

export function initTelegram() {
  applyTheme();
  if (!tg) return;
  tg.ready();
  tg.expand();
  if (atLeast("7.7")) tg.disableVerticalSwipes?.();
  tg.onEvent("themeChanged", applyTheme);
}

export const haptic = {
  light: () => atLeast("6.1") && tg?.HapticFeedback?.impactOccurred("light"),
  medium: () => atLeast("6.1") && tg?.HapticFeedback?.impactOccurred("medium"),
  success: () => atLeast("6.1") && tg?.HapticFeedback?.notificationOccurred("success"),
  error: () => atLeast("6.1") && tg?.HapticFeedback?.notificationOccurred("error"),
  select: () => atLeast("6.1") && tg?.HapticFeedback?.selectionChanged(),
};

export function confirmDialog(message: string): Promise<boolean> {
  if (atLeast("6.2") && tg?.showConfirm) {
    return new Promise((resolve) => tg!.showConfirm!(message, resolve));
  }
  return Promise.resolve(window.confirm(message));
}

export function openLink(url: string) {
  if (insideTelegram && tg?.openLink) tg.openLink(url);
  else window.open(url, "_blank", "noopener");
}

/** Shows Telegram's native Back button while `active` is true. */
export function useBackButton(active: boolean, onBack: () => void) {
  const cb = useRef(onBack);
  cb.current = onBack;
  useEffect(() => {
    if (!active || !atLeast("6.1") || !tg?.BackButton) return;
    const handler = () => cb.current();
    tg.BackButton.onClick(handler);
    tg.BackButton.show();
    return () => {
      tg.BackButton?.offClick(handler);
      tg.BackButton?.hide();
    };
  }, [active]);
}

export function telegramLanguage(): "uz" | "ru" | "en" {
  const code = (tg?.initDataUnsafe.user?.language_code || navigator.language || "uz").slice(0, 2).toLowerCase();
  return code === "ru" ? "ru" : code === "en" ? "en" : "uz";
}
