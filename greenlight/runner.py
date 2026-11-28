import asyncio
import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx

from greenlight import film, memory
from greenlight.config import DEFAULT, RUNS_DIR, Target, load_targets
from greenlight.events import parse_events
from greenlight.hai import Hai
from greenlight.models import Approval, Result, RunMetrics, Ticket

POLL_S = 2
ACTIVE = {"pending", "queued", "running"}
TERMINAL = {"completed", "idle", "failed", "timed_out", "interrupted"}

APPROVAL_TOOL = {
    "name": "request_approval",
    "description": "Ask the customer for permission before the final irreversible click. Call this exactly once, when every required field is filled and the only thing left is the final save, create or submit button. Returns the customer's decision with instructions.",
    "input_schema": {
        "type": "object",
        "required": ["summary", "final_button", "x", "y"],
        "properties": {
            "summary": {"type": "string", "description": "One sentence: what is about to be saved."},
            "final_button": {"type": "string", "description": "The label of the final button."},
            "x": {"type": "number", "description": "Horizontal position of the final button on the current screenshot, as a fraction of its width or height between 0 and 1, for example 0.78."},
            "y": {"type": "number", "description": "Vertical position of the final button on the current screenshot, as a fraction of its width or height between 0 and 1, for example 0.78."},
        },
    },
}

READY_TOOL = {
    "name": "ready",
    "description": "Call this once you are signed in and the product's home page is showing. It returns the customer's question and your instructions.",
    "input_schema": {"type": "object", "properties": {}},
}
WARM_WAIT_S = 90


def now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def prompt(target: Target, question: str, hint: str) -> str:
    parts = [
        f"A customer of {target.name} asked: \"{question}\"",
        "HARD RULE for the whole session: every write call must have enter set to false. Pressing Enter in a form field submits the form, which saves it before the customer has agreed, and the run is then thrown away. Type the text only, then click the next field. Never use press_keys_web with Enter in a form. The only place Enter is allowed is a sign-in page.",
        "Do that task for them in this product. The product UI is in English: work in the English UI even if the question is in another language.",
        target.sign_in,
        hint,
        "Fill every required field. Do NOT click the final save, create or submit button.",
        "Before each write call, check it: enter must be false.",
        "Your goal is to call the request_approval tool once, when only that final button remains. Give a one-sentence summary of what is about to be saved, the button's label, and its x and y position on the current screenshot.",
        "If the tool result says approved, click that final button, wait for the page to confirm, and read the confirmation message. If it says denied, do not save anything and stop.",
        'Then answer with JSON only: {"saved": true, "confirmation_text": "..."} where saved says whether the page confirmed the save and confirmation_text is the message the page showed.',
    ]
    return "\n\n".join(p for p in parts if p)


def warm_prompt(target: Target) -> str:
    parts = [
        f"A customer of {target.name} is about to ask for help. Get the product ready for them.",
        target.sign_in,
        "Sign in if a sign-in page appears and wait until the product's home page shows. Change nothing in the product.",
        "Then call the ready tool. Its result is the customer's question and your instructions.",
    ]
    return "\n\n".join(p for p in parts if p)


