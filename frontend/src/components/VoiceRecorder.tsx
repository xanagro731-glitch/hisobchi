import { useCallback, useEffect, useRef, useState, type PointerEvent } from "react";
import { useI18n } from "../i18n";
import { pickRecorderMime } from "../lib/audio";
import { haptic } from "../lib/telegram";
import { MicIcon, Spinner, StopIcon } from "./Icons";

const MAX_SECONDS = 60;
const HOLD_THRESHOLD_MS = 450;
const MIN_DURATION_MS = 600;

interface Props {
  busy: boolean;
  onRecorded: (blob: Blob) => void;
  onError: (message: string) => void;
}

/**
 * Two interaction modes on one button:
 *  - press & hold  -> records while held, stops on release
 *  - short tap     -> starts recording, the next tap stops it
 */
export function VoiceRecorder({ busy, onRecorded, onError }: Props) {
  const { t } = useI18n();
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [level, setLevel] = useState(0);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const startedAtRef = useRef(0);
  const pressAtRef = useRef(0);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef(0);
  const timerRef = useRef<number>(0);
  const startingRef = useRef(false);

  const cleanup = useCallback(() => {
    cancelAnimationFrame(rafRef.current);
    window.clearInterval(timerRef.current);
    streamRef.current?.getTracks().forEach((tr) => tr.stop());
    streamRef.current = null;
    audioCtxRef.current?.close().catch(() => undefined);
    audioCtxRef.current = null;
    setLevel(0);
  }, []);

  useEffect(() => () => cleanup(), [cleanup]);

  const stop = useCallback(() => {
    const rec = recorderRef.current;
    if (rec && rec.state !== "inactive") rec.stop();
    setRecording(false);
  }, []);

  const start = useCallback(async () => {
    if (startingRef.current) return;
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      onError(t("micUnsupported"));
      return;
    }
    startingRef.current = true;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      streamRef.current = stream;
      const mime = pickRecorderMime();
      const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      chunksRef.current = [];
      rec.ondataavailable = (e) => {
        if (e.data.size) chunksRef.current.push(e.data);
      };
      rec.onstop = () => {
        const duration = Date.now() - startedAtRef.current;
        const blob = new Blob(chunksRef.current, { type: rec.mimeType || mime || "audio/webm" });
        cleanup();
        if (duration < MIN_DURATION_MS || blob.size < 500) {
          onError(t("tooShort"));
          return;
        }
        haptic.medium();
        onRecorded(blob);
      };
      recorderRef.current = rec;
      rec.start(250);
      startedAtRef.current = Date.now();
      setSeconds(0);
      setRecording(true);
      haptic.medium();

      timerRef.current = window.setInterval(() => {
        const s = Math.floor((Date.now() - startedAtRef.current) / 1000);
        setSeconds(s);
        if (s >= MAX_SECONDS) stop();
      }, 250);

      // live input level for the pulsing ring
      try {
        const ctx = new AudioContext();
        audioCtxRef.current = ctx;
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 512;
        ctx.createMediaStreamSource(stream).connect(analyser);
        const data = new Uint8Array(analyser.fftSize);
        const loop = () => {
          analyser.getByteTimeDomainData(data);
          let sum = 0;
          for (const v of data) sum += ((v - 128) / 128) ** 2;
          setLevel(Math.min(1, Math.sqrt(sum / data.length) * 4));
          rafRef.current = requestAnimationFrame(loop);
        };
        loop();
      } catch {
        /* visualisation is optional */
      }
    } catch (err) {
      cleanup();
      const name = (err as DOMException)?.name;
      onError(name === "NotAllowedError" || name === "SecurityError" ? t("micDenied") : t("micUnsupported"));
      haptic.error();
    } finally {
      startingRef.current = false;
    }
  }, [cleanup, onError, onRecorded, stop, t]);

  const onPointerDown = (e: PointerEvent<HTMLButtonElement>) => {
    e.preventDefault();
    if (busy) return;
    if (recording) {
      stop();
      return;
    }
    pressAtRef.current = Date.now();
    (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
    void start();
  };

  const onPointerUp = () => {
    if (recording && pressAtRef.current && Date.now() - pressAtRef.current > HOLD_THRESHOLD_MS) stop();
    pressAtRef.current = 0;
  };

  const mm = String(Math.floor(seconds / 60)).padStart(1, "0");
  const ss = String(seconds % 60).padStart(2, "0");

  return (
    <div className="flex flex-col items-center py-2">
      <div className="relative flex h-40 w-40 items-center justify-center">
        {recording && (
          <>
            <span className="pulse-ring absolute inset-6 rounded-full bg-accent" />
            <span
              className="absolute inset-4 rounded-full bg-accent/20 transition-transform duration-100"
              style={{ transform: `scale(${1 + level * 0.35})` }}
            />
          </>
        )}
        {!recording && !busy && <span className="absolute inset-5 rounded-full bg-accent/10" />}
        <button
          type="button"
          aria-label="voice"
          onPointerDown={onPointerDown}
          onPointerUp={onPointerUp}
          onPointerCancel={onPointerUp}
          onContextMenu={(e) => e.preventDefault()}
          disabled={busy}
          className={`relative z-10 flex h-24 w-24 touch-none select-none items-center justify-center rounded-full text-white transition active:scale-95 ${
            recording ? "bg-danger shadow-[0_12px_30px_-8px_rgba(239,68,68,0.7)]" : "bg-accent shadow-[0_14px_34px_-10px_rgba(22,163,74,0.85)]"
          } disabled:opacity-90`}
        >
          {busy ? <Spinner size={34} /> : recording ? <StopIcon size={34} /> : <MicIcon size={38} />}
        </button>
      </div>
      <div className="mt-1 min-h-[44px] text-center">
        {busy ? (
          <div className="text-[15px] font-semibold text-accent">{t("processing")}</div>
        ) : recording ? (
          <>
            <div className="num text-[15px] font-bold text-danger">
              ● {mm}:{ss} · {t("recording")}
            </div>
            <div className="mt-0.5 text-xs text-hint">{t("releaseToStop")}</div>
          </>
        ) : (
          <>
            <div className="text-[15px] font-semibold">{t("voiceIdle")}</div>
            <div className="mt-0.5 px-6 text-xs text-hint">{t("voiceExample")}</div>
          </>
        )}
      </div>
    </div>
  );
}
