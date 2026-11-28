# One Take contract

This file is the interface between the parallel build tracks. `greenlight/models.py` is the source of truth for shapes. Do not change either without telling the lead.

## What the product does

A customer asks a how-to question. An H agent does the task in the customer's real account and stops before the last irreversible click. The reply is a short narrated film of what it did, with a "Do this for me" button. On approval the agent clicks, then confirms the result on screen. A route memory makes the second ask faster.

## Layout

```
greenlight/
  models.py     shared shapes (lead owns)
  config.py     env loading, target definition (engine track)
  hai.py        thin httpx client for the H Agents API (engine track)
  events.py     parse_events(raw) -> list[Step] (engine track)
  runner.py     ticket lifecycle against H (engine track)
  server.py     FastAPI app (engine track)
  film.py       build_film(steps, ...) -> Film (film track)
  narrate.py    captions and voice (film track)
  memory.py     remember / recall (memory track)
web/            Vite + React + TS (web track)
data/runs/<ticket_id>/   events.json, steps.json, shots/NN.png, audio/NN.mp3, film.json
tests/fixtures/          real event dumps from H
```

## H Agents API facts (observed today, trust these)

- Base `https://agp.eu.hcompany.ai/api/v2`, header `Authorization: Bearer $HAI_API_KEY`.
- `POST /sessions` body `{agent, messages, max_steps, overrides}`. `agent` is `"h/web-surfer-flash"`.
- Custom tools on a catalog agent go in `overrides: {"agent.tools": [{name, description, input_schema}]}`.
- `GET /sessions/{id}` returns `{id, status: {status, outcome, steps, usage_per_model[], pending_tool_calls[]}, latest_answer, agent_view_url, started_at, finished_at}`. Note `status` is an object and the state string is `status.status`.
- Session states seen: `running`, `awaiting_tool_results`, `completed`, `idle`, `failed`, `timed_out`, `interrupted`. `idle` means finished, like `completed`.
- When the agent calls a custom tool, `status.status` becomes `awaiting_tool_results` and `status.pending_tool_calls` holds `[{tool_name, args, id}]`.
- `POST /sessions/{id}/tool_results` body `{kind: "tool_result", tool_req: <the pending call echoed>, result: "approved"}` resumes it. Returns 202.
- `DELETE /sessions/{id}` cancels.
- `GET /sessions/{id}/events?limit=N` returns `{items: [...], page, total}`, oldest first. Poll it while the session runs. Events of `type: "AgentEvent"` have `data.kind` in `observation_event`, `policy_event`, `tool_result`, `message_event`.
  - `observation_event`: `data.image.source` is a screenshot URL. Fetch it with the bearer key and follow redirects (it answers 302 to a signed URL). Images are 1200x1200 PNG. Download each one as soon as its event appears.
  - `observation_event` also has `data.metadata` has `url`, `title`, `viewport_size`, `cursor_position`.
  - `policy_event`: `data.reasoning_content` and `data.tool_reqs[]`, each `{tool_name, args, id}`. `click_web` args are `{x, y, element}` with x and y normalised 0 to 1. Other tools seen: `write {x, y, text, element, enter, overwrite}`, `go_to_web {url}`, `wait_web {seconds}`, `answer {content, outcome}`, plus our custom `request_approval`.
  - Order per step is observation, policy, tool_result, then a `MetricsUpdateEvent` with `data.metrics.steps` and `data.metrics.cost_per_model[].input_tokens`. A policy event pairs with the observation just before it. After a custom tool result is posted the next policy event (the Save click) has no fresh observation; the observation after it is the post-save proof.
- Proven today on session `e565a372` (fixture `tests/fixtures/events_pause_run.json`): the agent filled a form, called `request_approval`, the session sat in `awaiting_tool_results` for 150 s, and 17 s after the result was posted it had clicked Save and answered `{"saved": true, "confirmation_text": "..."}`.
- Put the follow-up instruction inside the tool result string. Do not send a second message after approval.
- One agent step takes about 7 seconds. Default limit is 3 concurrent sessions.
- Docs index: `https://hub.hcompany.ai/llms.txt`. Any doc page is available as markdown by appending `.md`.

## Targets

One inbox, several products. Each product is a target in `config.py` with `key`, `name`, `kind`, `site`, `start_url`, `sign_in`, optional `browser_profile_id`, and `presets`. Every ticket carries its target `key` and runs against that target. Route memory is keyed by `site`.

Built in:

- `zendesk`, Zendesk Admin Center, only when `ZENDESK_SUBDOMAIN` is set. It is then the default.
- `nopcommerce`, the public nopCommerce admin demo `https://admin-demo.nopcommerce.com`, login `admin@yourstore.com` / `admin` (shown on its login page), behind a Cloudflare check. The default when Zendesk is not set.
- `orangehrm`, the public OrangeHRM demo `https://opensource-demo.orangehrmlive.com`, login `Admin` / `admin123` (shown on its login page).

Public demos are shared, so use obviously-named test data such as "One Take Test". Products added with `POST /api/targets` persist in `data/targets.json`. Their key and site are the URL's host, and their sign-in line is generic.

