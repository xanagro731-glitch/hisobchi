import type { Currency, Lang } from "../types";

const UZS_UNIT: Record<Lang, string> = { uz: "so'm", ru: "сум", en: "UZS" };

export function groupDigits(n: number, fractionDigits = 0): string {
  const fixed = Math.abs(n).toFixed(fractionDigits);
  const [int, frac] = fixed.split(".");
  const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return frac && Number(frac) !== 0 ? `${grouped}.${frac}` : grouped;
}

export function formatMoney(amount: number, currency: Currency, lang: Lang, sign: "" | "+" | "-" = ""): string {
  const prefix = sign || (amount < 0 ? "-" : "");
  if (currency === "USD") return `${prefix}$${groupDigits(amount, 2).replace(/ /g, ",")}`;
  return `${prefix}${groupDigits(amount, Number.isInteger(amount) ? 0 : 2)} ${UZS_UNIT[lang]}`;
}

/** "2 500 000" / "12.5" -> number */
export function parseAmount(text: string): number {
  const cleaned = text.replace(/[\s\u00a0]/g, "").replace(",", ".");
  const n = Number(cleaned);
  return Number.isFinite(n) ? n : 0;
}

/** Live formatting for the amount input (keeps one decimal separator, max 2 decimals). */
export function formatAmountInput(text: string): string {
  let s = text.replace(/[^\d.,]/g, "").replace(",", ".");
  const dot = s.indexOf(".");
  if (dot !== -1) s = s.slice(0, dot + 1) + s.slice(dot + 1).replace(/\./g, "").slice(0, 2);
  const [int, frac] = s.split(".");
  const intClean = int.replace(/^0+(?=\d)/, "");
  const grouped = intClean.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return frac !== undefined ? `${grouped}.${frac}` : grouped;
}

const pad = (n: number) => String(n).padStart(2, "0");

export function toInputDateTime(d: Date | string | null | undefined): string {
  if (typeof d === "string") return d.slice(0, 16);
  const x = d ?? new Date();
  return `${x.getFullYear()}-${pad(x.getMonth() + 1)}-${pad(x.getDate())}T${pad(x.getHours())}:${pad(x.getMinutes())}`;
}

const LOCALE: Record<Lang, string> = { uz: "uz-UZ", ru: "ru-RU", en: "en-GB" };

/** Server sends naive local wall-clock ISO strings ("2026-12-08T09:30:00"). */
export function parseLocal(iso: string): Date {
  const [d, t = "00:00"] = iso.split("T");
  const [y, m, day] = d.split("-").map(Number);
  const [hh, mm] = t.split(":").map(Number);
  return new Date(y, m - 1, day, hh || 0, mm || 0);
}

export function dayKey(iso: string): string {
  return iso.slice(0, 10);
}

export function formatDay(iso: string, lang: Lang, labels: { today: string; yesterday: string }): string {
  const d = parseLocal(iso);
  const today = new Date();
  const y = new Date();
  y.setDate(today.getDate() - 1);
  const same = (a: Date, b: Date) => a.toDateString() === b.toDateString();
  if (same(d, today)) return labels.today;
  if (same(d, y)) return labels.yesterday;
  const months: Record<Lang, string[]> = {
    uz: ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"],
    ru: ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
    en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
  };
  const yearPart = d.getFullYear() !== today.getFullYear() ? ` ${d.getFullYear()}` : "";
  const sep = lang === "uz" ? "-" : " ";
  return `${d.getDate()}${sep}${months[lang][d.getMonth()]}${yearPart}`;
}

export function formatTime(iso: string): string {
  return iso.slice(11, 16);
}

export function formatDateTime(iso: string, lang: Lang): string {
  return parseLocal(iso).toLocaleString(LOCALE[lang], { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}
