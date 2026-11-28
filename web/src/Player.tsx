import { useEffect, useRef, useState, type ReactNode } from "react";
import type { Film, Shot } from "./api";

const GLIDE_START = 200;
const CLICK_AT = 1150;
const PUSH_IN = 1000;
const ZOOM = 2;
const HOLD_ZOOM = 1.35;

type Point = { x: number; y: number };
type Cam = { s: number; c: Point };
const WIDE: Cam = { s: 1, c: { x: 0.5, y: 0.5 } };

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));
const easeOut = (p: number) => 1 - Math.pow(1 - clamp01(p), 3);
const easeInOut = (p: number) => {
  const q = clamp01(p);
  return q < 0.5 ? 4 * q * q * q : 1 - Math.pow(-2 * q + 2, 3) / 2;
};
const lerp = (a: number, b: number, p: number) => a + (b - a) * p;

const target = (s?: Shot) => (s && s.x != null && s.y != null ? { x: s.x, y: s.y } : null);
const zoomOn = (s?: Shot): Cam => {
  const p = target(s);
  return p ? { s: s!.kind === "approval" ? HOLD_ZOOM : ZOOM, c: p } : WIDE;
};
const offset = (s: number, c: number) => Math.min(0, Math.max(1 - s, 0.5 - s * c));

function frame(film: Film, t: number) {
  const shots = film.shots;
  let start = 0;
  let i = 0;
  while (i < shots.length - 1 && t >= start + shots[i].duration_ms) {
    start += shots[i].duration_ms;
    i++;
  }
  const shot = shots[i];
  const lt = t - start;
  const d = shot.duration_ms;
  const here = target(shot);
  const prev = shots[i - 1];
  const from = i > 0 ? zoomOn(prev) : { ...WIDE, c: here ?? WIDE.c };
  const to = zoomOn(shot);

  const p = easeInOut(lt / PUSH_IN);
  const dist = Math.hypot(to.c.x - from.c.x, to.c.y - from.c.y);
  const dip = from.s > 1 && to.s > 1 ? Math.min(0.9, 0.3 + dist * 1.6) : 0;
  const drift = to.s > 1 ? 0.08 * easeOut((lt - PUSH_IN) / Math.max(1, d - PUSH_IN)) : 0;
  const s = lerp(from.s, to.s, p) - dip * Math.sin(Math.PI * p) + drift;
  const c = { x: lerp(from.c.x, to.c.x, p), y: lerp(from.c.y, to.c.y, p) };
  const cam = { s, tx: offset(s, c.x), ty: offset(s, c.y) };

  const prevPoint = target(prev) ?? { x: 0.5, y: 0.6 };
  const glide = easeInOut((lt - GLIDE_START) / (CLICK_AT - GLIDE_START));
  const cursor = here ? { x: lerp(prevPoint.x, here.x, glide), y: lerp(prevPoint.y, here.y, glide) } : null;
  const project = (q: Point) => ({ x: cam.tx + cam.s * q.x, y: cam.ty + cam.s * q.y });

  return { i, shot, lt, cam, cursor: cursor && project(cursor), spot: here && project(here) };
}

