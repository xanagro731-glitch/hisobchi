import { useState } from "react";
import { useI18n } from "../i18n";
import type { Summary, Tx, User } from "../types";
import { BalanceCard } from "../components/BalanceCard";
import { VoiceRecorder } from "../components/VoiceRecorder";
import { TxItem } from "../components/TxItem";
import { Card } from "../components/ui";
import { PlusIcon, SendIcon, Spinner } from "../components/Icons";

interface Props {
  user: User;
  summary: Summary | null;
  recent: Tx[] | null;
  busy: boolean;
  onVoice: (blob: Blob) => void;
  onText: (text: string) => Promise<boolean>;
  onError: (msg: string) => void;
  onAdd: () => void;
  onOpenTx: (tx: Tx) => void;
  onSeeAll: () => void;
}

export function Home({ user, summary, recent, busy, onVoice, onText, onError, onAdd, onOpenTx, onSeeAll }: Props) {
  const { t } = useI18n();
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);

  const sendText = async () => {
    const value = text.trim();
    if (!value || sending) return;
    setSending(true);
    try {
      if (await onText(value)) setText("");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between px-1 pt-2">
        <div>
          <div className="text-xs font-medium text-hint">{t("appName")}</div>
          <div className="text-xl font-extrabold tracking-tight">{t("hello", { name: user.first_name || "👋" })}</div>
        </div>
        <div className="flex h-11 w-11 items-center justify-center rounded-full bg-accent-soft text-lg font-bold text-accent">
          {(user.first_name || "H").slice(0, 1).toUpperCase()}
        </div>
      </div>

      <BalanceCard summary={summary} />

      <Card className="px-4 pb-4 pt-3">
        <VoiceRecorder busy={busy} onRecorded={onVoice} onError={onError} />
        {!user.ai_enabled && <div className="mb-3 rounded-xl bg-amber-500/10 px-3 py-2 text-center text-xs font-medium text-amber-600">{t("aiOff")}</div>}
        <div className="flex gap-2">
          <div className="flex h-12 flex-1 items-center rounded-2xl bg-bg pl-4 pr-1.5">
            <input
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && sendText()}
              placeholder={t("typePlaceholder")}
              disabled={busy || !user.ai_enabled}
              className="min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-hint"
            />
            {text.trim() && (
              <button onClick={sendText} className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent text-white" aria-label="send">
                {sending ? <Spinner size={16} /> : <SendIcon size={16} />}
              </button>
            )}
          </div>
          <button
            onClick={onAdd}
            className="flex h-12 shrink-0 items-center gap-1.5 rounded-2xl bg-accent-soft px-4 text-sm font-semibold text-accent active:scale-[0.98]"
          >
            <PlusIcon size={18} strokeWidth={2.6} />
            <span>{t("addManual")}</span>
          </button>
        </div>
      </Card>

      <div>
        <div className="mb-2 flex items-center justify-between px-1">
          <h3 className="text-[17px] font-bold">{t("recent")}</h3>
          {recent && recent.length > 0 && (
            <button onClick={onSeeAll} className="text-sm font-semibold text-accent">
              {t("seeAll")}
            </button>
          )}
        </div>
        <Card className="overflow-hidden py-1">
          {recent === null ? (
            <div className="space-y-3 p-4">
              {[0, 1, 2].map((i) => (
                <div key={i} className="h-11 animate-pulse rounded-2xl bg-bg" />
              ))}
            </div>
          ) : recent.length === 0 ? (
            <div className="px-6 py-10 text-center">
              <div className="text-4xl">🧾</div>
              <div className="mt-2 font-semibold">{t("empty")}</div>
              <div className="mt-0.5 text-sm text-hint">{t("emptySub")}</div>
            </div>
          ) : (
            <div className="divide-y divide-line">
              {recent.map((tx) => (
                <TxItem key={tx.id} tx={tx} onClick={() => onOpenTx(tx)} />
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
