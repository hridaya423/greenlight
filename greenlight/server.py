import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from greenlight import memory, zendesk
from greenlight.config import DEFAULT, RUNS_DIR, WEB_DIST, add_target
from greenlight.models import Ticket
from greenlight.runner import Runner


class NewTicket(BaseModel):
    question: str
    target: str = DEFAULT
    language: str = "en"
    customer: str | None = None


class BreakRoutes(BaseModel):
    target: str


class NewTarget(BaseModel):
    url: str
    name: str = ""


runner: Runner


@asynccontextmanager
async def lifespan(app: FastAPI):
    global runner
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    runner = Runner()
    if os.environ.get("ZENDESK_OAUTH_TOKEN") and os.environ.get("ZENDESK_WATCH") != "0":
        runner.spawn(zendesk.watch(runner))
    yield
    for key in list(runner.warm_sessions):
        await runner.drop_warm(key)


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
)


def ticket(ticket_id: str) -> Ticket:
    if ticket_id not in runner.tickets:
        raise HTTPException(404, "No such ticket")
    return runner.tickets[ticket_id]


@app.post("/api/tickets")
async def create_ticket(body: NewTicket) -> Ticket:
    if body.target not in runner.targets:
        raise HTTPException(404, "No such product")
    return await runner.create(body.question, body.language, body.customer, body.target)


class Warm(BaseModel):
    target: str


@app.post("/api/warm")
async def warm(body: Warm) -> dict:
    if body.target not in runner.targets:
        raise HTTPException(404, "No such product")
    runner.spawn(runner.warm(body.target))
    return {"ok": True}


@app.get("/api/tickets")
async def list_tickets() -> list[Ticket]:
    return sorted(runner.tickets.values(), key=lambda t: t.created_at, reverse=True)


@app.get("/api/tickets/{ticket_id}")
async def get_ticket(ticket_id: str) -> Ticket:
    return ticket(ticket_id)


@app.post("/api/tickets/{ticket_id}/approve")
async def approve(ticket_id: str) -> Ticket:
    ticket(ticket_id)
    try:
        return await runner.approve(ticket_id)
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/api/tickets/{ticket_id}/deny")
async def deny(ticket_id: str) -> Ticket:
    ticket(ticket_id)
    try:
        return await runner.deny(ticket_id)
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.get("/api/config")
async def config() -> dict:
    return {
        "default": DEFAULT,
        "targets": [
            {
                "key": t.key,
                "name": t.name,
                "kind": t.kind,
                "site": t.site,
                "presets": [p.model_dump() for p in t.presets],
                "routes_learned": memory.learned(t.site),
            }
            for t in runner.targets.values()
        ],
    }


STATS_SINCE = os.environ.get("STATS_SINCE", "")


@app.get("/api/stats")
async def stats() -> dict:
    finished = [t for t in runner.tickets.values() if t.state in ("done", "failed") and t.session_id and t.created_at >= STATS_SINCE]
    done = [t for t in finished if t.state == "done" and t.result and t.result.verified]
    paired = [t for t in done if t.metrics.remembered and t.metrics.baseline and not t.route_repaired]
    return {
        "finished": len(finished),
        "verified": len(done),
        "products": len({t.target for t in done}),
        "cold_steps": round(sum(t.metrics.baseline.steps for t in paired) / len(paired), 1) if paired else None,
        "remembered_steps": round(sum(t.metrics.run.steps for t in paired) / len(paired), 1) if paired else None,
        "healed": sum(t.route_repaired for t in done),
    }


@app.post("/api/targets")
async def create_target(body: NewTarget) -> dict:
    target = add_target(body.url, body.name)
    runner.targets[target.key] = target
    return await config()


@app.post("/api/routes/break")
async def break_routes(body: BreakRoutes) -> dict:
    if body.target not in runner.targets:
        raise HTTPException(404, "No such product")
    return {"changed": memory.break_routes(runner.targets[body.target].site)}


RUNS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media/runs", StaticFiles(directory=RUNS_DIR), name="media")
if WEB_DIST.exists():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8787")))
