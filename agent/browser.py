"""Async Playwright executor. Pages are observed as a numbered list of interactive elements."""
import os
from playwright.async_api import async_playwright, Page

SNAPSHOT_JS = """
() => {
  const els = [...document.querySelectorAll('a,button,input,textarea,select,[role=button],[role=link],[onclick]')]
    .filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; });
  return els.slice(0, 150).map((e, i) => {
    e.setAttribute('data-agent-id', i);
    const label = (e.innerText || e.value || e.placeholder || e.getAttribute('aria-label') || e.getAttribute('data-test') || e.name || e.id || e.className || e.getAttribute('href') || '').toString().trim().slice(0, 80);
    const type = e.type ? `[${e.type}]` : '';
    return `${i}: <${e.tagName.toLowerCase()}${type}> ${label}`;
  }).join('\\n');
}
"""

class Browser:
    async def start(self):
        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(headless=os.getenv("HEADLESS", "1") == "1")
        self.page: Page = await self._browser.new_page()
        self.page.set_default_timeout(10_000)
        return self

    async def close(self):
        await self._browser.close()
        await self._pw.stop()

    async def observe(self) -> str:
        text = (await self.page.inner_text("body"))[:2500]
        elements = await self.page.evaluate(SNAPSHOT_JS)
        return f"URL: {self.page.url}\nTITLE: {await self.page.title()}\n--- TEXT ---\n{text}\n--- ELEMENTS ---\n{elements}"

    def _el(self, i: int):
        return self.page.locator(f'[data-agent-id="{i}"]').first

    async def run_tool(self, name: str, args: dict) -> str:
        p = self.page
        if name == "goto":
            await p.goto(args["url"], wait_until="domcontentloaded")
        elif name == "click":
            await self._el(args["id"]).click()
            await p.wait_for_load_state("domcontentloaded")
        elif name == "fill":
            await self._el(args["id"]).fill(args["text"])
        elif name == "select":
            await self._el(args["id"]).select_option(label=args["option"])
        elif name == "press":
            await p.keyboard.press(args["key"])
            await p.wait_for_load_state("domcontentloaded")
        elif name == "scroll":
            await p.mouse.wheel(0, 800 if args.get("direction", "down") == "down" else -800)
        else:
            return f"Unknown tool {name}"
        return await self.observe()
