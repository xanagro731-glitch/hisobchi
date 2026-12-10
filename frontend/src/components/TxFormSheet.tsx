import { useEffect, useRef, useState } from "react";
import { useI18n } from "../i18n";
import { formatAmountInput, parseAmount, toInputDateTime } from "../lib/format";
import { confirmDialog, haptic } from "../lib/telegram";
import { CATEGORIES, type Category, type Currency, type TxDraft, type TxType } from "../types";
import { ArrowDownIcon, ArrowUpIcon, TrashIcon } from "./Icons";
import { BottomSheet, Button, CATEGORY_STYLE, Segmented } from "./ui";

export type FormMode = "new" | "edit" | "confirm";

export interface FormState {
  mode: FormMode;
  initial: Partial<TxDraft>;
  txId?: number;
  transcript?: string;
}

interface Props {
  state: FormState | null;
  defaultCurrency: Currency;
  onClose: () => void;
  onSubmit: (draft: TxDraft, state: FormState) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
}

export function TxFormSheet({ state, defaultCurrency, onClose, onSubmit, onDelete }: Props) {
  const { t } = useI18n();
  const [type, setType] = useState<TxType>("chiqim");
  const [amount, setAmount] = useState("");
  const [currency, setCurrency] = useState<Currency>(defaultCurrency);
  const [category, setCategory] = useState<Category>("other");
  const [description, setDescription] = useState("");
  const [date, setDate] = useState(toInputDateTime(null));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const amountRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!state) return;
    const i = state.initial;
    setType(i.type ?? "chiqim");
    setAmount(i.amount ? formatAmountInput(String(i.amount)) : "");
    setCurrency(i.currency ?? defaultCurrency);
    setCategory(i.category ?? "other");
    setDescription(i.description ?? "");
    setDate(toInputDateTime(i.occurred_at ?? null));
    setError("");
    setSaving(false);
    if (state.mode === "new") setTimeout(() => amountRef.current?.focus(), 300);
  }, [state, defaultCurrency]);

  if (!state) return null;

  const title = state.mode === "new" ? t("newTx") : state.mode === "edit" ? t("editTx") : t("confirmTx");

  const submit = async () => {
    const value = parseAmount(amount);
    if (!value || value <= 0) {
      setError(t("amountRequired"));
      haptic.error();
      amountRef.current?.focus();
      return;
    }
    setSaving(true);
    try {
      await onSubmit(
        {
          type,
          amount: value,
          currency,
          category,
          description: description.trim(),
          occurred_at: date ? `${date}:00` : null,
          source: state.initial.source ?? "app",
        },
        state,
      );
    } catch {
      setSaving(false);
    }
  };

  const remove = async () => {
    if (!state.txId) return;
    if (!(await confirmDialog(t("deleteConfirm")))) return;
    setSaving(true);
    try {
      await onDelete(state.txId);
    } catch {
      setSaving(false);
    }
  };

  return (
    <BottomSheet open onClose={onClose} title={title}>
      {state.transcript && (
        <div className="mb-4 rounded-2xl bg-accent-soft px-4 py-3">
          <div className="text-[11px] font-semibold uppercase tracking-wide text-accent">🎙 {t("heard")}</div>
          <div className="mt-0.5 text-sm italic">“{state.transcript}”</div>
        </div>
      )}

      <Segmented<TxType>
        value={type}
        onChange={setType}
        options={[
          {
            value: "chiqim",
            label: (
              <>
                <ArrowUpIcon size={16} strokeWidth={2.6} /> {t("expense")}
              </>
            ),
            activeClass: "bg-danger text-white shadow-sm",
          },
          {
            value: "kirim",
            label: (
              <>
                <ArrowDownIcon size={16} strokeWidth={2.6} /> {t("income")}
              </>
            ),
            activeClass: "bg-accent text-white shadow-sm",
          },
        ]}
      />

      <label className="mt-4 block text-xs font-semibold text-hint">{t("amount")}</label>
      <div className={`mt-1.5 flex items-center rounded-2xl border-2 bg-bg px-4 transition ${error ? "border-danger" : "border-transparent focus-within:border-accent"}`}>
        <input
          ref={amountRef}
          inputMode="decimal"
          value={amount}
          onChange={(e) => {
            setAmount(formatAmountInput(e.target.value));
            setError("");
          }}
          placeholder="0"
          className="num h-14 min-w-0 flex-1 bg-transparent text-2xl font-bold outline-none placeholder:text-hint/50"
        />
        <div className="flex gap-1">
          {(["UZS", "USD"] as Currency[]).map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => setCurrency(c)}
              className={`h-8 rounded-lg px-2.5 text-xs font-bold transition ${currency === c ? "bg-ink text-card" : "text-hint"}`}
            >
              {c}
            </button>
          ))}
        </div>
      </div>
      {error && <div className="mt-1 text-xs font-medium text-danger">{error}</div>}

      <label className="mt-4 block text-xs font-semibold text-hint">{t("category")}</label>
      <div className="no-scrollbar -mx-5 mt-1.5 flex gap-2 overflow-x-auto px-5 pb-1">
        {CATEGORIES.map((c) => (
          <button
            key={c}
            type="button"
            onClick={() => {
              haptic.select();
              setCategory(c);
            }}
            className={`flex h-10 shrink-0 items-center gap-1.5 rounded-xl px-3.5 text-sm font-semibold transition ${
              category === c ? "bg-accent text-white" : "bg-bg text-ink"
            }`}
          >
            <span>{CATEGORY_STYLE[c].emoji}</span>
            {t(`cat_${c}`)}
          </button>
        ))}
      </div>

      <label className="mt-4 block text-xs font-semibold text-hint">{t("note")}</label>
      <input
        value={description}
        maxLength={255}
        onChange={(e) => setDescription(e.target.value)}
        placeholder={t("notePh")}
        className="mt-1.5 h-12 w-full rounded-2xl border-2 border-transparent bg-bg px-4 text-[15px] outline-none focus:border-accent"
      />

      <label className="mt-4 block text-xs font-semibold text-hint">{t("date")}</label>
      <input
        type="datetime-local"
        value={date}
        onChange={(e) => setDate(e.target.value)}
        className="mt-1.5 h-12 w-full rounded-2xl border-2 border-transparent bg-bg px-4 text-[15px] outline-none focus:border-accent"
      />

      <div className="mt-6 flex gap-2.5">
        {state.mode === "edit" && state.txId ? (
          <Button variant="danger" onClick={remove} disabled={saving} className="w-14 px-0">
            <TrashIcon size={20} />
          </Button>
        ) : (
          <Button variant="soft" onClick={onClose} disabled={saving} className="flex-1">
            {t("cancel")}
          </Button>
        )}
        <Button onClick={submit} loading={saving} className="flex-[2]">
          {t("save")}
        </Button>
      </div>
    </BottomSheet>
  );
}
