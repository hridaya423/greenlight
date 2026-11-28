import asyncio
import json
import shutil
from pathlib import Path

import httpx

from greenlight import film, narrate
from greenlight.models import Approval, Film, Step

FIXTURES = Path(__file__).parent / "fixtures"
KINDS = {"click_web": "click", "write": "type", "go_to_web": "navigate", "wait_web": "wait"}
APPROVAL = Approval(summary="Added One Take Test.", final_button="Save", x=0.782, y=0.073)


def fixture_steps() -> list[Step]:
    steps, shot, page = [], None, None
    for event in json.loads((FIXTURES / "events_pause_run.json").read_text())["items"]:
        data = event.get("data", {})
        if data.get("kind") == "observation_event":
            shot = 0 if shot is None else shot + 1
            page = data["metadata"]["url"]
        elif data.get("kind") == "policy_event":
            for req in data["tool_reqs"]:
                args = req["args"]
                steps.append(
                    Step(
                        index=len(steps),
                        kind=KINDS.get(req["tool_name"], "tool"),
                        tool_name=req["tool_name"],
                        x=args.get("x"),
                        y=args.get("y"),
                        element=args.get("element"),
                        text=args.get("text"),
                        reasoning=data.get("reasoning_content", ""),
                        screenshot=f"/media/runs/t1/shots/{shot:02d}.png",
                        page_url=page,
                    )
                )
    return steps


def test_selection_keeps_the_four_customer_steps_and_the_hold_frame():
    shots, _ = film.select_shots(fixture_steps(), APPROVAL)
    assert [s.kind for s in shots] == ["click", "click", "click", "type", "approval"]
    assert [s.image[-6:] for s in shots] == ["04.png", "05.png", "06.png", "07.png", "08.png"]
    labels = " ".join(s.element for s in shots[:4])
    for word in ("Catalog", "Manufacturers", "Add new", "Name"):
        assert word in labels
    assert "Cloudflare" not in labels and "LOG IN" not in labels
    assert shots[3].typed == "One Take Test"
    assert (shots[-1].element, shots[-1].x, shots[-1].y) == ("Save", 0.782, 0.073)


def test_fallback_film_when_network_fails(tmp_path, monkeypatch):
    async def broken(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(narrate, "ask", broken)
    monkeypatch.setattr(httpx.AsyncClient, "post", broken)
    shutil.copytree(FIXTURES / "sample_run" / "shots", tmp_path / "shots")

    result = asyncio.run(film.make_film("t1", "How do I add a manufacturer?", "fr", fixture_steps(), APPROVAL, tmp_path))

    assert Film.model_validate_json((tmp_path / "film.json").read_text()) == result
    assert all(s.audio is None and s.caption for s in result.shots)
    assert [s.duration_ms for s in result.shots] == [2600, 2600, 2600, 2600, 4000]
    assert result.total_duration_ms == 14400
    assert "One Take Test" in result.shots[3].caption
    assert "enregistré" in result.shots[-1].caption
    assert not (tmp_path / "audio").exists()


def test_model_captions_are_used_when_the_reply_is_valid(monkeypatch):
    async def reply(prompt, max_tokens=0):
        assert "One Take Test" in prompt
        return '```json\n{"title": "Add a manufacturer", "captions": ["a", "b", "c", "d", "e"]}\n```'

    monkeypatch.setattr(narrate, "ask", reply)
    shots, reasoning = film.select_shots(fixture_steps(), APPROVAL)
    title, captions = asyncio.run(narrate.write_captions("q", "en", shots, reasoning))
    assert (title, captions[:4]) == ("Add a manufacturer", ["a", "b", "c", "d"])
    assert "stopped before Save" in captions[4]


def test_sign_in_steps_never_reach_the_replay():
    step = lambda i, kind, element, text=None: Step(index=i, kind=kind, tool_name="write" if kind == "type" else "click_web", element=element, text=text, screenshot="/s.png", page_url="https://bank.example/index.htm")
    steps = [
        step(0, "type", "Username input field", "john"),
        step(1, "type", "Password input field", "demo"),
        step(2, "click", "LOG IN button"),
        step(3, "click", "Bill Pay link in left sidebar menu"),
        Step(index=4, kind="tool", tool_name="request_approval", screenshot="/s.png"),
    ]
    shots, _ = film.select_shots(steps, Approval(summary="", final_button="Send Payment"))
    assert [s.element for s in shots] == ["Bill Pay link in left sidebar menu", "Send Payment"]
    assert all(s.typed is None for s in shots)
