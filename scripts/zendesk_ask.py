import argparse
import os
import re
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from greenlight import config  # noqa: F401  loads .env


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--name", default="Sam Rivers")
    args = parser.parse_args()
    subdomain = os.environ["ZENDESK_SUBDOMAIN"]
    email = re.sub(r"[^a-z0-9]+", ".", args.name.lower()).strip(".") + "@example.com"
    r = httpx.post(
        f"https://{subdomain}.zendesk.com/api/v2/tickets.json",
        headers={"Authorization": f"Bearer {os.environ['ZENDESK_OAUTH_TOKEN']}"},
        json={"ticket": {"subject": args.question, "comment": {"body": args.question}, "requester": {"name": args.name, "email": email}}},
        timeout=30,
    )
    r.raise_for_status()
    ticket_id = r.json()["ticket"]["id"]
    print(ticket_id)
    print(f"https://{subdomain}.zendesk.com/agent/tickets/{ticket_id}")


main()
