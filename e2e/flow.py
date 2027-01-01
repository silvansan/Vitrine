"""End to end: a guest uploads, the server converts, the agent downloads, the back tablet puts
files on the (fake) vMix, and the guest's own tablet view follows live. Run by e2e/run.sh."""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(os.environ["E2E_OUT"])
SERVER = "http://127.0.0.1:8000"
AGENT = "http://127.0.0.1:8090"
seed = json.loads((OUT / "seed.json").read_text())
guest_url = f"{SERVER}/g/{seed['token']}/?e={seed['event']}"


def agent_post(path, body):
    req = urllib.request.Request(AGENT + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    return json.load(urllib.request.urlopen(req, timeout=10))


def agent_state():
    return json.load(urllib.request.urlopen(AGENT + "/api/companion/state", timeout=10))


def step(text):
    print(f"[{time.strftime('%H:%M:%S')}] {text}", flush=True)


errors = []
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("E2E_CHROME") or None, args=["--no-sandbox"])

    def new_page(**kw):
        page = browser.new_context(**kw).new_page()
        page.on("pageerror", lambda e: errors.append(f"{page.url}: {e}"))
        return page

    try:
        step("guest: PIN, then upload a photo and a video")
        phone = new_page(viewport={"width": 390, "height": 844})
        phone.goto(guest_url)
        phone.fill("#pin", seed["pin"])
        phone.click(".pin-go")
        phone.wait_for_selector("[data-tab=upload]")
        phone.click("[data-tab=upload]")
        phone.set_input_files("#file-input", [str(OUT / "photo.jpg"), str(OUT / "clip.mp4")])
        phone.wait_for_function("document.querySelectorAll('.upload.done').length >= 2", timeout=120000)

        step("server: both files converted")
        state_js = f"fetch('/g/{seed['token']}/api/state?e={seed['event']}').then(r => r.json())"
        deadline = time.time() + 180
        while True:
            state = phone.evaluate(state_js)
            if len(state["set"]) == 2 and all(a["status"] == "ready" for a in state["set"]):
                break
            if any(a["status"] == "failed" for a in state["set"]) or time.time() > deadline:
                raise AssertionError(f"conversion: {[(a['name'], a['status']) for a in state['set']]}")
            time.sleep(2)
        phone.screenshot(path=str(OUT / "1-guest-set.png"))

        step("agent: pairing the back tablet and waiting for the files")
        agent_post("/api/companion/settings", {"default_input_key": "key-0001", "default_input_title": "Banner"})
        back_url = agent_post("/api/companion/pair", {"role": "back", "name": "Back tablet"})["url"]
        back = new_page(viewport={"width": 1194, "height": 834})
        back.goto(back_url)
        back.wait_for_function("document.querySelectorAll('.tile').length >= 2", timeout=120000)
        back.screenshot(path=str(OUT / "2-back-idle.png"))

        step("guest tablet view open")
        screen = phone.context.new_page()  # the same phone: signed in already
        screen.on("pageerror", lambda e: errors.append(f"{screen.url}: {e}"))
        screen.goto(f"{SERVER}/g/{seed['token']}/screen/?e={seed['event']}")
        screen.wait_for_selector(".tile")
        for size in ({"width": 390, "height": 844}, {"width": 1600, "height": 900}, {"width": 1024, "height": 700}):
            screen.set_viewport_size(size)
            screen.wait_for_timeout(300)
            fits = screen.evaluate("document.documentElement.scrollHeight <= innerHeight + 1 && "
                                   "document.querySelector('.grid').getBoundingClientRect().bottom <= innerHeight + 1")
            screen.screenshot(path=str(OUT / f"guest-screen-{size['width']}.png"))
            if size["width"] == 1600:  # the tip closes and stays closed
                screen.click(".tip-x")
                screen.wait_for_selector(".tip", state="detached")
            assert fits, f"the guest tablet view scrolls at {size}"
        screen.set_viewport_size({"width": 390, "height": 844})

        step("back: photo on the mix")
        back.click(".tile:not(:has(.ov-dur)) .thumb")
        back.wait_for_selector(".tile.live", timeout=15000)
        screen.wait_for_function("document.body.innerText.includes('Your picture is on screen')", timeout=10000)
        assert agent_state()["status"]["engine"].get("asset_id"), "the engine shows nothing"
        screen.screenshot(path=str(OUT / "3-guest-screen-live.png"))

        step("back: video on the mix, with transport")
        back.click(".tile:has(.ov-dur) .thumb")
        back.wait_for_selector(".transport", timeout=15000)
        screen.wait_for_function("document.body.innerText.includes('Your video is on screen')", timeout=10000)
        back.screenshot(path=str(OUT / "4-back-video.png"))

        step("back: back to the banner")
        back.click(".default-btn")
        back.wait_for_function("!document.querySelector('.tile.live')", timeout=15000)
        screen.wait_for_function("document.body.innerText.includes('Screen shows the banner')", timeout=10000)

        step("pulpit: files per page chosen on the tablet itself")
        pulpit_url = agent_post("/api/companion/pair", {"role": "pulpit", "name": "Pulpit tablet"})["url"]
        pulpit = new_page(viewport={"width": 1024, "height": 600})
        pulpit.goto(pulpit_url)
        pulpit.wait_for_selector(".per-page", timeout=15000)
        pulpit.select_option(".per-page", "8")
        pulpit.wait_for_function("getComputedStyle(document.querySelector('.grid')).getPropertyValue('--cols').trim() === '4'")
        pulpit.reload()  # remembered by the agent
        pulpit.wait_for_function("(document.querySelector('.per-page') || {}).value === '8'", timeout=15000)
        pulpit.wait_for_selector(".tile")
        ratio = pulpit.evaluate("(() => { const r = document.querySelector('.thumb').getBoundingClientRect(); return r.width / r.height; })()")
        assert 1.2 < ratio < 2, f"the pictures are squeezed: {ratio}"
        pulpit.screenshot(path=str(OUT / "6-pulpit-8.png"))

        step("guest page in German")
        german = new_page(viewport={"width": 390, "height": 844}, extra_http_headers={"Accept-Language": "de"})
        german.goto(guest_url)
        german.fill("#pin", seed["pin"])
        german.click(".pin-go")
        german.wait_for_selector("text=Hallo Maria")
        german.wait_for_selector(".set-item")
        german.screenshot(path=str(OUT / "5-guest-german.png"))
    except Exception:
        for name, page in (("failure-phone", locals().get("phone")), ("failure-back", locals().get("back")),
                           ("failure-screen", locals().get("screen"))):
            if page:
                try:
                    page.screenshot(path=str(OUT / f"{name}.png"))
                except Exception:
                    pass
        raise
    finally:
        browser.close()

if errors:
    print("script errors on the pages:", *errors, sep="\n  ")
    sys.exit(1)
step("all good")
