import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { I18nContext, makeT } from "./i18n";
import { api, ApiError } from "./lib/api";
import { extensionFor, toWav } from "./lib/audio";
import { haptic, insideTelegram, telegramLanguage } from "./lib/telegram";
import type { ParseResponse, Summary, Tx, TxDraft, User } from "./types";
import { Onboarding } from "./screens/Onboarding";
import { Home } from "./screens/Home";
import { History } from "./screens/History";
import { Settings } from "./screens/Settings";
import { TxFormSheet, type FormState } from "./components/TxFormSheet";
import { Button, Toast } from "./components/ui";
import { HomeIcon, ListIcon, SettingsIcon, Spinner } from "./components/Icons";

type Tab = "home" | "history" | "settings";
type ToastState = { msg: string; kind: "ok" | "error" | "info"; id: number } | null;

function readDraftFromUrl(): Partial<TxDraft> | null {
  const raw = new URLSearchParams(window.location.search).get("draft");
  if (!raw) return null;
  try {
    const b64 = raw.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (raw.length % 4)) % 4);
    const json = new TextDecoder().decode(Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)));
    return JSON.parse(json) as Partial<TxDraft>;
  } catch {
    return null;
  } finally {
    const url = new URL(window.location.href);
    url.searchParams.delete("draft");
    window.history.replaceState(null, "", url.toString());
  }
}

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "unauthorized" | "error">("loading");
  const [tab, setTab] = useState<Tab>(() => {
    const p = new URLSearchParams(window.location.search).get("tab");
    return p === "history" || p === "settings" ? p : "home";
  });
  const [summary, setSummary] = useState<Summary | null>(null);
  const [recent, setRecent] = useState<Tx[] | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [form, setForm] = useState<FormState | null>(null);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState<ToastState>(null);
  const toastTimer = useRef(0);

  const lang = user?.language ?? telegramLanguage();
  const t = useMemo(() => makeT(lang), [lang]);
  const i18n = useMemo(() => ({ lang, t }), [lang, t]);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const showToast = useCallback((msg: string, kind: "ok" | "error" | "info" = "info") => {
    window.clearTimeout(toastTimer.current);
    setToast({ msg, kind, id: Date.now() });
    toastTimer.current = window.setTimeout(() => setToast(null), 2800);
  }, []);

  const handleError = useCallback(
    (e: unknown) => {
      haptic.error();
      if (e instanceof ApiError) {
        if (e.status === 0) return showToast(t("network"), "error");
        return showToast(e.message || t("error"), "error");
      }
      showToast(t("error"), "error");
    },
    [showToast, t],
  );

  const bump = useCallback(() => setRefreshKey((k) => k + 1), []);

  // ---- boot ---------------------------------------------------------------
  const boot = useCallback(async () => {
    setStatus("loading");
    try {
      setUser(await api.me());
      setStatus("ready");
    } catch (e) {
      setStatus(e instanceof ApiError && e.status === 401 ? "unauthorized" : "error");
    }
  }, []);

  useEffect(() => {
    void boot();
  }, [boot]);

  // ---- dashboard data -------------------------------------------------------
  useEffect(() => {
    if (status !== "ready" || !user?.onboarded) return;
    Promise.all([api.summary(), api.listTx({ limit: 5 })])
      .then(([s, list]) => {
        setSummary(s);
        setRecent(list.items);
      })
      .catch(handleError);
  }, [status, user?.onboarded, user?.currency, refreshKey, handleError]);

  // ---- "Edit" deep link from the bot chat ----------------------------------
  useEffect(() => {
    if (status !== "ready" || !user?.onboarded) return;
    const draft = readDraftFromUrl();
    if (draft) setForm({ mode: "confirm", initial: { ...draft, source: draft.source ?? "bot" } });
  }, [status, user?.onboarded]);

  // ---- AI parsing -----------------------------------------------------------
  const handleParse = useCallback(
    (res: ParseResponse) => {
      if (res.saved) {
        haptic.success();
        showToast(`${t("saved")} · ${res.transcript || ""}`.trim(), "ok");
        bump();
      } else if (res.draft) {
        haptic.success();
        setForm({ mode: "confirm", initial: res.draft, transcript: res.transcript });
      } else {
        haptic.error();
        showToast(res.transcript ? `${t("notTx")}: “${res.transcript}”` : t("notTx"), "info");
      }
    },
    [bump, showToast, t],
  );

  const onVoice = useCallback(
    async (blob: Blob) => {
      setBusy(true);
      try {
        let audio = blob;
        try {
          audio = await toWav(blob);
        } catch {
          /* send the original container if decoding is not supported */
        }
        handleParse(await api.parseVoice(audio, `voice.${extensionFor(audio.type)}`));
      } catch (e) {
        handleError(e);
      } finally {
        setBusy(false);
      }
    },
    [handleError, handleParse],
  );

  const onText = useCallback(
    async (text: string) => {
      setBusy(true);
      try {
        handleParse(await api.parseText(text));
        return true;
      } catch (e) {
        handleError(e);
        return false;
      } finally {
        setBusy(false);
      }
    },
    [handleError, handleParse],
  );

  // ---- CRUD -----------------------------------------------------------------
  const submitForm = async (draft: TxDraft, state: FormState) => {
    try {
      if (state.mode === "edit" && state.txId) {
        const { source: _source, ...patch } = draft;
        void _source;
        await api.updateTx(state.txId, patch);
      } else {
        await api.createTx(draft);
      }
      haptic.success();
      setForm(null);
      showToast(t("saved"), "ok");
      bump();
    } catch (e) {
      handleError(e);
      throw e;
    }
  };

  const deleteTx = async (id: number) => {
    try {
      await api.deleteTx(id);
      haptic.success();
      setForm(null);
      showToast(t("deleted"), "ok");
      bump();
    } catch (e) {
      handleError(e);
      throw e;
    }
  };

  const openTx = useCallback((tx: Tx) => setForm({ mode: "edit", initial: tx, txId: tx.id }), []);

  // ---- render ---------------------------------------------------------------
  let content: React.ReactNode;
  if (status === "loading") {
    content = (
      <div className="flex min-h-screen items-center justify-center text-accent">
        <Spinner size={36} />
      </div>
    );
  } else if (status === "unauthorized" || status === "error") {
    content = (
      <div className="flex min-h-screen flex-col items-center justify-center px-8 text-center">
        <div className="text-5xl">{status === "unauthorized" ? "🔐" : "📡"}</div>
        <h1 className="mt-4 text-xl font-bold">{status === "unauthorized" ? t("openInTelegram") : t("network")}</h1>
        {status === "unauthorized" && <p className="mt-2 text-sm text-hint">{t("openInTelegramSub")}</p>}
        {(status === "error" || insideTelegram) && (
          <Button className="mt-6 w-48" onClick={boot}>
            {t("retry")}
          </Button>
        )}
      </div>
    );
  } else if (user && !user.onboarded) {
    content = (
      <Onboarding
        initial={user.language}
        onDone={async (language) => {
          try {
            setUser(await api.updateMe({ language, onboarded: true }));
            haptic.success();
          } catch (e) {
            handleError(e);
          }
        }}
      />
    );
  } else if (user) {
    const tabs: { id: Tab; label: string; icon: React.ReactNode }[] = [
      { id: "home", label: t("tab_home"), icon: <HomeIcon size={22} /> },
      { id: "history", label: t("tab_history"), icon: <ListIcon size={22} /> },
      { id: "settings", label: t("tab_settings"), icon: <SettingsIcon size={22} /> },
    ];
    content = (
      <>
        <main className="safe-top mx-auto max-w-lg px-4 pb-28">
          {tab === "home" && (
            <Home
              user={user}
              summary={summary}
              recent={recent}
              busy={busy}
              onVoice={onVoice}
              onText={onText}
              onError={(m) => showToast(m, "error")}
              onAdd={() => setForm({ mode: "new", initial: { currency: user.currency } })}
              onOpenTx={openTx}
              onSeeAll={() => setTab("history")}
            />
          )}
          {tab === "history" && <History refreshKey={refreshKey} onOpenTx={openTx} onError={handleError} />}
          {tab === "settings" && <Settings user={user} onUser={setUser} onToast={showToast} onError={handleError} onSynced={bump} />}
        </main>

        <nav className="safe-bottom fixed inset-x-0 bottom-0 z-30 border-t border-line bg-card/95 backdrop-blur">
          <div className="mx-auto flex max-w-lg">
            {tabs.map((tb) => (
              <button
                key={tb.id}
                onClick={() => {
                  if (tab !== tb.id) haptic.select();
                  setTab(tb.id);
                  window.scrollTo({ top: 0 });
                }}
                className={`flex h-16 flex-1 flex-col items-center justify-center gap-1 text-[11px] font-semibold transition ${
                  tab === tb.id ? "text-accent" : "text-hint"
                }`}
              >
                {tb.icon}
                {tb.label}
              </button>
            ))}
          </div>
        </nav>

        <TxFormSheet state={form} defaultCurrency={user.currency} onClose={() => setForm(null)} onSubmit={submitForm} onDelete={deleteTx} />
      </>
    );
  }

  return (
    <I18nContext.Provider value={i18n}>
      {content}
      {toast && <Toast key={toast.id} message={toast.msg} kind={toast.kind} />}
    </I18nContext.Provider>
  );
}
