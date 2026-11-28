import sys, os
from playwright.sync_api import sync_playwright
here = os.path.dirname(os.path.abspath(__file__))
a, b, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
os.makedirs(out, exist_ok=True)
with sync_playwright() as p:
    br = p.chromium.launch(headless=True)
    pg = br.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
    pg.goto("file://" + here + "/overlay.html"); pg.wait_for_timeout(600)
    for i in range(a, b):
        pg.evaluate(f"render({i/30})")
        pg.screenshot(path=f"{out}/{i:05d}.png", omit_background=True)
