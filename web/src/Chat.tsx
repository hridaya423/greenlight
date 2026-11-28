import { useEffect, useRef, useState } from "react";
import { api, BRAND, mock, type Step, type Ticket } from "./api";
import { usePoll } from "./App";
import { Player } from "./Player";

const params = new URLSearchParams(location.search);
const embed = params.has("embed");
const tell = (m: Record<string, unknown>) => embed && parent.postMessage({ source: "greenlight", ...m }, "*");
const WIDE = new Set(["queued", "working", "filming", "awaiting_approval", "denied", "executing", "done", "failed"]);

type Recognition = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
  onend: (() => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  start: () => void;
  stop: () => void;
};
const Recog: (new () => Recognition) | undefined =
  (window as never as Record<string, never>).SpeechRecognition ?? (window as never as Record<string, never>).webkitSpeechRecognition;
const heardAll = (e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) =>
  Array.from(e.results, (r) => r[0].transcript).join(" ").replace(/\s+/g, " ").trim();
const asQuestion = (text: string) => {
  const t = text.charAt(0).toUpperCase() + text.slice(1);
  return /^(how|what|where|why|can|could|is|do|does)\b/i.test(t) && !/[?.!]$/.test(t) ? `${t}?` : t;
};
const Mic = () => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden>
    <rect x="9" y="3" width="6" height="11" rx="3" />
    <path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21" />
  </svg>
);

const doing = (s?: Step) => {
  if (!s) return "Opening your account";
  const el = s.element?.replace(/\s*\(.*?\)/g, "").trim();
  if (s.tool_name === "write" && s.text) return `Typing “${s.text.length > 48 ? `${s.text.slice(0, 48)}…` : s.text}”`;
  if (s.tool_name === "click_web" && el) return `Clicking ${el}`;
  if (s.tool_name === "go_to_web") return "Opening the right page";
  if (s.tool_name === "wait_web") return "Waiting for the page to load";
  if (s.tool_name === "scroll_web") return "Scrolling to find the next step";
  if (s.tool_name === "request_approval") return "Stopping before the last click";
  return el ? `Looking at ${el}` : "Reading the page";
};

