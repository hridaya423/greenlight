import os
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from greenlight import config  # noqa: E402, F401  loads .env

h = httpx.Client(base_url=f"https://{os.environ['ZENDESK_SUBDOMAIN']}.zendesk.com/api/v2", headers={"Authorization": f"Bearer {os.environ['ZENDESK_OAUTH_TOKEN']}"}, timeout=30)
NAMES = {"Billing Team", "Warm Welcome", "Order Number"}
for kind, key, title in (("groups", "groups", "name"), ("macros", "macros", "title"), ("ticket_fields", "ticket_fields", "title")):
    items = h.get(f"/{kind}.json").json()[key]
    print(kind, [(i[title], i["created_at"][:10]) for i in items if i["created_at"].startswith("2026-11-28")])
    for i in items:
        if i[title] in NAMES and i["created_at"].startswith("2026-11-28"):
            print("  delete", i[title], h.delete(f"/{kind}/{i['id']}.json").status_code)