class Runner:
    def __init__(self, runs_dir: Path = RUNS_DIR) -> None:
        self.targets = load_targets()
        self.runs_dir = runs_dir
        self.hai = Hai()
        self.tickets: dict[str, Ticket] = {}
        self.tasks: set[asyncio.Task] = set()
        self.proofs: dict[str, str | None] = {}
        self.warm_sessions: dict[str, str] = {}
        self.warming = asyncio.Lock()
        for path in sorted(runs_dir.glob("*/ticket.json")):
            t = Ticket.model_validate_json(path.read_text())
            self.tickets[t.id] = t

    def save(self, t: Ticket) -> None:
        run_dir = self.runs_dir / t.id
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "ticket.json").write_text(t.model_dump_json(indent=2))

    def spawn(self, coro) -> None:
        task = asyncio.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    def fail(self, t: Ticket, error: str) -> None:
        t.state = "failed"
        t.error = error
        self.save(t)

    async def create(self, question: str, language: str = "en", customer: str | None = None, target: str = DEFAULT) -> Ticket:
        t = Ticket(id=uuid.uuid4().hex[:8], question=question, target=target, language=language, created_at=now())
        if customer:
            t.customer = customer
        self.tickets[t.id] = t
        self.save(t)
        self.spawn(self.work(t))
        return t

    def overrides(self, target: Target, start_url: str, tools: list[dict]) -> dict:
        out = {"agent.tools": tools, "agent.environments[kind=web].start_url": start_url}
        if target.browser_profile_id:
            out["agent.environments[kind=web].browser_profile_id"] = target.browser_profile_id
        return out

    async def warm(self, key: str) -> None:
        async with self.warming:
            sid = self.warm_sessions.get(key)
            if sid and (await self.hai.get_session(sid))["status"]["status"] in ACTIVE | {"awaiting_tool_results"}:
                return
            for other in list(self.warm_sessions):
                await self.drop_warm(other)
            target = self.targets[key]
            session = await self.hai.create_session({
                "agent": "h/web-surfer-flash",
                "messages": warm_prompt(target),
                "max_steps": 40,
                "overrides": self.overrides(target, target.start_url, [READY_TOOL, APPROVAL_TOOL]),
            })
            self.warm_sessions[key] = session["id"]

    async def drop_warm(self, key: str) -> None:
        sid = self.warm_sessions.pop(key, None)
        if sid:
            try:
                await self.hai.cancel(sid)
            except httpx.HTTPError:
                pass

    async def ready_call(self, sid: str) -> tuple[dict, int] | None:
        for _ in range(WARM_WAIT_S):
            status = (await self.hai.get_session(sid))["status"]
            calls = [c for c in status.get("pending_tool_calls") or [] if c["tool_name"] == "ready"]
            if calls:
                return calls[0], status.get("steps") or 0
            if status["status"] not in ACTIVE:
                return None
            await asyncio.sleep(1)
        return None

    async def work(self, t: Ticket) -> None:
        target = self.targets[t.target]
        try:
            hint = ""
            route = await memory.recall(target.site, t.question)
            if route:
                hint = memory.hint(route)
                t.route = route
                t.metrics.remembered = True
                t.metrics.baseline = route.runs[0] if route.runs else None
            t.state = "working"
            self.save(t)
            handed = None
            sid = self.warm_sessions.pop(t.target, None)
            if sid:
                ready = await self.ready_call(sid)
                if ready:
                    handed, t.warm_steps = ready
                    await self.hai.post_tool_result(sid, handed, prompt(target, t.question, hint))
                    t.session_id = sid
                else:
                    try:
                        await self.hai.cancel(sid)
                    except httpx.HTTPError:
                        pass
            if not handed:
                session = await self.hai.create_session({
                    "agent": "h/web-surfer-flash",
                    "messages": prompt(target, t.question, hint),
                    "max_steps": 40,
                    "overrides": self.overrides(target, route.deep_link if route and route.deep_link else target.start_url, [APPROVAL_TOOL]),
                })
                t.session_id = session["id"]
                t.agent_view_url = session.get("agent_view_url")
            self.save(t)
            session = await self.follow(t, ACTIVE, skip_call=handed and handed["id"])
            status = session["status"]
            calls = [c for c in status.get("pending_tool_calls") or [] if c["tool_name"] == "request_approval"]
            if not calls:
                self.fail(t, f"The agent stopped ({status['status']}) without pausing for approval. {status.get('error') or session.get('latest_answer') or ''}".strip())
                return
            form = t.live_steps[-1].page_url if t.live_steps else None
            if any(s.enter and s.kind == "type" and s.page_url == form for s in t.live_steps):
                await self.hai.cancel(t.session_id)
                self.fail(t, "I pressed Enter while filling the form, which can save it before you agree. I stopped. Check the page before trusting it.")
                return
            args = calls[0]["args"]
            x, y = (v / 1000 if v and v > 1 else v for v in (args.get("x"), args.get("y")))
            t.approval = Approval(summary=args.get("summary", ""), final_button=args.get("final_button", "Save"), x=x, y=y)
            t.state = "filming"
            self.save(t)
            t.film = await film.make_film(t.id, t.question, t.language, t.live_steps, t.approval, self.runs_dir / t.id)
            t.state = "awaiting_approval"
            self.save(t)
        except Exception as e:
            self.fail(t, f"{type(e).__name__}: {e}")

    async def follow(self, t: Ticket, waiting: set[str], skip_call: str | None = None) -> dict:
        run_dir = self.runs_dir / t.id
        shots: dict[str, str] = {}
        started = datetime.now(UTC)
        before = t.metrics.run.seconds if t.metrics.run else 0
        while True:
            session = await self.hai.get_session(t.session_id)
            items = await self.hai.events(t.session_id)
            observations = [i["data"] for i in items if i["type"] == "AgentEvent" and i["data"]["kind"] == "observation_event"]
            for n, obs in enumerate(observations):
                source = obs["image"]["source"]
                if source not in shots:
                    path = run_dir / "shots" / f"{n:02d}.png"
                    if not path.exists():
                        await self.hai.download(source, path)
                    shots[source] = f"/media/runs/{t.id}/shots/{n:02d}.png"
            steps = parse_events(items)
            handoff = next((i for i, s in enumerate(steps) if s.tool_name == "ready"), -1)
            steps = steps[handoff + 1 :]
            for i, s in enumerate(steps):
                s.index = i
                s.screenshot = shots.get(s.screenshot)
            t.live_steps = steps
            t.agent_view_url = session.get("agent_view_url") or t.agent_view_url
            status = session["status"]
            t.metrics.run = RunMetrics(
                steps=max((status.get("steps") or 0) - t.warm_steps, 0),
                seconds=round(before + (datetime.now(UTC) - started).total_seconds(), 1),
                input_tokens=sum(u.get("input_tokens", 0) for u in status.get("usage_per_model") or []),
            )
            self.proofs[t.id] = shots[observations[-1]["image"]["source"]] if observations else None
            self.save(t)
            state = status["status"]
            pending_ids = {c["id"] for c in status.get("pending_tool_calls") or []}
            if state in waiting or (state == "awaiting_tool_results" and pending_ids <= {skip_call}):
                await asyncio.sleep(POLL_S)
                continue
            return session

    async def pending_call(self, t: Ticket) -> dict | None:
        if t.state != "awaiting_approval":
            raise ValueError(f"Ticket is {t.state}, not awaiting approval.")
        session = await self.hai.get_session(t.session_id)
        calls = [c for c in session["status"].get("pending_tool_calls") or [] if c["tool_name"] == "request_approval"]
        if not calls:
            self.fail(t, f"The agent session expired ({session['status']['status']}) before the decision was sent.")
            return None
        return calls[0]

    async def approve(self, ticket_id: str) -> Ticket:
        t = self.tickets[ticket_id]
        call = await self.pending_call(t)
        if not call:
            return t
        button = t.approval.final_button
        result = f"approved. Click {button} now, wait for the page to confirm, then answer as JSON with saved and confirmation_text."
        if not await self.send(t, call, result):
            return t
        t.state = "executing"
        self.save(t)
        self.spawn(self.execute(t, call["id"]))
        return t

    async def send(self, t: Ticket, call: dict, result: str) -> bool:
        try:
            await self.hai.post_tool_result(t.session_id, call, result)
            return True
        except httpx.HTTPStatusError as e:
            state = (await self.hai.get_session(t.session_id))["status"]["status"]
            if state in TERMINAL:
                self.fail(t, f"The agent session expired ({state}) before the decision was sent.")
            else:
                self.fail(t, f"Could not send the decision to the agent: HTTP {e.response.status_code}.")
            return False

    async def execute(self, t: Ticket, call_id: str) -> None:
        try:
            session = await self.follow(t, ACTIVE, skip_call=call_id)
            state = session["status"]["status"]
            if state not in ("completed", "idle"):
                if state not in TERMINAL:
                    await self.hai.cancel(t.session_id)
                self.fail(t, f"The agent ended {state} after approval. {session['status'].get('error') or ''}".strip())
                return
            answer = session.get("latest_answer") or ""
            if isinstance(answer, dict):
                parsed, answer = answer, json.dumps(answer)
            else:
                match = re.search(r"\{.*\}", answer, re.S)
                try:
                    parsed = json.loads(match.group(0)) if match else {}
                except ValueError:
                    parsed = {}
            t.result = Result(
                verified=bool(parsed.get("saved")),
                confirmation_text=parsed.get("confirmation_text") or answer,
                proof_image=self.proofs.get(t.id),
            )
            if t.result.verified:
                if t.route:
                    t.route_repaired = memory.diverged(t.route, t.live_steps, from_start=not t.warm_steps)
                await memory.remember(self.targets[t.target].site, t.question, t.live_steps, t.metrics.run)
            t.state = "done"
            self.save(t)
        except Exception as e:
            self.fail(t, f"{type(e).__name__}: {e}")

    async def deny(self, ticket_id: str) -> Ticket:
        t = self.tickets[ticket_id]
        call = await self.pending_call(t)
        if call and await self.send(t, call, "denied. Do not save anything. Stop now."):
            await self.hai.cancel(t.session_id)
            t.state = "denied"
            self.save(t)
        return t