## Cross-track Python interfaces

The engine track calls these. The film and memory tracks implement them. Signatures are fixed.

```python
# greenlight/film.py
async def make_film(ticket_id: str, question: str, language: str, steps: list[Step], approval: Approval, run_dir: Path) -> Film
```
`steps[i].screenshot` is a URL path like `/media/runs/<id>/shots/07.png` and the file already exists at `run_dir/shots/07.png`. `make_film` picks shots, writes captions and audio (`run_dir/audio/NN.mp3`), writes `run_dir/film.json`, and returns the `Film`. It must not raise when Claude or ElevenLabs fail: fall back to plain captions and no audio. The last shot has `kind="approval"`: the screenshot the agent saw when it called `request_approval`, with `x`, `y` from `approval` when present.

```python
# greenlight/memory.py
async def recall(site: str, question: str) -> Route | None
async def remember(site: str, question: str, steps: list[Step], run: RunMetrics) -> Route
def hint(route: Route) -> str
def diverged(route: Route, steps: list[Step]) -> bool
def break_routes(site: str | None = None) -> int
```
`recall` returns a stored route for the same intent or `None`. `hint` renders the route as prompt text for the agent. `remember` stores or updates the route after a successful run and returns it. Store is `data/routes.json`. `break_routes` simulates a UI change: it rewrites stored routes so their deep link and labels are wrong, and returns how many it changed. `diverged` says whether a finished run had to leave the remembered route; the engine sets `ticket.route_repaired` from it before calling `remember`, which then overwrites the route with what worked.

Ticket persistence: the server writes `data/runs/<id>/ticket.json` on every state change and loads all of them on startup. `data/runs/sample/` is a ready ticket in `awaiting_approval` built from the real run (copy of `tests/fixtures/sample_run/`).

## HTTP API (served by `greenlight/server.py` on port 8787)

| Route | Body | Returns |
|---|---|---|
| `POST /api/tickets` | `{question, target?, language, customer?}` | `Ticket`; `target` defaults to the default key |
| `GET /api/tickets` | | `Ticket[]`, newest first |
| `GET /api/tickets/{id}` | | `Ticket` |
| `POST /api/tickets/{id}/approve` | | `Ticket` |
| `POST /api/tickets/{id}/deny` | | `Ticket` |
| `GET /api/config` | | `{default, targets: [{key, name, kind, site, presets: [{question, language}], routes_learned}]}` |
| `POST /api/targets` | `{url, name}` | adds a product, returns the config |
| `POST /api/routes/break` | `{target}` | marks that product's stored routes stale so the next run has to repair them |
| `GET /media/runs/{id}/...` | | static files from `data/runs/` |

The web app polls `GET /api/tickets/{id}` once a second. CORS is open for `localhost`.

## Zendesk tickets in, replies out

`greenlight/zendesk.py` runs `watch(runner)` from the server lifespan when `ZENDESK_OAUTH_TOKEN` is set (`ZENDESK_WATCH=0` turns it off). Every 10 s it lists Zendesk tickets with status `new` or `open`, no `greenlight` tag, created since the watcher started (this account has one agent, so Zendesk auto-assigns every ticket and it lands as `open`), tags each `greenlight`, and creates a Greenlight ticket on target `zendesk` (question from subject, plus description when the subject is not a question; `customer` is the requester; `ticket.zendesk_ticket_id` set). It then posts once per state, recorded in `ticket.zendesk_posted`: `awaiting_approval` a public reply with `<PUBLIC_URL>/?t=<id>`, `done` the confirmation and status `solved`, `denied` a short public note, `failed` an internal note with the error. `PUBLIC_URL` defaults to `http://localhost:8787`. Auth is `Authorization: Bearer $ZENDESK_OAUTH_TOKEN`. `scripts/zendesk_ask.py "<question>" [--name ...]` files a demo ticket from an `@example.com` end user.

## Ticket states

`queued` → `working` (agent is acting, `live_steps` grows) → `filming` (agent has paused, film is being built) → `awaiting_approval` (`film` and `approval` are set) → `executing` (customer approved, agent clicks and confirms) → `done` (`result` set). Also `denied` and `failed` (`error` set).

## Film rules

- A shot is one click or one typing action the customer would care about, with `kind` `click` or `type`. The last shot is the `approval` hold frame. Sign-in, cookie banners, bot checks and waits are dropped.
- `image` is the screenshot the agent saw when it decided on that action, so the click target is visible and not yet clicked.
- `x`, `y` are normalised 0 to 1 within the image.
- `caption` is one short customer-facing sentence in the ticket's language.
- `audio` is an mp3 of the caption. `duration_ms` is the audio length plus a 600 ms tail with a 2400 ms floor, or 2600 when there is no audio.
- `image` and `audio` are URL paths such as `/media/runs/<id>/shots/03.png`.

## House rules

- No comments in code. No single-use wrappers. Smallest thing that works.
- Python via `uv run`. Tests via `uv run pytest`.
- Never print or commit secrets. `.env` is git-ignored.
- Do not commit. The lead handles git.
- Stay inside the files your track owns. If you need a change elsewhere, say so in your final message.
