from pathlib import Path

import httpx

from greenlight.config import HAI_API_BASE, HAI_API_KEY


class Hai:
    def __init__(self) -> None:
        self.http = httpx.AsyncClient(
            base_url=HAI_API_BASE,
            headers={"Authorization": f"Bearer {HAI_API_KEY}"},
            timeout=60,
            follow_redirects=True,
        )

    async def create_session(self, body: dict) -> dict:
        r = await self.http.post("/sessions", json=body)
        r.raise_for_status()
        return r.json()

    async def get_session(self, session_id: str) -> dict:
        r = await self.http.get(f"/sessions/{session_id}")
        r.raise_for_status()
        return r.json()

    async def events(self, session_id: str) -> list[dict]:
        items: list[dict] = []
        page = 1
        while True:
            r = await self.http.get(f"/sessions/{session_id}/events", params={"page": page, "size": 200})
            r.raise_for_status()
            body = r.json()
            items += body["items"]
            if not body["items"] or len(items) >= body["total"]:
                return items
            page += 1

    async def post_tool_result(self, session_id: str, tool_req: dict, result: str) -> None:
        r = await self.http.post(
            f"/sessions/{session_id}/tool_results",
            json={"kind": "tool_result", "tool_req": tool_req, "result": result},
        )
        r.raise_for_status()

    async def cancel(self, session_id: str) -> None:
        r = await self.http.delete(f"/sessions/{session_id}")
        r.raise_for_status()

    async def download(self, url: str, path: Path) -> None:
        r = await self.http.get(url)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
