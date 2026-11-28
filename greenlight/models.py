from typing import Literal

from pydantic import BaseModel

StepKind = Literal["click", "type", "navigate", "scroll", "key", "wait", "tool", "other"]

ShotKind = Literal["click", "type", "approval", "proof"]

TicketState = Literal[
    "queued",
    "working",
    "filming",
    "awaiting_approval",
    "executing",
    "done",
    "denied",
    "failed",
]


class Step(BaseModel):
    index: int
    kind: StepKind
    tool_name: str
    x: float | None = None
    y: float | None = None
    element: str | None = None
    text: str | None = None
    enter: bool = False
    reasoning: str = ""
    screenshot: str | None = None
    page_url: str | None = None
    page_title: str | None = None
    viewport: tuple[int, int] | None = None
    timestamp: str | None = None


class Shot(BaseModel):
    index: int
    kind: ShotKind
    image: str
    x: float | None = None
    y: float | None = None
    element: str | None = None
    typed: str | None = None
    caption: str
    audio: str | None = None
    duration_ms: int = 2600
    page_url: str | None = None


class Film(BaseModel):
    ticket_id: str
    question: str
    language: str
    title: str
    shots: list[Shot]
    total_duration_ms: int


class Approval(BaseModel):
    summary: str
    final_button: str
    x: float | None = None
    y: float | None = None


class Result(BaseModel):
    verified: bool
    confirmation_text: str
    proof_image: str | None = None


class RunMetrics(BaseModel):
    steps: int
    seconds: float
    input_tokens: int


class Metrics(BaseModel):
    run: RunMetrics | None = None
    remembered: bool = False
    baseline: RunMetrics | None = None


class Route(BaseModel):
    site: str
    intent: str
    deep_link: str | None = None
    labels: list[str] = []
    pitfalls: list[str] = []
    verified_at: str | None = None
    runs: list[RunMetrics] = []


class Ticket(BaseModel):
    id: str
    question: str
    target: str = "nopcommerce"
    language: str = "en"
    customer: str = "Alex at Northwind"
    state: TicketState = "queued"
    created_at: str
    session_id: str | None = None
    warm_steps: int = 0
    agent_view_url: str | None = None
    live_steps: list[Step] = []
    film: Film | None = None
    approval: Approval | None = None
    result: Result | None = None
    metrics: Metrics = Metrics()
    route: Route | None = None
    route_repaired: bool = False
    error: str | None = None
    zendesk_ticket_id: int | None = None
    zendesk_posted: list[str] = []
