import asyncio

from greenlight import zendesk
from greenlight.models import Approval, Result, Ticket


class FakeZendesk:
    def __init__(self) -> None:
        self.tickets = [{"id": 42, "status": "new", "tags": [], "subject": "Billing group", "description": "How do I create a group called Billing Team?", "requester_name": "Sam Rivers"}]
        self.tagged: list[int] = []
        self.comments: list[tuple[int, str, bool, dict]] = []

    async def new_tickets(self):
        return [t for t in self.tickets if zendesk.TAG not in t["tags"]]

    async def tag(self, ticket_id):
        self.tagged.append(ticket_id)
        next(t for t in self.tickets if t["id"] == ticket_id)["tags"].append(zendesk.TAG)

    async def comment(self, ticket_id, body, public=True, **fields):
        self.comments.append((ticket_id, body, public, fields))


class FakeRunner:
    def __init__(self) -> None:
        self.tickets: dict[str, Ticket] = {}
        self.saved = 0

    async def create(self, question, language="en", customer=None, target="nopcommerce"):
        t = Ticket(id="abc", question=question, target=target, customer=customer, created_at="now")
        self.tickets[t.id] = t
        return t

    def save(self, t):
        self.saved += 1


def test_new_ticket_flows_through_each_state_once():
    zd, runner = FakeZendesk(), FakeRunner()

    async def run():
        await zendesk.sync(runner, zd)
        await zendesk.sync(runner, zd)
        assert list(runner.tickets) == ["abc"]
        t = runner.tickets["abc"]
        assert (t.zendesk_ticket_id, t.target, t.customer) == (42, "zendesk", "Sam Rivers")
        assert t.question == "Billing group\n\nHow do I create a group called Billing Team?"
        assert zd.tagged == [42] and zd.comments == []

        t.approval = Approval(summary="Create group", final_button="Save")
        t.state = "awaiting_approval"
        await zendesk.sync(runner, zd)
        await zendesk.sync(runner, zd)
        t.result = Result(verified=True, confirmation_text="Group created")
        t.state = "done"
        await zendesk.sync(runner, zd)
        await zendesk.sync(runner, zd)

    asyncio.run(run())
    assert len(zd.comments) == 2
    (i1, b1, p1, f1), (i2, b2, p2, f2) = zd.comments
    assert i1 == i2 == 42 and p1 and p2
    assert "one click before Save" in b1 and "/?t=abc" in b1 and f1 == {}
    assert "Group created" in b2 and f2 == {"status": "solved"}
    assert runner.tickets["abc"].zendesk_posted == ["awaiting_approval", "done"]


def test_failed_posts_internal_note_and_denied_posts_once():
    zd, runner = FakeZendesk(), FakeRunner()
    runner.tickets["f"] = Ticket(id="f", question="q", created_at="now", state="failed", error="boom", zendesk_ticket_id=7)
    runner.tickets["d"] = Ticket(id="d", question="q", created_at="now", state="denied", zendesk_ticket_id=8)
    zd.tickets = []

    async def run():
        await zendesk.sync(runner, zd)
        await zendesk.sync(runner, zd)

    asyncio.run(run())
    assert [(c[0], c[2]) for c in zd.comments] == [(7, False), (8, True)]
    assert "boom" in zd.comments[0][1]


def test_question_uses_subject_when_it_is_a_question():
    assert zendesk.question({"subject": "How do I add a group?", "description": "please help"}) == "How do I add a group?"


def test_unverified_done_reports_page_message_and_stays_open():
    t = Ticket(id="u", question="q", created_at="now", state="done", zendesk_ticket_id=9,
               approval=Approval(summary="s", final_button="Save"),
               result=Result(verified=False, confirmation_text="Name has already been taken"))
    body, public, fields = zendesk.reply(t)
    assert "already been taken" in body and "did not save" in body and public and fields == {}
