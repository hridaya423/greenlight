import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

HAI_API_KEY = os.environ["HAI_API_KEY"]
HAI_API_BASE = os.environ.get("HAI_API_BASE", "https://agp.eu.hcompany.ai/api/v2")
RUNS_DIR = ROOT / "data" / "runs"
WEB_DIST = ROOT / "web" / "dist"
PUBLIC_URL = os.environ.get("PUBLIC_URL", "http://localhost:8787").rstrip("/")


class Preset(BaseModel):
    question: str
    language: str = "en"


class Target(BaseModel):
    key: str
    name: str
    kind: str
    site: str
    start_url: str
    sign_in: str = ""
    browser_profile_id: str | None = None
    presets: list[Preset] = []


TARGETS_FILE = ROOT / "data" / "targets.json"

NOPCOMMERCE = Target(
    key="nopcommerce",
    name="nopCommerce",
    kind="Store back office",
    site="admin-demo.nopcommerce.com",
    start_url="https://admin-demo.nopcommerce.com/admin",
    sign_in="If a login page appears, log in with the demo credentials shown on it (email admin@yourstore.com, password admin). If a Cloudflare check appears, wait or tick its checkbox.",
    presets=[
        Preset(question="How do I add a new manufacturer called Northwind Audio?"),
        Preset(question="How do I create a product category called Camping Gear?"),
        Preset(question="Comment ajouter un fabricant appelé Atelier Lumière ?", language="fr"),
    ],
)

ORANGEHRM = Target(
    key="orangehrm",
    name="OrangeHRM",
    kind="HR software",
    site="opensource-demo.orangehrmlive.com",
    start_url="https://opensource-demo.orangehrmlive.com",
    sign_in="If a login page appears, log in with the demo credentials shown on it (Username Admin, Password admin123).",
    presets=[
        Preset(question="How do I add our new hire, Sam Rivers?"),
        Preset(question="How do I add a job title called Data Analyst?"),
        Preset(question="Comment ajouter un poste appelé Analyste Produit ?", language="fr"),
    ],
)


TOOLSHOP = Target(
    key="toolshop",
    name="Tool Shop",
    kind="Online shop",
    site="practicesoftwaretesting.com",
    start_url="https://practicesoftwaretesting.com/auth/login",
    sign_in="You are the shopper Jane Doe. If a login page appears, log in with email customer@practicesoftwaretesting.com and password welcome01, typing each exactly once. Account pages are under the user menu at the top right. The profile form will not save while Phone or State is empty: fill State from the address, and if Phone is empty type 07700900123.",
    presets=[
        Preset(question="I just moved to 221B Baker Street, London, England, NW1 6XE, United Kingdom. How do I change my address?"),
        Preset(question="The pliers I ordered arrived damaged. How do I send them back?"),
        Preset(question="J'ai déménagé au 12 rue de Rivoli, 75004 Paris, Île-de-France, France. Comment changer mon adresse ?", language="fr"),
    ],
)

PARABANK = Target(
    key="parabank",
    name="ParaBank",
    kind="Online bank",
    site="parabank.parasoft.com",
    start_url="https://parabank.parasoft.com/parabank/index.htm",
    sign_in="You are the bank customer John Smith. If a login form appears, log in with username john and password demo.",
    presets=[
        Preset(question="How do I pay my 45 dollar electricity bill? The payee is London Energy, 1 Canada Square, London, England, E14 5AB, phone 02079460000, account 44556."),
    ],
)

JELLYFIN = Target(
    key="jellyfin",
    name="Jellyfin",
    kind="Streaming service",
    site="demo.jellyfin.org",
    start_url="https://demo.jellyfin.org/stable/web/",
    sign_in="If a sign-in page appears, sign in with username demo and leave the password empty. Account settings are under the user icon at the top right.",
    presets=[
        Preset(question="How do I stop the next episode from playing automatically?"),
    ],
)


def zendesk(subdomain: str) -> Target:
    return Target(
        key="zendesk",
        name="Zendesk",
        kind="Helpdesk",
        site=f"{subdomain}.zendesk.com",
        start_url=f"https://{subdomain}.zendesk.com/admin/home",
        browser_profile_id=os.environ.get("HAI_BROWSER_PROFILE_ID") or None,
        presets=[
            Preset(question="How do I create a group called Returns Team?"),
            Preset(question="How do I set up a macro called Warm Welcome that adds the comment 'Thanks for reaching out, we are on it.'?"),
            Preset(question="How do I add a text ticket field called Order Number?"),
        ],
    )


BUILT_IN = ([zendesk(os.environ["ZENDESK_SUBDOMAIN"])] if os.environ.get("ZENDESK_SUBDOMAIN") else []) + [TOOLSHOP, JELLYFIN, PARABANK, NOPCOMMERCE, ORANGEHRM]
DEFAULT = BUILT_IN[0].key
GENERIC_SIGN_IN = "If a login page appears and credentials are shown on it, use them."


def custom_targets() -> list[Target]:
    return [Target.model_validate(t) for t in json.loads(TARGETS_FILE.read_text())] if TARGETS_FILE.exists() else []


def load_targets() -> dict[str, Target]:
    return {t.key: t for t in BUILT_IN + custom_targets()}


def add_target(url: str, name: str) -> Target:
    start_url = url.strip() if "://" in url else f"https://{url.strip()}"
    host = urlsplit(start_url).netloc.lower().removeprefix("www.")
    target = Target(
        key=host,
        name=name.strip() or host,
        kind="Added just now",
        site=host,
        start_url=start_url,
        sign_in=GENERIC_SIGN_IN,
    )
    kept = [t for t in custom_targets() if t.key != target.key]
    TARGETS_FILE.parent.mkdir(parents=True, exist_ok=True)
    TARGETS_FILE.write_text(json.dumps([t.model_dump() for t in kept + [target]], indent=2, ensure_ascii=False))
    return target
