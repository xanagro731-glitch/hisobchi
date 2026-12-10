import { useI18n } from "../i18n";
import { formatMoney, formatTime } from "../lib/format";
import type { Tx } from "../types";
import { CATEGORY_STYLE } from "./ui";

export function TxItem({ tx, onClick }: { tx: Tx; onClick: () => void }) {
  const { t, lang } = useI18n();
  const style = CATEGORY_STYLE[tx.category] ?? CATEGORY_STYLE.other;
  const income = tx.type === "kirim";
  return (
    <button type="button" onClick={onClick} className="flex w-full items-center gap-3 px-4 py-3 text-left transition active:bg-bg">
      <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl text-xl ${style.bg}`}>{style.emoji}</div>
      <div className="min-w-0 flex-1">
        <div className="truncate text-[15px] font-semibold">{tx.description || t(`cat_${tx.category}`)}</div>
        <div className="mt-0.5 flex items-center gap-1.5 truncate text-xs text-hint">
          <span>{t(`cat_${tx.category}`)}</span>
          <span>·</span>
          <span>{formatTime(tx.occurred_at)}</span>
          <span>·</span>
          <span>{t(`src_${tx.source}`)}</span>
          {!tx.synced && <span title={t("notSynced")} className="h-1.5 w-1.5 rounded-full bg-amber-400" />}
        </div>
      </div>
      <div className={`num shrink-0 text-[15px] font-bold ${income ? "text-accent" : "text-ink"}`}>
        {formatMoney(tx.amount, tx.currency, lang, income ? "+" : "-")}
      </div>
    </button>
  );
}