export function Player({
  film,
  autoplay = false,
  holdText,
  aside,
  onHold,
  takeover,
  onCinema,
}: {
  film: Film;
  autoplay?: boolean;
  holdText?: string;
  aside?: ReactNode;
  onHold?: () => void;
  takeover?: boolean;
  onCinema?: (on: boolean) => void;
}) {
  const total = film.shots.reduce((a, s) => a + s.duration_ms, 0);
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(autoplay);
  const [started, setStarted] = useState(autoplay);
  const [seekNonce, setSeekNonce] = useState(0);
  const [cinema, setCinema] = useState(false);
  const tRef = useRef(0);
  const audio = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    const t0 = performance.now() - tRef.current;
    const loop = (now: number) => {
      const nt = Math.min(now - t0, total);
      tRef.current = nt;
      setT(nt);
      if (nt >= total) setPlaying(false);
      else raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [playing, total, seekNonce]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || (e.target instanceof HTMLElement && e.target.closest("input, textarea"))) return;
      if (e.key === "f" || e.key === "F") setCinema((c) => !c);
      if (e.key === "Escape") setCinema(false);
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (takeover !== undefined) setCinema(takeover && started);
  }, [takeover, started]);

  useEffect(() => {
    onCinema?.(cinema);
    return () => onCinema?.(false);
  }, [cinema, onCinema]);

  const f = frame(film, t);

  useEffect(() => {
    const el = audio.current;
    if (!el) return;
    const src = f.shot.audio;
    if (!playing || !src) {
      el.pause();
      return;
    }
    if (!el.src.endsWith(src)) el.src = src;
    el.currentTime = (tRef.current - film.shots.slice(0, f.i).reduce((a, s) => a + s.duration_ms, 0)) / 1000;
    el.play().catch(() => {});
  }, [f.i, playing, seekNonce, film, f.shot.audio]);

  const seek = (ms: number) => {
    tRef.current = ms;
    setT(ms);
    setStarted(true);
    setPlaying(true);
    setSeekNonce((n) => n + 1);
  };

  const ended = t >= total;
  const holding = f.shot.kind === "approval" && f.lt >= CLICK_AT;
  const typedChars = f.shot.typed ? Math.floor(clamp01((f.lt - CLICK_AT - 200) / (f.shot.typed.length * 55)) * f.shot.typed.length) : 0;
  const clickP = (f.lt - CLICK_AT) / 650;

  useEffect(() => {
    if (started && (holding || ended)) onHold?.();
  }, [started, holding, ended, onHold]);
  const away = (f.spot?.y ?? 0) > 0.5 ? " top" : "";
  let acc = 0;

  return (
    <div className={cinema ? "player cinema" : "player"} style={{ ["--z" as string]: f.cam.s }}>
      <div className="reel">
      <div className="stage">
        <div
          className="camera"
          style={{ transform: `translate(${f.cam.tx * 100}%, ${f.cam.ty * 100}%) scale(${f.cam.s})` }}
        >
          {film.shots.map((s, k) =>
            k === f.i || k === f.i - 1 ? (
              <img
                key={s.index}
                src={s.image}
                alt=""
                style={{ opacity: k === f.i && f.i > 0 ? easeOut(f.lt / 450) : 1, zIndex: k === f.i ? 2 : 1 }}
              />
            ) : null,
          )}
        </div>

        {started && f.spot && f.shot.kind !== "approval" && clickP > 0 && clickP < 1 && (
          <span
            className="ripple"
            style={{
              left: `${f.spot.x * 100}%`,
              top: `${f.spot.y * 100}%`,
              transform: `translate(-50%, -50%) scale(${0.3 + easeOut(clickP) * 1.2})`,
              opacity: 1 - clickP,
            }}
          />
        )}

        {started && f.spot && holding && (
          <span className="ring hold" style={{ left: `${f.spot.x * 100}%`, top: `${f.spot.y * 100}%` }} />
        )}

        {started && f.spot && typedChars > 0 && (
          <span className="typed" style={{ left: `${f.spot.x * 100}%`, top: `${f.spot.y * 100}%` }}>
            {f.shot.typed!.slice(0, typedChars)}
          </span>
        )}

        {started && f.cursor && !holding && (
          <svg
            className="cursor"
            viewBox="0 0 24 24"
            style={{
              left: `${f.cursor.x * 100}%`,
              top: `${f.cursor.y * 100}%`,
              transform: `scale(${f.shot.kind !== "approval" && clickP > 0 && clickP < 0.25 ? 0.86 : 1})`,
            }}
          >
            <path d="M3 2 L3 19 L7.6 14.8 L10.6 21.4 L13.6 20.1 L10.7 13.6 L17 13.6 Z" />
          </svg>
        )}

        {started && (
          <div className={`subtitle${away}`} key={f.i} lang={film.language}>
            <span>{(holding && holdText) || f.shot.caption}</span>
          </div>
        )}

        {!started && (
          <button className="poster" onClick={() => seek(0)}>
            <span className="btn primary play">
              <svg viewBox="0 0 24 24" aria-hidden>
                <path d="M8 5.5v13l10.5-6.5z" />
              </svg>
              Play the replay
            </span>
            <span className="poster-meta">
              <span>{film.shots.length} steps</span>
              <span>{Math.round(total / 1000)} seconds</span>
            </span>
          </button>
        )}
        <audio ref={audio} preload="auto" />
      </div>

      <div className="transport">
        <button
          className="tbtn"
          aria-label={playing ? "Pause" : ended ? "Replay" : "Play"}
          onClick={() => (ended ? seek(0) : started ? setPlaying(!playing) : seek(0))}
        >
          {playing ? (
            <svg viewBox="0 0 24 24" aria-hidden>
              <path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" />
            </svg>
          ) : ended ? (
            <svg viewBox="0 0 24 24" aria-hidden fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
              <path d="M4.5 12a7.5 7.5 0 1 0 2.2-5.3M4.5 4.5v4h4" />
            </svg>
          ) : (
            <svg viewBox="0 0 24 24" aria-hidden>
              <path d="M8 5.5v13l10.5-6.5z" />
            </svg>
          )}
        </button>
        <ol className="chapters">
          {film.shots.map((s, k) => {
            const from = acc;
            acc += s.duration_ms;
            const p = clamp01((t - from) / s.duration_ms);
            return (
              <li key={s.index} style={{ flexGrow: s.duration_ms }}>
                <button onClick={() => seek(from)} aria-current={k === f.i ? "step" : undefined}>
                  <span className="track">
                    <span className="fill" style={{ transform: `scaleX(${started ? p : 0})` }} />
                  </span>
                  <span className="clabel" title={s.caption}>
                    <b>{String(k + 1).padStart(2, "0")}</b>
                    {s.kind === "approval" && ` ${s.element ?? "Final click"}, held`}
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
        <span className="timecode">
          {fmt(t)} / {fmt(total)}
        </span>
        <button className="tbtn" aria-label={cinema ? "Leave cinema mode (Esc)" : "Cinema mode (F)"} aria-pressed={cinema} onClick={() => setCinema(!cinema)}>
          <svg viewBox="0 0 24 24" aria-hidden fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d={cinema ? "M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5" : "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"} />
          </svg>
        </button>
      </div>
      </div>
      {cinema && aside && <div className={holding || ended ? "cine-aside on" : "cine-aside"}>{aside}</div>}
    </div>
  );
}

const fmt = (ms: number) => {
  const s = Math.floor(ms / 1000);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};
