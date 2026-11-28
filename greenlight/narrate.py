import asyncio
import json
import re
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

from greenlight.llm import ask
from greenlight.models import Shot

load_dotenv()

VOICE_MODEL = "eleven_flash_v2_5"
VOICE_ID = "EXAVITQu4vr4xnSDxMaL"
BITRATE_KBPS = 128

PROMPT = """A customer asked their support team: "{question}"

A teammate just did it for them in their own admin account and recorded each step. You write the voice-over for that short screen recording. The customer watches it to decide whether to let us press the final button.

Write like a friendly colleague talking someone through their screen, out loud:
- Second person, present tense, one short spoken sentence per shot, ideally under 10 words.
- Name the thing on screen the way a person would say it: "Open Catalog in the left menu", "Pick Manufacturers", "Hit Add new up top", "Type the name, One Take Test".
- Never mention an agent, AI, a bot, a click target, coordinates, colours of buttons or field types.
- Vary the verbs. No "Next," or "Now," at the start of every line. No exclamation marks.
- The last shot is the pause before {final_button}. Write any short line for it; it will be replaced.
- Say what the thing is called on screen, not what it looks like: "Open People in the left sidebar", never "Open People Teams icon".
- Write everything in {language_name}. In French address the customer as "vous" throughout. Keep on-screen labels exactly as they appear (they are in English).
- Plain spoken words only: no semicolons, no quotation marks, no brackets.

Also write a title of 3 to 5 words for the film, in {language_name}, like "Add a manufacturer".

Shots:
{shots}

Reply with only JSON: {{"title": "...", "captions": ["...", ...]}} with exactly {count} captions, in order."""

LANGUAGES = {"en": "English", "fr": "French"}

FALLBACK = {
    "en": ("Here's how", "Click {label}.", "In {label}, type {typed}.", "Everything is filled in. I stopped before {button}, so nothing is saved yet."),
    "fr": ("Voici comment faire", "Cliquez sur {label}.", "Dans {label}, saisissez {typed}.", "Tout est rempli. Je me suis arrêté avant {button}, donc rien n'est encore enregistré."),
}

NOUNS = re.compile(r"\s+(menu item|button|input field|field|link|tab|checkbox|dropdown)\b.*", re.I)
COLOURS = re.compile(r"^(blue|green|red|grey|gray|white|orange)\s+", re.I)


def label(element: str) -> str:
    quoted = re.search(r"[\"'“]([^\"'”]+)[\"'”]", element)
    return quoted.group(1) if quoted else COLOURS.sub("", NOUNS.sub("", element)).strip()


def fallback_captions(language: str, shots: list[Shot]) -> tuple[str, list[str]]:
    title, click, type_, approval = FALLBACK.get(language, FALLBACK["en"])
    captions = [
        approval.format(button=s.element) if s.kind == "approval" else (type_ if s.kind == "type" else click).format(label=label(s.element), typed=s.typed)
        for s in shots
    ]
    return title, captions


async def write_captions(question: str, language: str, shots: list[Shot], reasoning: list[str]) -> tuple[str, list[str]]:
    lines = "\n".join(
        f"{i + 1}. [{s.kind}] element: {s.element}" + (f" | typed: {s.typed}" if s.typed else "") + f" | why: {r}"
        for i, (s, r) in enumerate(zip(shots, reasoning))
    )
    prompt = PROMPT.format(
        question=question,
        final_button=shots[-1].element,
        language_name=LANGUAGES.get(language, "English"),
        shots=lines,
        count=len(shots),
    )
    try:
        text = await ask(prompt)
        data = json.loads(text[text.index("{") : text.rindex("}") + 1])
        captions = [str(c).strip() for c in data["captions"]]
        if len(captions) != len(shots) or not all(captions):
            raise ValueError("caption count")
        captions[-1] = FALLBACK.get(language, FALLBACK["en"])[3].format(button=shots[-1].element)
        return str(data["title"]).strip(), captions
    except Exception:
        return fallback_captions(language, shots)


async def speak(client: httpx.AsyncClient, text: str, language: str, path: Path) -> int | None:
    try:
        r = await client.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE_ID}",
            params={"output_format": f"mp3_44100_{BITRATE_KBPS}"},
            headers={"xi-api-key": os.environ.get("ELEVENLABS_API_KEY", "")},
            json={"text": text, "model_id": VOICE_MODEL, "language_code": language, "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}},
        )
        r.raise_for_status()
    except Exception:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(r.content)
    return len(r.content) * 8 // BITRATE_KBPS


async def voice(captions: list[str], language: str, paths: list[Path]) -> list[int | None]:
    async with httpx.AsyncClient(timeout=8) as client:
        return await asyncio.gather(*(speak(client, c, language, p) for c, p in zip(captions, paths)))
