import json
from pathlib import Path

from greenlight.events import parse_events

FIXTURE = Path(__file__).parent / "fixtures" / "events_pause_run.json"


def test_parse_pause_run():
    items = json.loads(FIXTURE.read_text())["items"]
    steps = parse_events(items)
    assert [s.tool_name for s in steps] == [
        "go_to_web", "wait_web", "click_web", "click_web", "click_web", "click_web",
        "click_web", "write", "request_approval", "click_web", "answer",
    ]
    assert [s.kind for s in steps] == [
        "navigate", "wait", "click", "click", "click", "click", "click", "type", "tool", "click", "tool",
    ]
    assert [s.index for s in steps] == list(range(11))
    write = steps[7]
    assert write.text == "One Take Test"
    assert write.x == 0.688
    assert write.page_url == "https://admin-demo.nopcommerce.com/Admin/Manufacturer/Create"
    observations = [i for i in items if i["type"] == "AgentEvent" and i["data"]["kind"] == "observation_event"]
    filled = observations[8]["data"]
    approval = steps[8]
    assert approval.screenshot == filled["image"]["source"]
    assert approval.screenshot != write.screenshot
    assert approval.viewport == (1200, 1200)
    assert steps[4].page_title == "Dashboard / nopCommerce administration"


def test_enter_key_is_kept_on_the_step():
    item = lambda kind, **data: {"type": "AgentEvent", "timestamp": "t", "data": {"kind": kind, **data}}
    steps = parse_events([
        item("observation_event", image={"source": "a"}, metadata={"url": "https://shop/profile"}),
        item("policy_event", tool_reqs=[{"tool_name": "write", "args": {"text": "London", "enter": True}}, {"tool_name": "write", "args": {"text": "England"}}]),
    ])
    assert [s.enter for s in steps] == [True, False]
