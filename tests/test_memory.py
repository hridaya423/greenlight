import pytest

from greenlight import memory
from greenlight.models import RunMetrics, Step

SITE = "https://admin-demo.nopcommerce.com"
LIST = f"{SITE}/Admin/Manufacturer/List"
CREATE = f"{SITE}/Admin/Manufacturer/Create"
INTENTS = {
    "How do I add a new manufacturer called One Take Audio?": "add manufacturer",
    "Can you create a manufacturer named Acme for me?": "add manufacturer",
    "Comment ajouter un fabricant nommé Dupont ?": "add manufacturer",
    "How do I add a new customer role?": "add customer role",
}


def step(i, kind, tool, element=None, url=None, title="", text=None):
    return Step(index=i, kind=kind, tool_name=tool, element=element, page_url=url, page_title=title, text=text)


def real_run():
    return [
        step(0, "navigate", "go_to_web", url="https://www.bing.com/"),
        step(1, "wait", "wait_web", url=f"{SITE}/", title="Just a moment..."),
        step(2, "click", "click_web", "Cloudflare verification checkbox labeled 'Verify you are human'", f"{SITE}/", "Just a moment..."),
        step(3, "click", "click_web", "Blue LOG IN button", f"{SITE}/login?returnUrl=%2Fadmin%2F", "nopCommerce demo store. Login"),
        step(4, "click", "click_web", "Catalog menu item in the left sidebar", f"{SITE}/admin/", "Dashboard"),
        step(5, "click", "click_web", "Manufacturers menu item in the left sidebar under Catalog", f"{SITE}/admin/", "Dashboard"),
        step(6, "click", "click_web", 'Blue "Add new" button at the top of the Manufacturers page', LIST, "Manufacturers"),
        step(7, "type", "write", "Name input field in the Manufacturer info section", CREATE, "Add a new manufacturer", "One Take Test"),
        step(8, "tool", "request_approval", url=CREATE),
        step(9, "click", "click_web", 'Blue "Save" button in the top right corner', CREATE),
    ]


def routed_run():
    return [
        step(0, "navigate", "go_to_web", url=LIST),
        step(1, "click", "click_web", "Add new button on the Manufacturers list", LIST, "Manufacturers"),
        step(2, "type", "write", "Name field of the manufacturer form", CREATE, "Add a new manufacturer", "Dupont"),
        step(3, "tool", "request_approval", url=CREATE),
    ]


@pytest.fixture(autouse=True)
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(memory, "STORE", tmp_path / "data" / "routes.json")
    monkeypatch.setattr(memory, "_intents", {})

    async def fake_intent(site, question, known):
        return INTENTS[question]

    monkeypatch.setattr(memory, "_intent", fake_intent)


async def test_remember_then_recall_round_trips():
    route = await memory.remember(SITE, "How do I add a new manufacturer called One Take Audio?", real_run(), RunMetrics(steps=11, seconds=80, input_tokens=9000))
    assert route.deep_link == LIST
    assert route.labels == [
        'Blue "Add new" button at the top of the Manufacturers page',
        "Name input field in the Manufacturer info section",
    ]
    assert not any("One Take Test" in label for label in route.labels)
    assert memory.STORE.exists()
    assert await memory.recall(SITE, "How do I add a new manufacturer called One Take Audio?") == route


async def test_same_intent_different_wording_shares_route_and_other_intent_does_not():
    await memory.remember(SITE, "How do I add a new manufacturer called One Take Audio?", real_run(), RunMetrics(steps=11, seconds=80, input_tokens=9000))
    assert (await memory.recall(SITE, "Comment ajouter un fabricant nommé Dupont ?")).intent == "add manufacturer"
    assert (await memory.recall(SITE, "Can you create a manufacturer named Acme for me?")).deep_link == LIST
    assert await memory.recall(SITE, "How do I add a new customer role?") is None
    assert await memory.recall("https://other.example.com", "Comment ajouter un fabricant nommé Dupont ?") is None


async def test_second_remember_keeps_baseline_first():
    cold = RunMetrics(steps=11, seconds=80, input_tokens=9000)
    warm = RunMetrics(steps=4, seconds=30, input_tokens=3000)
    await memory.remember(SITE, "How do I add a new manufacturer called One Take Audio?", real_run(), cold)
    route = await memory.remember(SITE, "Comment ajouter un fabricant nommé Dupont ?", routed_run(), warm)
    assert route.runs == [cold, warm]
    assert len(memory._load()) == 1


async def test_hint_has_deep_link_and_labels_in_order():
    route = await memory.remember(SITE, "How do I add a new manufacturer called One Take Audio?", real_run(), RunMetrics(steps=11, seconds=80, input_tokens=9000))
    text = memory.hint(route)
    assert LIST in text
    positions = [text.index(f"{i}. {label}") for i, label in enumerate(route.labels, 1)]
    assert positions == sorted(positions)
    assert "out of date" in text


async def test_break_routes_then_diverged():
    route = await memory.remember(SITE, "How do I add a new manufacturer called One Take Audio?", real_run(), RunMetrics(steps=11, seconds=80, input_tokens=9000))
    assert not memory.diverged(route, routed_run())
    assert memory.break_routes() == 1
    broken = await memory.recall(SITE, "Comment ajouter un fabricant nommé Dupont ?")
    assert broken.deep_link != route.deep_link and broken.deep_link.startswith(SITE)
    assert set(broken.labels).isdisjoint(route.labels)
    assert memory.diverged(broken, real_run())
    stale_run = [
        step(0, "navigate", "go_to_web", url=broken.deep_link),
        *[step(i + 1, "click", "click_web", label, broken.deep_link) for i, label in enumerate(broken.labels)],
    ]
    assert not memory.diverged(broken, stale_run)
    assert memory.break_routes("https://other.example.com") == 0


async def test_a_warm_run_that_never_loads_the_start_page_has_not_diverged():
    route = await memory.remember(SITE, "How do I add a new manufacturer called One Take Audio?", real_run(), RunMetrics(steps=11, seconds=80, input_tokens=9000))
    past_the_start = [step(i, "click", "click_web", label, "https://elsewhere.example.com/form") for i, label in enumerate(route.labels)]
    assert memory.diverged(route, past_the_start)
    assert not memory.diverged(route, past_the_start, from_start=False)
