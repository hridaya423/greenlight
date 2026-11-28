from pathlib import Path

from greenlight.models import Approval, Film, Shot, Step
from greenlight.narrate import voice, write_captions

AUTH_PAGES = ("/login", "/access", "/auth", "signin")
SIGN_IN = ("password", "username", "log in", "login", "sign in", "sign-in")
HOUSEKEEPING = SIGN_IN + ("cloudflare", "verify you are human", "cookie", "consent", "captcha", "copilot", "close button", "dismiss", "banner", "pop-up", "popup")


def keep(step: Step) -> bool:
    url = (step.page_url or "").lower()
    element = (step.element or "").lower()
    return (
        step.kind in ("click", "type")
        and step.screenshot is not None
        and not any(p in url for p in AUTH_PAGES)
        and not any(h in element for h in HOUSEKEEPING)
    )


def select_shots(steps: list[Step], approval: Approval) -> tuple[list[Shot], list[str]]:
    pause = next(i for i, s in enumerate(steps) if s.tool_name == "request_approval")
    chosen = [s for s in steps[:pause] if keep(s)]
    shots = [
        Shot(
            index=i,
            kind=s.kind,
            image=s.screenshot,
            x=s.x,
            y=s.y,
            element=s.element,
            typed=s.text if s.kind == "type" else None,
            caption="",
            page_url=s.page_url,
        )
        for i, s in enumerate(chosen)
    ]
    held = steps[pause]
    shots.append(
        Shot(
            index=len(shots),
            kind="approval",
            image=held.screenshot,
            x=approval.x,
            y=approval.y,
            element=approval.final_button,
            caption="",
            page_url=held.page_url,
        )
    )
    return shots, [s.reasoning for s in chosen] + [held.reasoning or approval.summary]


async def make_film(ticket_id: str, question: str, language: str, steps: list[Step], approval: Approval, run_dir: Path) -> Film:
    shots, reasoning = select_shots(steps, approval)
    title, captions = await write_captions(question, language, shots, reasoning)
    paths = [run_dir / "audio" / f"{s.index:02d}.mp3" for s in shots]
    lengths = await voice(captions, language, paths)
    for shot, caption, length in zip(shots, captions, lengths):
        shot.caption = caption
        if length is not None:
            shot.audio = f"/media/runs/{ticket_id}/audio/{shot.index:02d}.mp3"
            shot.duration_ms = max(length + 600, 2400)
        if shot.kind == "approval":
            shot.duration_ms = max(shot.duration_ms, 4000)
    film = Film(
        ticket_id=ticket_id,
        question=question,
        language=language,
        title=title,
        shots=shots,
        total_duration_ms=sum(s.duration_ms for s in shots),
    )
    (run_dir / "film.json").write_text(film.model_dump_json(indent=2))
    return film
