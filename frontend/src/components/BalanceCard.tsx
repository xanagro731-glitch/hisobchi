import { useI18n } from "../i18n";
import { formatMoney } from "../lib/format";
import type { Summary } from "../types";
import { ArrowDownIcon, ArrowUpIcon } from "./Icons";

export function BalanceCard({ summary }: { summary: Summary | null }) {
  const { t, lang } = useI18n();
  const cur = summary?.currency ?? "UZS";
  const others = Object.entries(summary?.by_currency ?? {}).filter(([c]) => c !== cur);
  return (
    <div className="relative overflow-hidden rounded-[28px] bg-gradient-to-br from-emerald-500 via-green-600 to-emerald-700 p-5 text-white shadow-[0_18px_40px_-18px_rgba(22,163,74,0.8)]">
      <div className="pointer-events-none absolute -right-10 -top-12 h-40 w-40 rounded-full bg-white/10" />
      <div className="pointer-events-none absolute -bottom-16 -left-8 h-40 w-40 rounded-full bg-white/5" />
      <div className="relative">
        <div className="text-sm font-medium text-white/80">{t("balance")}</div>
        <div className="num mt-1 text-[34px] font-extrabold leading-tight tracking-tight">
          {summary ? formatMoney(summary.balance, cur, lang) : <span className="inline-block h-9 w-44 animate-pulse rounded-xl bg-white/20" />}
        </div>
        {others.map(([c, v]) => (
          <div key={c} className="num mt-0.5 text-sm text-white/80">
            {t("otherCurrency", { cur: c })}: {formatMoney(v.balance, c as Summary["currency"], lang)}
          </div>
        ))}
        <div className="mt-4 grid grid-cols-2 gap-2.5">
          <div className="rounded-2xl bg-white/15 p-3 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-xs font-medium text-white/85">
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white/25">
                <ArrowDownIcon size={12} strokeWidth={3} />
              </span>
              {t("income")} · {t("thisMonth")}
            </div>
            <div className="num mt-1 truncate text-[17px] font-bold">+{formatMoney(summary?.month_income ?? 0, cur, lang)}</div>
          </div>
          <div className="rounded-2xl bg-white/15 p-3 backdrop-blur-sm">
            <div className="flex items-center gap-1.5 text-xs font-medium text-white/85">
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white/25">
                <ArrowUpIcon size={12} strokeWidth={3} />
              </span>
              {t("expense")} · {t("thisMonth")}
            </div>
            <div className="num mt-1 truncate text-[17px] font-bold">-{formatMoney(summary?.month_expense ?? 0, cur, lang)}</div>
          </div>
        </div>
      </div>
    </div>
  );
}