export function Chat() {
  const [ids, setIds] = useState<string[]>(params.get("t") ? [params.get("t")!] : []);
  const [picked, setPicked] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [language, setLanguage] = useState("en");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const config = usePoll(api.config, 15000, "config");
  const tickets = usePoll(ids.length ? () => Promise.all(ids.map(api.get)) : null, 1000, ids.join());

  const known = tickets.data ?? [];
  const targets = config.data?.targets ?? [];
  const key = picked ?? known[0]?.target ?? (embed && params.get("target")) ?? config.data?.default;
  const space = targets.find((w) => w.key === key) ?? targets[0];

  const current = known[known.length - 1];
  const wide = current ? WIDE.has(current.state) : false;
  useEffect(() => {
    tell({ type: "size", mode: wide ? "wide" : "compact" });
  }, [wide]);
  useEffect(() => {
    if (ids.length) tell({ type: "ticket", id: ids[ids.length - 1] });
  }, [ids]);

  const idle = !current || ["done", "denied", "failed"].includes(current.state);
  useEffect(() => {
    if (mock || !idle || !space) return;
    const warm = () => api.warm(space.key).catch(() => {});
    warm();
    const timer = setInterval(warm, 45000);
    return () => clearInterval(timer);
  }, [idle, space?.key]);

  const replace = (t: Ticket) => tickets.setData(known.map((k) => (k.id === t.id ? t : k)));

  const send = async (q: string, lang: string) => {
    if (!q.trim() || sending || !space) return;
    setSending(true);
    setSendError(null);
    try {
      const t = await api.create(q.trim(), lang, space.key);
      tickets.setData([...known, t]);
      setIds((v) => [...v, t.id]);
      setQuestion("");
      const u = new URL(location.href);
      u.searchParams.set("t", t.id);
      history.replaceState(null, "", u);
    } catch (e) {
      setSendError(`That did not send. ${(e as Error).message}`);
    } finally {
      setSending(false);
    }
  };

  const [listening, setListening] = useState(false);
  const speak = () => {
    if (!Recog || listening) return;
    const r = new Recog();
    r.lang = language === "fr" ? "fr-FR" : "en-GB";
    r.continuous = false;
    r.interimResults = true;
    r.onresult = (e) => {
      const text = asQuestion(heardAll(e));
      setQuestion(text);
      if (e.results[e.results.length - 1].isFinal) {
        r.stop();
        send(text, language);
      }
    };
    r.onend = () => setListening(false);
    r.onerror = () => setListening(false);
    setListening(true);
    r.start();
  };

  return (
    <div className={embed ? "chat embed" : "chat"}>
      {!embed && (
      <header className="chat-top">
        <div className="who-am-i">
          <span className="mark" aria-hidden />
          <p className="support-name">{space ? `${space.name} help` : BRAND}</p>
          {space && <p className="support-site">{space.site}</p>}
          {targets.length > 1 && (
            <select
              className="switch"
              aria-label="Product"
              value={space?.key}
              onChange={(e) => {
                setPicked(e.target.value);
                setQuestion("");
              }}
            >
              {targets.map((w) => (
                <option key={w.key} value={w.key}>
                  {w.name}
                </option>
              ))}
            </select>
          )}
        </div>
        <div className="chat-top-right">
          {mock && <span className="mockflag">Mock data</span>}
          <a className="desk-link" href={mock ? "/?desk=1&mock=1" : "/?desk=1"}>
            Support desk
          </a>
        </div>
      </header>
      )}

      <main className="thread">
        {ids.length === 0 && embed && (
          <div className="hello">
            <h1 className="hello-line">Ask how to do anything here.</h1>
            <p className="hello-sub">I do it in your account, show you a short replay, and stop one click before saving.</p>
            {space && space.presets.length > 0 && (
              <div className="suggestions">
                {space.presets.map((p) => (
                  <button key={p.question} type="button" className="suggestion" lang={p.language} onClick={() => send(p.question, p.language)}>
                    {p.question}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        {ids.length === 0 && !embed && (
          <div className="hello">
            <h1 className="hello-line">Ask how. Watch it happen. Give the green light.</h1>
            <p className="hello-sub">I do it in your account, show you a short replay, and stop one click before saving.</p>
            {space && space.presets.length > 0 && (
              <div className="suggestions">
                {space.presets.map((p) => (
                  <button key={p.question} type="button" className="suggestion" lang={p.language} onClick={() => send(p.question, p.language)}>
                    {p.question}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        {config.error && !config.data && <p className="err center">Support is offline right now. Add ?mock=1 to try it with sample data.</p>}
        {ids.map((id) => {
          const t = known.find((k) => k.id === id);
          return t ? <Exchange key={id} t={t} onChange={replace} /> : null;
        })}
        {embed && current && ["done", "denied", "failed"].includes(current.state) && space && (
          <div className="suggestions more">
            {space.presets
              .filter((p) => !known.some((k) => k.question === p.question))
              .map((p) => (
                <button key={p.question} type="button" className="suggestion" lang={p.language} onClick={() => send(p.question, p.language)}>
                  {p.question}
                </button>
              ))}
          </div>
        )}
      </main>

      {!(embed && current?.state === "awaiting_approval") && (
      <form
        className="ask"
        onSubmit={(e) => {
          e.preventDefault();
          send(question, language);
        }}
      >
        <div className="ask-row">
          <input
            aria-label="Your question"
            placeholder={listening ? "Listening" : embed ? "Ask how to do something" : space ? `Ask ${space.name} how to do something` : "Ask how to do something"}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          {Recog && (
            <button type="button" className={listening ? "tbtn mic live" : "tbtn mic"} aria-label="Ask out loud" aria-pressed={listening} onClick={speak}>
              <Mic />
            </button>
          )}
          <div className="seg" role="radiogroup" aria-label="Reply language">
            {["en", "fr"].map((l) => (
              <button key={l} type="button" role="radio" aria-checked={language === l} onClick={() => setLanguage(l)}>
                {l.toUpperCase()}
              </button>
            ))}
          </div>
          <button className={current?.state === "awaiting_approval" ? "btn secondary send" : "btn primary send"} type="submit" disabled={!question.trim() || sending}>
            {sending ? "Sending" : "Ask"}
          </button>
        </div>
        {sendError && <p className="err">{sendError}</p>}
      </form>
      )}
    </div>
  );
}

function Exchange({ t, onChange }: { t: Ticket; onChange: (t: Ticket) => void }) {
  const [held, setHeld] = useState(false);
  const [busy, setBusy] = useState<"approve" | "deny" | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [replay, setReplay] = useState(false);
  const reply = useRef<HTMLDivElement>(null);
  const onHold = useRef(() => setHeld(true)).current;
  const onCinema = useRef((on: boolean) => tell({ type: "size", mode: on ? "full" : "wide" })).current;

  useEffect(() => {
    reply.current?.scrollIntoView({ block: t.state === "awaiting_approval" ? "start" : "nearest", behavior: "smooth" });
  }, [t.state]);

  useEffect(() => {
    if (held) reply.current?.querySelector(".ask-card")?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [held]);

  const act = async (kind: "approve" | "deny") => {
    setBusy(kind);
    setActionError(null);
    try {
      onChange(await api[kind](t.id));
    } catch (e) {
      setActionError(`That did not go through. ${(e as Error).message}`);
    } finally {
      setBusy(null);
    }
  };

  const [heard, setHeard] = useState("");
  const [ears, setEars] = useState(false);
  useEffect(() => {
    if (!Recog || !held || t.state !== "awaiting_approval") return;
    let on = true;
    const r = new Recog();
    r.lang = "en-GB";
    r.continuous = true;
    r.interimResults = true;
    r.onresult = (e) => {
      const said = e.results[e.results.length - 1][0].transcript.trim().toLowerCase();
      setEars(true);
      setHeard(said);
      if (on && /green\s*lights?/.test(said)) {
        on = false;
        r.stop();
        act("approve");
      }
    };
    r.onend = () => {
      if (on) setTimeout(() => on && start(), 250);
    };
    r.onerror = (e) => {
      if (e.error === "not-allowed" || e.error === "service-not-allowed") on = false;
    };
    const start = () => {
      try {
        r.start();
        setEars(true);
      } catch {
        setEars(false);
      }
    };
    start();
    return () => {
      on = false;
      r.stop();
    };
  }, [held, t.state]);

  const shots = t.live_steps.filter((s) => s.screenshot);
  const latest = shots[shots.length - 1];
  const last = t.live_steps[t.live_steps.length - 1];
  const approvalShot = t.film?.shots[t.film.shots.length - 1];
  const elapsed = Math.max(0, Math.round((Date.now() - Date.parse(t.created_at)) / 1000));
  const button = t.approval?.final_button ?? "Save";
  const run = t.metrics.run;
  const was = t.metrics.baseline;

  const consent = held ? (
    <div className="ask-card">
      <div className="ask-body">
        <h2 className="ask-title">Shall I press {button}?</h2>
        <p className="ask-note">Everything is filled in. Nothing is saved until you say so.</p>
        <p className="well">{t.approval?.summary ?? "The form is ready to save."}</p>
      </div>
      <div className="ask-actions">
        <button className="btn secondary" disabled={busy !== null} onClick={() => act("deny")}>
          I'll do it myself
        </button>
        <button className="btn go go-btn" disabled={busy !== null} onClick={() => act("approve")}>
          Green light. Do it for me
        </button>
      </div>
      {ears && (
        <p className="say-it" aria-live="polite">
          <Mic />
          {heard ? `Heard “${heard}”` : "Or say “green light”"}
        </p>
      )}
      {actionError && <p className="err">{actionError}</p>}
    </div>
  ) : (
    <p className="watch-hint">Watch the replay first. I stopped right before {button}, so nothing is saved yet.</p>
  );

  const body = (() => {
    switch (t.state) {
      case "queued":
      case "working":
        return (
          <>
            <p className="say">On it. I'm doing this in your account now.</p>
            <div className="window">
              {latest ? (
                <>
                  <img src={latest.screenshot!} alt="What the agent sees right now" key={latest.index} />
                  {latest.x != null && latest.y != null && (
                    <span key={`r${latest.index}`} className="ring live" style={{ left: `${latest.x * 100}%`, top: `${latest.y * 100}%` }} />
                  )}
                </>
              ) : (
                <div className="opening">
                  <p>Opening your account</p>
                  <span className="opening-sub">This takes about half a minute</span>
                </div>
              )}
            </div>
            <p className="doing" role="status">
              <span className="arc" aria-hidden />
              <span className="doing-what">{latest ? doing(last) : "Starting a secure browser"}</span>
              <span className="count">Step {t.live_steps.length}</span>
              <span className="count">{elapsed} s</span>
            </p>
          </>
        );
      case "filming":
        return (
          <>
            <p className="say">Done filling it in. Nothing is saved yet.</p>
            <div className="window">{latest && <img src={latest.screenshot!} alt="" />}</div>
            <p className="doing" role="status">
              <span className="arc" aria-hidden />
              <span className="doing-what">Cutting your replay</span>
            </p>
          </>
        );
      case "awaiting_approval":
      case "denied":
        return (
          <>
            <p className="say">
              {t.state === "denied" ? "No problem, nothing was saved. The replay shows every step, and the last click is yours." : "Here is how. Press play."}
            </p>
            {t.film && (
              <Player
                film={t.film}
                onHold={onHold}
                aside={t.state === "awaiting_approval" ? consent : undefined}
                takeover={embed ? t.state === "awaiting_approval" : undefined}
                onCinema={onCinema}
                holdText={t.state === "denied" ? `Your turn. Click ${button} to finish.` : undefined}
              />
            )}
            {t.state === "awaiting_approval" && consent}
          </>
        );
      case "executing":
        return (
          <>
            <p className="doing" role="status">
              <span className="arc" aria-hidden />
              <span className="doing-what">Pressing {button} for you</span>
            </p>
            {approvalShot && (
              <div className="window">
                <img src={approvalShot.image} alt="The form, about to be saved" />
                {approvalShot.x != null && approvalShot.y != null && (
                  <span className="ring exec" style={{ left: `${approvalShot.x * 100}%`, top: `${approvalShot.y * 100}%` }} />
                )}
              </div>
            )}
          </>
        );
      case "done":
        return (
          <>
            {t.result?.verified === false ? (
              <p className="say">
                <span className="trouble">Not saved.</span> The page said: {t.result.confirmation_text}
              </p>
            ) : (
              <p className="say done-say">
                <svg className="check" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                  <path d="M5 12.5l4.5 4.5L19 7.5" />
                </svg>
                {t.result?.confirmation_text ?? "Saved."}
              </p>
            )}
            {t.route_repaired && <p className="aside-line">The page had changed. I found the new way.</p>}
            {!t.route_repaired && t.metrics.remembered && run && was && was.steps > run.steps && (
              <p className="aside-line">
                I remembered the way: {run.steps} steps instead of {was.steps}.
              </p>
            )}
            {replay && t.film ? (
              <Player film={t.film} autoplay holdText={`This is the ${button} click I made for you.`} />
            ) : (
              t.result?.proof_image && (
                <figure className="window proof">
                  <img src={t.result.proof_image} alt="Screenshot of the saved result" />
                  {t.result.verified !== false && <figcaption className="verified">Verified on screen</figcaption>}
                </figure>
              )
            )}
            <div className="after">
              {embed && t.result?.verified !== false && (
                <button className="btn primary" onClick={() => tell({ type: "reload" })}>
                  Show me on the page
                </button>
              )}
              {t.film && (
                <button className="btn ghost" onClick={() => setReplay(!replay)}>
                  {replay ? "Show the result" : "Watch the replay again"}
                </button>
              )}
            </div>
          </>
        );
      case "failed":
        return (
          <>
            <p className="say">Sorry, I couldn't finish this one. Nothing was saved.</p>
            {t.error && <p className="aside-line">{t.error}</p>}
          </>
        );
    }
  })();

  return (
    <section className="exchange">
      <p className="mine" lang={t.language}>
        {t.question}
      </p>
      <div className="theirs" ref={reply}>
        {body}
      </div>
    </section>
  );
}
