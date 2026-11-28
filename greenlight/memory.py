import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

from greenlight.llm import ask
from greenlight.models import Route, RunMetrics, Step

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

STORE = Path(__file__).resolve().parents[1] / "data" / "routes.json"

STOPWORDS = {
    "the", "and", "for", "with", "button", "menu", "item", "link", "tab", "field", "input", "box",
    "blue", "green", "red", "left", "right", "top", "bottom", "sidebar", "page", "section", "under",
    "labeled", "labelled", "called", "named", "corner", "icon", "text", "area", "info", "main",
}
AUTH_MARKERS = ("login", "log-in", "signin", "sign-in", "sign_in", "auth", "sso")
BOT_MARKERS = ("just a moment", "verify you are human", "cloudflare", "captcha", "cookie", "consent")
STALE_LABELS = [
    "Store setup tab in the top navigation",
    "Partners & suppliers",
    "Create entry button",
    "Display title field",
    "Publish button",
    "Advanced options drawer",
]

_intents: dict[tuple[str, str], str] = {}


def _load() -> list[Route]:
    return [Route.model_validate(r) for r in json.loads(STORE.read_text())] if STORE.exists() else []


def _save(routes: list[Route]) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps([r.model_dump() for r in routes], indent=2, ensure_ascii=False))


def _clean(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


async def _intent(site: str, question: str, known: list[str]) -> str:
    if (site, question) in _intents:
        return _intents[(site, question)]
    prompt = (
        "A customer asked an admin product how to do something. Name the task as a parameter-free intent.\n"
        f"Question: {question}\n"
        f"Intents already stored for this site: {json.dumps(known)}\n"
        "If the question is the same task as a stored intent, reply with that intent exactly. "
        "Otherwise reply with a new canonical 2 to 4 word lowercase English verb-object phrase, such as "
        "\"add manufacturer\". Ignore names, values and language. Reply with the phrase only."
    )
    try:
        intent = _clean(await ask(prompt, 300))
    except Exception:
        intent = _clean(question)
    _intents[(site, question)] = intent
    return intent


def _skipped(step: Step) -> bool:
    url = (step.page_url or "").lower()
    title = (step.page_title or "").lower()
    element = (step.element or "").lower()
    return (
        step.kind not in ("click", "type")
        or any(m in url or m in title for m in AUTH_MARKERS + ("log in", "sign in"))
        or any(m in title or m in element for m in BOT_MARKERS)
    )


def _route_steps(steps: list[Step]) -> list[Step]:
    end = next((i for i, s in enumerate(steps) if s.tool_name == "request_approval"), len(steps))
    return [s for s in steps[:end] if not _skipped(s) and s.element]


def _norm_url(url: str | None) -> str:
    return (url or "").lower().rstrip("/")


def _keywords(label: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z]+", label.lower()) if len(w) > 2 and w not in STOPWORDS}


def learned(site: str) -> int:
    return sum(r.site == site for r in _load())


async def recall(site: str, question: str) -> Route | None:
    routes = [r for r in _load() if r.site == site]
    intent = await _intent(site, question, [r.intent for r in routes])
    return next((r for r in routes if r.intent == intent), None)


async def remember(site: str, question: str, steps: list[Step], run: RunMetrics) -> Route:
    routes = _load()
    intent = await _intent(site, question, [r.intent for r in routes if r.site == site])
    kept = _route_steps(steps)
    path = lambda s: urlsplit(s.page_url or "")._replace(query="", fragment="").geturl()
    form = path(kept[-1])
    start = next(s for s in kept if path(s) == form or form.startswith(path(s).rstrip("/") + "/"))
    before = steps[: steps.index(start)]
    opener = next((s for s in reversed(before) if s.kind in ("click", "navigate")), None)
    if path(start) == form and opener in kept:
        start = opener
    entry = path(start)
    start = kept.index(start)
    existing = next((r for r in routes if r.site == site and r.intent == intent), None)
    route = Route(
        site=site,
        intent=intent,
        deep_link=entry,
        labels=[s.element for s in kept[start:]],
        pitfalls=existing.pitfalls if existing else [],
        verified_at=datetime.now(timezone.utc).isoformat(),
        runs=(existing.runs if existing else []) + [run],
    )
    _save([r for r in routes if r is not existing] + [route])
    return route


def hint(route: Route) -> str:
    steps = "\n".join(f"{i}. {label}" for i, label in enumerate(route.labels, 1))
    return (
        f"You have done this task ({route.intent}) on this site before. Your first action is go_to_web to "
        f"{route.deep_link} (skip that if you are already there). Do not search or browse the menus. Then follow these steps:\n{steps}\n"
        "These notes may be out of date. If the screen does not match them, ignore the notes, "
        "find the way by looking at the screen, and carry on."
    )


def diverged(route: Route, steps: list[Step], from_start: bool = True) -> bool:
    kept = _route_steps(steps)
    stored = [_keywords(label) for label in route.labels]
    off_route = [s for s in kept if not any(_keywords(s.element) & k for k in stored)]
    visited = _norm_url(route.deep_link) in {_norm_url(s.page_url) for s in steps}
    return (from_start and not visited) or len(off_route) > 1


def break_routes(site: str | None = None) -> int:
    routes = _load()
    changed = 0
    for route in routes:
        if site is None or route.site == site:
            parts = urlsplit(route.deep_link or route.site)
            route.deep_link = f"{parts.scheme}://{parts.netloc}/admin/workspace/legacy-catalog-v2"
            route.labels = STALE_LABELS[: max(len(route.labels), 3)]
            changed += 1
    _save(routes)
    return changed
