"""Optional real Chromium end-to-end smoke test and screenshot.
Requires playwright and Chromium; not needed for the core test suite.
"""
import os
from pathlib import Path
import threading
from http.server import ThreadingHTTPServer

from playwright.sync_api import expect, sync_playwright
from casepilot.agent import EvidenceAgent, ROOT
from casepilot.__main__ import handler


def main():
    server = ThreadingHTTPServer(("127.0.0.1",0),handler(EvidenceAgent()))
    thread = threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    url=f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_PATH"),
                headless=True, args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1440,"height":1080},device_scale_factor=1)
            errors=[]; page.on("pageerror",lambda error: errors.append(str(error)))
            page.goto(url)
            page.get_by_role("button",name="03 / Compare").click()
            expect(page.locator("#status")).to_have_text("ANSWERED")
            assert page.get_by_text("North: 56 late of 300",exact=False).count()==1
            assert page.get_by_text("South: 48 late of 300",exact=False).count()==1
            assert page.locator("#trace .trace-item").count()==3
            assert page.locator("#refs .ref").count()==6
            page.get_by_role("button",name="[M01]",exact=True).first.click()
            assert "highlight" in page.locator("#ref-M01").get_attribute("class")
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=str(ROOT/"docs/dashboard.png"),full_page=True)
            page.get_by_role("button",name="01 / Investigate").click()
            expect(page.locator("#status")).to_have_text("PARTIAL")
            assert page.locator(".claim.hypothesis").count()==1
            page.locator("#question").fill("How many moons orbit Jupiter?")
            page.get_by_role("button",name="Run agent").click()
            expect(page.locator("#status")).to_have_text("ABSTAINED")
            assert page.locator("#claims .claim").count()==0
            mobile=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1)
            mobile.goto(url)
            mobile.get_by_role("button",name="04 / Policy").click()
            expect(mobile.locator("#status")).to_have_text("ANSWERED")
            assert mobile.evaluate("document.documentElement.scrollWidth === window.innerWidth")
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown();server.server_close();thread.join()
    print("Chromium smoke passed: compare, citations, investigate, abstain, mobile policy.")


if __name__=="__main__":
    main()
