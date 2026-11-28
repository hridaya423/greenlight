from greenlight.models import Step, StepKind

KINDS: dict[str, StepKind] = {
    "click_web": "click",
    "write": "type",
    "go_to_web": "navigate",
    "wait_web": "wait",
    "scroll_web": "scroll",
    "press_keys_web": "key",
    "answer": "tool",
    "request_approval": "tool",
}


def parse_events(raw_items: list[dict]) -> list[Step]:
    steps: list[Step] = []
    obs: dict = {}
    for item in raw_items:
        if item["type"] != "AgentEvent":
            continue
        data = item["data"]
        if data["kind"] == "observation_event":
            obs = data
        elif data["kind"] == "policy_event":
            meta = obs.get("metadata", {})
            viewport = meta.get("viewport_size")
            for req in data["tool_reqs"]:
                args = req["args"]
                steps.append(
                    Step(
                        index=len(steps),
                        kind=KINDS.get(req["tool_name"], "other"),
                        tool_name=req["tool_name"],
                        x=args.get("x"),
                        y=args.get("y"),
                        element=args.get("element"),
                        text=args.get("text"),
                        enter=bool(args.get("enter")),
                        reasoning=data.get("reasoning_content") or "",
                        screenshot=obs.get("image", {}).get("source"),
                        page_url=meta.get("url"),
                        page_title=meta.get("title"),
                        viewport=tuple(viewport) if viewport else None,
                        timestamp=item["timestamp"],
                    )
                )
    return steps
