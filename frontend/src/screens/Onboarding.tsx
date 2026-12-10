import { useState } from "react";
import { makeT } from "../i18n";
import { haptic } from "../lib/telegram";
import type { Lang } from "../types";
import { Button } from "../components/ui";
import { CheckIcon, FlagIcon } from "../components/Icons";

const LANGS: { value: Lang; name: string; sub: string }[] = [
  { value: "uz", name: "O'zbekcha", sub: "O'zbek tili" },
  { value: "ru", name: "Русский", sub: "Русский язык" },
  { value: "en", name: "English", sub: "English language" },
];

export function Onboarding({ initial, onDone }: { initial: Lang; onDone: (lang: Lang) => Promise<void> }) {
  const [lang, setLang] = useState<Lang>(initial);
  const [saving, setSaving] = useState(false);
  const t = makeT(lang); // preview texts in the selected language

  return (
    <div className="safe-top safe-bottom mx-auto flex min-h-screen max-w-lg flex-col px-5 pb-6">
      <div className="flex flex-1 flex-col justify-center py-8">
        <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-[28px] bg-gradient-to-br from-emerald-400 to-green-600 text-4xl shadow-[0_16px_36px_-14px_rgba(22,163,74,0.9)]">
          💰
        </div>
        <h1 className="mt-6 text-center text-[28px] font-extrabold tracking-tight">{t("welcome")}</h1>
        <p className="mt-1 text-center text-[15px] font-semibold text-accent">{t("appName")}</p>

        <h2 className="mt-10 text-xl font-bold">{t("chooseLang")}</h2>
        <p className="mt-1 text-sm text-hint">{t("chooseLangSub")}</p>

        <div className="mt-5 space-y-2.5">
          {LANGS.map((l) => {
            const active = l.value === lang;
            return (
              <button
                key={l.value}
                type="button"
                onClick={() => {
                  haptic.select();
                  setLang(l.value);
                }}
                className={`flex w-full items-center gap-4 rounded-2xl border-2 bg-card px-4 py-3.5 text-left transition active:scale-[0.99] ${
                  active ? "border-accent" : "border-transparent"
                }`}
              >
                <FlagIcon code={l.value} size={32} />
                <span className="flex-1">
                  <span className="block text-[16px] font-bold">{l.name}</span>
                  <span className="block text-xs text-hint">{l.sub}</span>
                </span>
                <span
                  className={`flex h-6 w-6 items-center justify-center rounded-full border-2 transition ${
                    active ? "border-accent bg-accent text-white" : "border-line"
                  }`}
                >
                  {active && <CheckIcon size={14} strokeWidth={3.5} />}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      <Button
        loading={saving}
        className="w-full"
        onClick={async () => {
          setSaving(true);
          try {
            await onDone(lang);
          } finally {
            setSaving(false);
          }
        }}
      >
        {t("continue")}
      </Button>
    </div>
  );
}
