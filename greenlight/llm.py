import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

MODEL = os.environ.get("LLM_MODEL", "openai/gpt-oss-120b")
BASE = os.environ.get("LLM_BASE", "https://api.groq.com/openai/v1")


async def ask(prompt: str, max_tokens: int = 1200) -> str:
    async with httpx.AsyncClient(timeout=10) as client:
        reply = await client.post(
            f"{BASE}/chat/completions",
            headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
            json={"model": MODEL, "max_tokens": max_tokens, "reasoning_effort": "low", "messages": [{"role": "user", "content": prompt}]},
        )
        reply.raise_for_status()
        return reply.json()["choices"][0]["message"]["content"]
