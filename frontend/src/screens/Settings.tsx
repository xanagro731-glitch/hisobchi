import { useState, type ReactNode } from "react";
import { useI18n } from "../i18n";
import { api } from "../lib/api";
import { confirmDialog, openLink } from "../lib/telegram";
import type { Currency, Lang, User } from "../types";
import { Button, Card, Segmented, Switch } from "../components/ui";
import { BoltIcon, CoinIcon, CopyIcon, ExternalIcon, FlagIcon, GlobeIcon, RefreshIcon, SheetIcon } from "../components/Icons";

interface Props {
  user: User;
  onUser: (u: User) => void;
  onToast: (msg: string, kind?: "ok" | "error" | "info") => void;
  onError: (e: unknown) => void;
  onSynced: () => void;
}

function Row({ icon, title, sub, children }: { icon: ReactNode; title: string; sub?: string; children?: ReactNode }) {
  return (
    <div className="flex items-center gap-3 px-4 py-3.5">
      <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-accent-soft text-accent">{icon}</div>
      <div className="min-w-0 flex-1">
        <div className="text-[15px] font-semibold">{title}</div>
        {sub && <div className="text-xs text-hint">{sub}</div>}
      </div>
      {children}
    </div>
  );
}

export function Settings({ user, onUser, onToast, onError, onSynced }: Props) {
  const { t } = useI18n();
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState<"" | "connect" | "sync" | "disconnect">("");

  const patch = async (p: Partial<Pick<User, "language" | "currency" | "auto_save">>) => {
    onUser({ ...user, ...p }); // optimistic
    try {
      onUser(await api.updateMe(p));
    } catch (e) {
      onUser(user);
      onError(e);
    }
  };

  const copy = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      onToast(t("copied"), "ok");
    } catch {
      onToast(text, "info");
    }
  };

  const connect = async () => {
    setBusy("connect");
    try {
      const res = await api.connectSheet(url.trim());
      onUser(res.user);
      setUrl("");
      onToast(t("sheetsLinked", { n: res.exported }), "ok");
      onSynced();
    } catch (e) {
      onError(e);
    } finally {
      setBusy("");
    }
  };

  const sync = async () => {
    setBusy("sync");
    try {
      const res = await api.syncSheet();
      onToast(t("synced", { n: res.exported }), "ok");
      onSynced();
    } catch (e) {
      onError(e);
    } finally {
      setBusy("");
    }
  };

  const disconnect = async () => {
    if (!(await confirmDialog(t("sheetsDisconnectConfirm")))) return;
    setBusy("disconnect");
    try {
      onUser(await api.disconnectSheet());
    } catch (e) {
      onError(e);
    } finally {
      setBusy("");
    }
  };

  const activeSheetUrl = user.sheet_url || user.shared_sheet_url;

  return (
    <div className="space-y-4 pt-2">
      <h1 className="px-1 text-2xl font-extrabold tracking-tight">{t("settings")}</h1>

      <Card className="flex items-center gap-3.5 p-4">
        <div className="flex h-14 w-14 items-center justify-center rounded-full bg-gradient-to-br from-emerald-400 to-green-600 text-2xl font-bold text-white">
          {(user.first_name || "H").slice(0, 1).toUpperCase()}
        </div>
        <div className="min-w-0">
          <div className="truncate text-lg font-bold">{user.first_name || "—"}</div>
          <div className="truncate text-sm text-hint">{user.username ? `@${user.username}` : `ID ${user.id}`}</div>
        </div>
      </Card>

      <Card className="divide-y divide-line">
        <div className="px-4 py-3.5">
          <div className="mb-2.5 flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent-soft text-accent">
              <GlobeIcon size={18} />
            </div>
            <div className="text-[15px] font-semibold">{t("language")}</div>
          </div>
          <Segmented<Lang>
            value={user.language}
            onChange={(language) => patch({ language })}
            options={[
              { value: "uz", label: <><FlagIcon code="uz" size={16} /> O'zbek</> },
              { value: "ru", label: <><FlagIcon code="ru" size={16} /> Русский</> },
              { value: "en", label: <><FlagIcon code="en" size={16} /> English</> },
            ]}
          />
        </div>
        <div className="px-4 py-3.5">
          <div className="mb-2.5 flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent-soft text-accent">
              <CoinIcon size={18} />
            </div>
            <div className="text-[15px] font-semibold">{t("currency")}</div>
          </div>
          <Segmented<Currency>
            value={user.currency}
            onChange={(currency) => patch({ currency })}
            options={[
              { value: "UZS", label: "UZS · so'm" },
              { value: "USD", label: "USD · $" },
            ]}
          />
        </div>
        <Row icon={<BoltIcon size={18} />} title={t("autoSave")} sub={t("autoSaveSub")}>
          <Switch checked={user.auto_save} onChange={(auto_save) => patch({ auto_save })} />
        </Row>
      </Card>

      <Card className="p-4">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent-soft text-accent">
            <SheetIcon size={18} />
          </div>
          <div className="flex-1 text-[15px] font-semibold">{t("sheets")}</div>
          <span
            className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
              user.sheet_id ? "bg-accent-soft text-accent" : user.shared_sheet_url ? "bg-sky-500/10 text-sky-600" : "bg-bg text-hint"
            }`}
          >
            {user.sheet_id ? t("sheetsConnected") : user.shared_sheet_url ? t("sheetsShared") : t("sheetsNotConnected")}
          </span>
        </div>

        {!user.sheets_enabled ? (
          <div className="mt-3 rounded-xl bg-bg px-3 py-2.5 text-sm text-hint">{t("sheetsDisabled")}</div>
        ) : (
          <>
            {activeSheetUrl && (
              <div className="mt-3 grid grid-cols-2 gap-2">
                <Button variant="soft" onClick={() => openLink(activeSheetUrl)} className="h-11 text-sm">
                  <ExternalIcon size={16} /> {t("sheetsOpen")}
                </Button>
                <Button variant="soft" onClick={sync} loading={busy === "sync"} className="h-11 text-sm">
                  <RefreshIcon size={16} /> {t("syncNow")}
                </Button>
              </div>
            )}

            {!user.sheet_id && (
              <div className="mt-4 space-y-3">
                <ol className="space-y-2 text-sm">
                  {[t("sheetsStep1"), t("sheetsStep2"), t("sheetsStep3")].map((s, i) => (
                    <li key={i} className="flex gap-2.5">
                      <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-accent text-[11px] font-bold text-white">{i + 1}</span>
                      <span>{s}</span>
                    </li>
                  ))}
                </ol>
                {user.service_account_email && (
                  <button
                    onClick={() => copy(user.service_account_email!)}
                    className="flex w-full items-center gap-2 rounded-xl bg-bg px-3 py-2.5 text-left"
                  >
                    <span className="min-w-0 flex-1 truncate font-mono text-xs">{user.service_account_email}</span>
                    <CopyIcon size={16} className="shrink-0 text-accent" />
                  </button>
                )}
                <input
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder={t("sheetsUrlPh")}
                  className="h-12 w-full rounded-2xl border-2 border-transparent bg-bg px-4 text-sm outline-none focus:border-accent"
                />
                <Button onClick={connect} loading={busy === "connect"} disabled={url.trim().length < 20} className="w-full">
                  {t("sheetsConnect")}
                </Button>
              </div>
            )}

            {user.sheet_id && (
              <Button variant="ghost" onClick={disconnect} loading={busy === "disconnect"} className="mt-2 h-10 w-full text-sm text-danger">
                {t("sheetsDisconnect")}
              </Button>
            )}
          </>
        )}
      </Card>

      <div className="pb-2 text-center text-xs text-hint">Hisobchi · v1.0</div>
    </div>
  );
}
