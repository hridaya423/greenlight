import asyncio
import os
from datetime import UTC, datetime

import httpx

from greenlight.config import PUBLIC_URL
from greenlight.models import Ticket

TAG = "greenlight"
POLL_S = 10


class Zendesk:
    def __init__(self) -> None:
        self.since = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.http = httpx.AsyncClient(
            base_url=f"https://{os.environ['ZENDESK_SUBDOMAIN']}.zendesk.com/api/v2",
            headers={"Authorization": f"Bearer {os.environ['ZENDESK_OAUTH_TOKEN']}"},
            timeout=30,
        )

    async def new_tickets(self) -> list[dict]:
        r = await self.http.get("/tickets.json", params={"sort_by": "created_at", "sort_order": "desc", "per_page": 100, "include": "users"})
        r.raise_for_status()
        body = r.json()
        names = {u["id"]: u["name"] for u in body.get("users", [])}
        return [
            {**t, "requester_name": names.get(t["requester_id"])}
            for t in body["tickets"]
            if t["status"] in ("new", "open") and TAG not in t["tags"] and t["created_at"] >= self.since
        ]

    async def update(self, ticket_id: int, **fields) -> None:
        r = await self.http.put(f"/tickets/{ticket_id}.json", json={"ticket": fields})
        r.raise_for_status()

    async def tag(self, ticket_id: int) -> None:
        r = await self.http.put(f"/tickets/{ticket_id}/tags.json", json={"tags": [TAG]})
        r.raise_for_status()

    async def comment(self, ticket_id: int, body: str, public: bool = True, **fields) -> None:
        await self.update(ticket_id, comment={"body": body, "public": public}, **fields)


def question(ticket: dict) -> str:
    subject = (ticket.get("subject") or "").strip()
    description = (ticket.get("description") or "").strip()
    if subject.endswith("?") or not description or description == subject:
        return subject or description
    return f"{subject}\n\n{description}" if subject else description


def reply(t: Ticket) -> tuple[str, bool, dict] | None:
    if t.state == "awaiting_approval":
        return (
            f"Hi {t.customer}, I did this in your account and stopped one click before {t.approval.final_button}. "
            f"Nothing is saved yet.\n\nWatch the replay and give the green light here: {PUBLIC_URL}/?t={t.id}",
            True,
            {},
        )
    if t.state == "done" and t.result.verified:
        return (f"Done. I clicked {t.approval.final_button} for you and the page confirmed: {t.result.confirmation_text}", True, {"status": "solved"})
    if t.state == "done":
        return (f"I clicked {t.approval.final_button}, but the page did not save it. It said: {t.result.confirmation_text}\n\nA teammate will follow up here.", True, {})
    if t.state == "denied":
        return ("No problem, nothing was saved. The replay shows every step, so the last click is yours whenever you are ready.", True, {})
    if t.state == "failed":
        return (f"Greenlight could not finish this ticket: {t.error}", False, {})
    return None


async def sync(runner, zd: Zendesk) -> None:
    for z in await zd.new_tickets():
        await zd.tag(z["id"])
        t = await runner.create(question(z), customer=z["requester_name"], target="zendesk")
        t.zendesk_ticket_id = z["id"]
        runner.save(t)
    for t in list(runner.tickets.values()):
        if t.zendesk_ticket_id is None or t.state in t.zendesk_posted:
            continue
        message = reply(t)
        if message:
            body, public, fields = message
            await zd.comment(t.zendesk_ticket_id, body, public, **fields)
            t.zendesk_posted.append(t.state)
            runner.save(t)


async def watch(runner) -> None:
    zd = Zendesk()
    while True:
        try:
            await sync(runner, zd)
        except httpx.HTTPError as e:
            print(f"zendesk: {type(e).__name__}: {e}", flush=True)
        await asyncio.sleep(POLL_S)
