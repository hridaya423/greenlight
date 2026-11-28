import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from greenlight.runner import Runner


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--auto-approve", action="store_true")
    parser.add_argument("--lang", default="en")
    args = parser.parse_args()
    runner = Runner()
    t = await runner.create(args.question, args.lang)
    print(f"ticket {t.id}", flush=True)
    seen = None
    steps = 0
    while True:
        if t.state != seen:
            seen = t.state
            run = t.metrics.run
            print(f"[{run.seconds if run else 0:>6}s] {t.state}  steps={run.steps if run else 0}  session={t.session_id}", flush=True)
            if t.state == "awaiting_approval":
                print(f"  approval: {t.approval.model_dump_json()}", flush=True)
                print(f"  film: {len(t.film.shots)} shots, {t.film.total_duration_ms} ms", flush=True)
                if args.auto_approve:
                    await runner.approve(t.id)
                    continue
                break
            if t.state in ("done", "denied", "failed"):
                break
        if len(t.live_steps) != steps:
            for s in t.live_steps[steps:]:
                print(f"    step {s.index:>2} {s.kind:<8} {s.tool_name:<16} {s.element or s.text or ''} -> {s.screenshot}", flush=True)
            steps = len(t.live_steps)
        await asyncio.sleep(0.5)
    print(f"state: {t.state}")
    print(f"error: {t.error}")
    print(f"result: {t.result.model_dump_json() if t.result else None}")
    print(f"metrics: {t.metrics.model_dump_json()}")
    print(f"route_repaired: {t.route_repaired}")


asyncio.run(main())
