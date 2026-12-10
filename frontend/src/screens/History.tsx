import { useCallback, useEffect, useState } from "react";
import { useI18n } from "../i18n";
import { api } from "../lib/api";
import { dayKey, formatDay } from "../lib/format";
import type { Tx, TxType } from "../types";
import { TxItem } from "../components/TxItem";
import { Card, Segmented } from "../components/ui";
import { Spinner } from "../components/Icons";

const PAGE = 30;

export function History({ refreshKey, onOpenTx, onError }: { refreshKey: number; onOpenTx: (tx: Tx) => void; onError: (e: unknown) => void }) {
  const { t, lang } = useI18n();
  const [filter, setFilter] = useState<"" | TxType>("");
  const [items, setItems] = useState<Tx[] | null>(null);
  const [total, setTotal] = useState(0);
  const [loadingMore, setLoadingMore] = useState(false);

  const load = useCallback(
    async (offset: number) => {
      const res = await api.listTx({ limit: PAGE, offset, type: filter });
      setTotal(res.total);
      setItems((prev) => (offset === 0 || !prev ? res.items : [...prev, ...res.items]));
    },
    [filter],
  );

  useEffect(() => {
    setItems(null);
    load(0).catch(onError);
  }, [load, refreshKey, onError]);

  const groups: { key: string; items: Tx[] }[] = [];
  for (const tx of items ?? []) {
    const key = dayKey(tx.occurred_at);
    const last = groups[groups.length - 1];
    if (last && last.key === key) last.items.push(tx);
    else groups.push({ key, items: [tx] });
  }

  return (
    <div className="space-y-4 pt-2">
      <h1 className="px-1 text-2xl font-extrabold tracking-tight">{t("tab_history")}</h1>
      <Segmented<"" | TxType>
        value={filter}
        onChange={setFilter}
        options={[
          { value: "", label: t("all") },
          { value: "kirim", label: t("income") },
          { value: "chiqim", label: t("expense") },
        ]}
      />
      {items === null ? (
        <div className="flex justify-center py-16 text-hint">
          <Spinner size={28} />
        </div>
      ) : items.length === 0 ? (
        <Card className="px-6 py-12 text-center">
          <div className="text-4xl">🧾</div>
          <div className="mt-2 font-semibold">{t("empty")}</div>
          <div className="mt-0.5 text-sm text-hint">{t("emptySub")}</div>
        </Card>
      ) : (
        <>
          {groups.map((g) => (
            <div key={g.key}>
              <div className="mb-1.5 px-1 text-xs font-semibold uppercase tracking-wide text-hint">
                {formatDay(g.items[0].occurred_at, lang, { today: t("today"), yesterday: t("yesterday") })}
              </div>
              <Card className="divide-y divide-line overflow-hidden py-1">
                {g.items.map((tx) => (
                  <TxItem key={tx.id} tx={tx} onClick={() => onOpenTx(tx)} />
                ))}
              </Card>
            </div>
          ))}
          {items.length < total && (
            <button
              onClick={async () => {
                setLoadingMore(true);
                await load(items.length).catch(onError);
                setLoadingMore(false);
              }}
              className="flex h-12 w-full items-center justify-center rounded-2xl bg-card text-sm font-semibold text-accent"
            >
              {loadingMore ? <Spinner /> : t("loadMore")}
            </button>
          )}
        </>
      )}
    </div>
  );
}
