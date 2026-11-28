import { useEffect, useState } from "react";
import { api, BRAND, mock, type Stats, type Ticket, type TicketState, type Workspace } from "./api";
import { Player } from "./Player";
import { Chat } from "./Chat";

const STATE_LABEL: Record<TicketState, string> = {
  queued: "Queued",
  working: "Agent working",
  filming: "Cutting film",
  awaiting_approval: "Awaiting approval",
  executing: "Saving",
  done: "Done",
  denied: "Shown only",
  failed: "Failed",
};

export function usePoll<T>(fn: (() => Promise<T>) | null, ms: number, key: unknown) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!fn) return;
    let live = true;
    const tick = () =>
      fn().then(
        (d) => live && (setData(d), setError(null)),
        (e: Error) => live && setError(e.message),
      );
    tick();
    const id = setInterval(tick, ms);
    return () => {
      live = false;
      clearInterval(id);
    };
  }, [key, ms]);
  return { data, error, setData };
}

const ago = (iso: string) => {
  const s = Math.max(0, (Date.now() - Date.parse(iso)) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  return `${Math.floor(s / 3600)} h ago`;
};

const kTokens = (n: number) => (n >= 1000 ? `${Math.round(n / 1000)}k` : String(n));

const statLine = (s: Stats) =>
  [
    s.finished > 0 && `${s.verified} of ${s.finished} runs verified today`,
    s.products > 0 && `${s.products} ${s.products === 1 ? "product" : "products"}`,
    s.cold_steps != null && s.remembered_steps != null && `${s.cold_steps} steps cold, ${s.remembered_steps} remembered`,
    s.healed ? `${s.healed} self-healed` : null,
  ].filter(Boolean);

export function App() {
  return new URLSearchParams(location.search).has("desk") ? <Desk /> : <Chat />;
}

function Desk() {
  const [picked, setPicked] = useState<string | null>(new URLSearchParams(location.search).get("w"));
  const [selected, setSelected] = useState<string | null>(new URLSearchParams(location.search).get("t"));
  const [question, setQuestion] = useState("");
  const [language, setLanguage] = useState("en");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [broke, setBroke] = useState<string | null>(null);
  const [newUrl, setNewUrl] = useState("");
  const [newName, setNewName] = useState("");
  const [adding, setAdding] = useState(false);
  const [addError, setAddError] = useState<string | null>(null);
  const config = usePoll(api.config, 5000, "config");
  const list = usePoll(api.list, 2500, "list");
  const ticket = usePoll(selected ? () => api.get(selected) : null, 1000, selected);
  const stats = usePoll(api.stats, 10000, "stats");

  const workspaces = config.data?.targets ?? [];
  const space = workspaces.find((w) => w.key === picked) ?? workspaces.find((w) => w.key === config.data?.default) ?? null;
  const live = ticket.data?.id === selected ? ticket.data : null;
  const all = (list.data ?? []).map((t) => (live && t.id === live.id ? live : t));
  const tickets = all.filter((t) => t.target === space?.key);
  const current = live ?? all.find((t) => t.id === selected) ?? null;

  const pick = (key: string) => {
    setPicked(key);
    setSelected(null);
    setQuestion("");
  };

  const addProduct = async () => {
    if (!newUrl.trim() || adding) return;
    setAdding(true);
    setAddError(null);
    try {
      const cfg = await api.addTarget(newUrl.trim(), newName.trim());
      config.setData(cfg);
      pick(cfg.targets[cfg.targets.length - 1].key);
      setNewUrl("");
      setNewName("");
    } catch (e) {
      setAddError(`Could not add: ${(e as Error).message}`);
    } finally {
      setAdding(false);
    }
  };

  const send = async () => {
    if (!question.trim() || sending || !space) return;
    setSending(true);
    setSendError(null);
    try {
      const t = await api.create(question.trim(), language, space.key);
      list.setData([t, ...all]);
      setSelected(t.id);
      setQuestion("");
    } catch (e) {
      setSendError(`Could not send: ${(e as Error).message}`);
    } finally {
      setSending(false);
    }
  };

  const breakRoutes = async () => {
    if (!space) return;
    try {
      await api.breakRoutes(space.key);
      setBroke(`UI change simulated in ${space.name}. The next run must repair its route.`);
    } catch (e) {
      setBroke(`Could not simulate: ${(e as Error).message}`);
    }
    setTimeout(() => setBroke(null), 4000);
  };

  const facts = stats.data ? statLine(stats.data) : [];

  return (
    <div className="desk">
      <header className="desk-top">
        <div className="desk-brand">
          <span className="desk-mark" aria-hidden />
          <span className="desk-name">{BRAND}</span>
          <span className="desk-sub">Support desk</span>
          {mock && <span className="desk-sub">Mock data</span>}
        </div>
        {facts.length > 0 && (
          <ul className="desk-facts" aria-label="Today">
            {facts.map((f) => (
              <li key={String(f)}>{f}</li>
            ))}
          </ul>
        )}
        <div className="desk-actions">
          {broke && (
            <span className="desk-toast" role="status">
              {broke}
            </span>
          )}
          <button className="btn" onClick={breakRoutes} disabled={!space}>
            Simulate a UI change
          </button>
          <a className="btn ghost" href={mock ? "/?mock=1" : "/"}>
            Customer chat
          </a>
        </div>
      </header>

      <aside className="desk-rail">
        <section className="frame" aria-labelledby="products-h">
          <h2 id="products-h" className="frame-head">
            Products
          </h2>
          <nav aria-label="Products">
            <ul className="rows">
              {workspaces.map((w) => (
                <li key={w.key}>
                  <button className="row product" aria-current={w.key === space?.key ? "true" : undefined} onClick={() => pick(w.key)}>
                    <span className="row-title">{w.name}</span>
                    <span className="row-num">
                      {w.routes_learned} {w.routes_learned === 1 ? "route" : "routes"}
                    </span>
                    <span className="row-meta">
                      <span>{w.kind}</span>
                      <span className="id">{w.site}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </nav>
          <form
            className="frame-foot add"
            onSubmit={(e) => {
              e.preventDefault();
              addProduct();
            }}
          >
            <input className="field" aria-label="Product URL" placeholder="Add a product by URL" value={newUrl} onChange={(e) => setNewUrl(e.target.value)} />
            <input className="field" aria-label="Product name" placeholder="Name" value={newName} onChange={(e) => setNewName(e.target.value)} />
            <button className="btn" type="submit" disabled={!newUrl.trim() || adding}>
              {adding ? "Adding" : "Add"}
            </button>
            {addError && <p className="err">{addError}</p>}
          </form>
        </section>

        <form
          className="frame composer"
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
        >
          <label htmlFor="q" className="frame-head">
            Ask as a customer
          </label>
          <div className="frame-body">
            <textarea
              id="q"
              className="field"
              rows={3}
              value={question}
              placeholder="How do I…"
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) send();
              }}
            />
            <div className="composer-row">
              <div className="seg" role="radiogroup" aria-label="Reply language">
                {[
                  ["en", "English"],
                  ["fr", "French"],
                ].map(([l, name]) => (
                  <button key={l} type="button" role="radio" aria-checked={language === l} onClick={() => setLanguage(l)}>
                    {name}
                  </button>
                ))}
              </div>
              <button className="btn primary" type="submit" disabled={!question.trim() || sending}>
                {sending ? "Sending" : "Send"}
              </button>
            </div>
            {sendError && <p className="err">{sendError}</p>}
            {space && space.presets.length === 0 && <p className="hint">New product. Ask anything: it learns the product by being asked.</p>}
          </div>
          {space && space.presets.length > 0 && (
            <ul className="rows presets" aria-label="Presets">
              {space.presets.map((p) => (
                <li key={p.question}>
                  <button
                    type="button"
                    className="row preset"
                    onClick={() => {
                      setQuestion(p.question);
                      setLanguage(p.language);
                    }}
                  >
                    <span className="row-title" lang={p.language}>
                      {p.question}
                    </span>
                    {p.language !== "en" && <span className="row-num">French</span>}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </form>
      </aside>

      <nav className="frame desk-tickets" aria-labelledby="tickets-h">
        <h2 id="tickets-h" className="frame-head">
          Tickets <span className="count">{tickets.length}</span>
        </h2>
        {list.error && !list.data && <p className="frame-body err">Backend unreachable. Add ?mock=1 to use sample data.</p>}
        {list.data && tickets.length === 0 && (
          <p className="frame-body hint">No tickets for {space?.name ?? "this product"} yet. Send a question.</p>
        )}
        <ul className="rows">
          {tickets.map((t) => (
            <li key={t.id}>
              <button className="row ticket-row" onClick={() => setSelected(t.id)} aria-current={t.id === selected ? "true" : undefined}>
                <span className="row-title">{t.question}</span>
                <span className="row-meta">
                  <StateWord s={t.state} />
                  <span>{ago(t.created_at)}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <main className="desk-main">
        {current ? (
          <TicketView key={current.id} t={current} space={workspaces.find((w) => w.key === current.target)} onChange={ticket.setData} />
        ) : (
          <div className="frame empty">
            <p className="empty-title">Ask how. Watch it happen. Give the green light.</p>
            <p className="hint">It does the task in your real account, films it, and stops one click short. Nothing is saved until you say go.</p>
          </div>
        )}
      </main>
    </div>
  );
}

const RUNNING: TicketState[] = ["queued", "working", "filming", "executing"];

function StateWord({ s }: { s: TicketState }) {
  return (
    <span className={`state${s === "failed" ? " fail" : ""}`}>
      {RUNNING.includes(s) && <span className="arc" aria-hidden />}
      {STATE_LABEL[s]}
    </span>
  );
}

function TicketView({ t, space, onChange }: { t: Ticket; space?: Workspace; onChange: (t: Ticket) => void }) {
  const [busy, setBusy] = useState<"approve" | "deny" | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [replay, setReplay] = useState(false);
  const shots = t.live_steps.filter((s) => s.screenshot);
  const latest = shots[shots.length - 1];
  const lastStep = t.live_steps[t.live_steps.length - 1];
  const approvalShot = t.film?.shots[t.film.shots.length - 1];
  const elapsed = Math.round((Date.now() - Date.parse(t.created_at)) / 1000);

  const act = async (kind: "approve" | "deny") => {
    setBusy(kind);
    setActionError(null);
    try {
      onChange(await api[kind](t.id));
    } catch (e) {
      setActionError(`That did not go through: ${(e as Error).message}`);
    } finally {
      setBusy(null);
    }
  };

  const route = t.route_repaired ? "Route self-healed" : t.metrics.remembered ? "Route remembered" : "Cold run";

  const side = (() => {
    switch (t.state) {
      case "queued":
      case "working":
        return (
          <div className="side">
            <dl className="strip">
              <div>
                <dt>Steps</dt>
                <dd>{t.live_steps.length}</dd>
              </div>
              <div>
                <dt>Seconds</dt>
                <dd>{elapsed}</dd>
              </div>
            </dl>
            {lastStep && (
              <div className="side-block">
                <h3 className="side-label">Agent reasoning</h3>
                <p key={lastStep.index}>{lastStep.reasoning || lastStep.element || lastStep.tool_name}</p>
              </div>
            )}
            <ol className="trail">
              {t.live_steps
                .slice(-6)
                .reverse()
                .map((s) => (
                  <li key={s.index}>
                    <span className="n">{s.index + 1}</span>
                    <span className="id">{s.tool_name}</span>
                    <span className="el">{s.element ?? s.text ?? ""}</span>
                  </li>
                ))}
            </ol>
            {t.agent_view_url && (
              <a className="link" href={t.agent_view_url} target="_blank" rel="noreferrer">
                Open the agent view
              </a>
            )}
          </div>
        );
      case "filming":
        return (
          <div className="side">
            <ol className="trail steps">
              <li>Paused before the final click</li>
              <li>Picking the steps that matter</li>
              <li>Writing captions</li>
              <li>Recording narration</li>
            </ol>
          </div>
        );
      case "awaiting_approval":
        return (
          <div className="side consent">
            <h3 className="side-label">Waiting on the customer</h3>
            <p className="summary">{t.approval?.summary ?? "The agent is waiting for the go-ahead."}</p>
            {t.approval && (
              <p className="final">
                <span className="hint">The one click left</span>
                <span className="keycap">{t.approval.final_button}</span>
              </p>
            )}
            <div className="side-actions">
              <button className="btn go" disabled={busy !== null} onClick={() => act("approve")}>
                {busy === "approve" ? "Sending" : "Green light. Do it for me"}
              </button>
              <button className="btn" disabled={busy !== null} onClick={() => act("deny")}>
                {busy === "deny" ? "Sending" : "I'll do it myself"}
              </button>
            </div>
            {actionError && <p className="err">{actionError}</p>}
          </div>
        );
      case "executing":
        return (
          <div className="side">
            <ol className="trail steps">
              <li>Approved</li>
              <li>
                <span className="arc" aria-hidden />
                Clicking “{t.approval?.final_button ?? "Save"}” in the account
              </li>
              <li className="later">Checking the result on screen</li>
            </ol>
          </div>
        );
      case "done":
        return (
          <div className="side">
            <h3 className={t.result?.verified === false ? "side-label warn" : "side-label"}>
              {t.result?.verified === false ? "Not saved" : "Done and verified"}
            </h3>
            <p className="summary">{t.result?.confirmation_text ?? "Saved."}</p>
            {t.metrics.run && (
              <dl className="strip">
                {(
                  [
                    ["Steps", t.metrics.run.steps, t.metrics.baseline?.steps, String],
                    ["Seconds", Math.round(t.metrics.run.seconds), t.metrics.baseline && Math.round(t.metrics.baseline.seconds), String],
                    ["Tokens", t.metrics.run.input_tokens, t.metrics.baseline?.input_tokens, kTokens],
                  ] as const
                ).map(([label, v, was, f]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd>{f(v)}</dd>
                    {t.metrics.remembered && was != null && (
                      <dd className="was">
                        {was > v ? `${Math.round((1 - v / was) * 100)}% ${label === "Seconds" ? "faster" : "fewer"}, ` : ""}was {f(was)}
                      </dd>
                    )}
                  </div>
                ))}
              </dl>
            )}
            {t.film && (
              <button className="btn" onClick={() => setReplay(!replay)}>
                {replay ? "Show the result" : "Watch the film again"}
              </button>
            )}
          </div>
        );
      case "denied":
        return (
          <div className="side">
            <h3 className="side-label">Nothing was saved</h3>
            <p className="summary">The customer chose to do it themselves. The film shows every step, ending on the button to click.</p>
          </div>
        );
      case "failed":
        return (
          <div className="side">
            <h3 className="side-label fail">The agent stopped</h3>
            <p className="summary">{t.error ?? "The run failed without an error message."}</p>
          </div>
        );
    }
  })();

  const view = (() => {
    switch (t.state) {
      case "queued":
        return <p className="view blank">Starting the agent</p>;
      case "working":
        return latest ? (
          <div className="view">
            <img src={latest.screenshot!} alt="The agent's latest screenshot" key={latest.index} />
            {latest.x != null && latest.y != null && (
              <span key={`r${latest.index}`} className="hit" style={{ left: `${latest.x * 100}%`, top: `${latest.y * 100}%` }} />
            )}
            <span className="view-tag">
              <span className="arc" aria-hidden />
              Live{latest.element ? `: ${latest.element}` : ""}
            </span>
          </div>
        ) : (
          <p className="view blank">Opening the account</p>
        );
      case "filming":
        return (
          <div className="view">
            {latest && <img src={latest.screenshot!} alt="" className="dim" />}
            <span className="view-tag">
              <span className="arc" aria-hidden />
              Cutting the film
            </span>
          </div>
        );
      case "executing":
        return approvalShot ? (
          <div className="view">
            <img src={approvalShot.image} alt="The form, about to be saved" />
            {approvalShot.x != null && approvalShot.y != null && (
              <span className="hit" style={{ left: `${approvalShot.x * 100}%`, top: `${approvalShot.y * 100}%` }} />
            )}
          </div>
        ) : (
          <p className="view blank">Saving</p>
        );
      case "done":
        return replay && t.film ? (
          <Player film={t.film} autoplay holdText="This is the click the agent made for you." aside={side} />
        ) : t.result?.proof_image ? (
          <div className="view">
            <img src={t.result.proof_image} alt="Screenshot of the saved result" />
            {t.result.verified !== false && <span className="view-tag">Verified on screen</span>}
          </div>
        ) : (
          <p className="view blank">Saved</p>
        );
      case "awaiting_approval":
      case "denied":
        return t.film ? (
          <Player
            film={t.film}
            aside={side}
            holdText={
              t.state === "denied"
                ? `Your turn. Click ${t.approval?.final_button ?? "the button"} to finish.`
                : "Stopped one click short. Nothing is saved yet."
            }
          />
        ) : (
          <p className="view blank">No film for this ticket</p>
        );
      case "failed":
        return (
          <div className="view">
            {latest && <img src={latest.screenshot!} alt="" className="dim" />}
            <span className="view-tag">{t.live_steps.length ? `Stopped at step ${t.live_steps.length}` : "Stopped"}</span>
          </div>
        );
    }
  })();

  return (
    <section className="frame ticket">
      <header className="ticket-head">
        <p className="ticket-meta">
          <span>
            {t.customer} in {space?.name ?? t.target}
          </span>
          <StateWord s={t.state} />
          {t.state !== "queued" && <span>{route}</span>}
          <span className="id">{t.id}</span>
        </p>
        <h1 lang={t.language} title={t.question}>
          {t.question}
        </h1>
      </header>
      <div className="ticket-body">
        <div className="ticket-view">{view}</div>
        {side}
      </div>
    </section>
  );
}
