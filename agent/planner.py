"""LLM planner + tool-calling agent loop (Claude tool use)."""
import os, time
from anthropic import AsyncAnthropic
from .browser import Browser

SYSTEM = """You are a browser agent. Complete the user's task in the browser using the tools.
After every action you get the page text and a numbered list of interactive elements; refer to elements by id.
Be efficient. Never enter real personal, payment or credential data unless it is given in the task.
When the task is complete (or impossible), call `done` with a one-sentence spoken confirmation."""

TOOLS = [
    {"name": "goto", "description": "Open a URL.", "input_schema": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}},
    {"name": "click", "description": "Click element by id.", "input_schema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]}},
    {"name": "fill", "description": "Type text into an input by id (replaces content).", "input_schema": {"type": "object", "properties": {"id": {"type": "integer"}, "text": {"type": "string"}}, "required": ["id", "text"]}},
    {"name": "select", "description": "Choose a dropdown option by visible label.", "input_schema": {"type": "object", "properties": {"id": {"type": "integer"}, "option": {"type": "string"}}, "required": ["id", "option"]}},
    {"name": "press", "description": "Press a keyboard key, e.g. Enter.", "input_schema": {"type": "object", "properties": {"key": {"type": "string"}}, "required": ["key"]}},
    {"name": "scroll", "description": "Scroll the page.", "input_schema": {"type": "object", "properties": {"direction": {"type": "string", "enum": ["up", "down"]}}}},
    {"name": "done", "description": "Finish. `summary` is spoken to the user; `success` says whether the task was achieved.", "input_schema": {"type": "object", "properties": {"summary": {"type": "string"}, "success": {"type": "boolean"}}, "required": ["summary", "success"]}},
]

client = AsyncAnthropic()

async def run_task(task: str, browser: Browser, max_steps: int = 15, start_url: str | None = None) -> dict:
    t0 = time.perf_counter()
    if start_url:
        await browser.page.goto(start_url, wait_until="domcontentloaded")
    obs = await browser.observe()
    messages = [{"role": "user", "content": f"TASK: {task}\n\nCurrent page:\n{obs}"}]
    trace, llm_time = [], 0.0
    for step in range(max_steps):
        t = time.perf_counter()
        resp = await client.messages.create(model=os.getenv("MODEL", "claude-sonnet-5-5"), max_tokens=1024,
                                            system=SYSTEM, tools=TOOLS, messages=messages)
        llm_time += time.perf_counter() - t
        messages.append({"role": "assistant", "content": resp.content})
        calls = [b for b in resp.content if b.type == "tool_use"]
        if not calls:
            messages.append({"role": "user", "content": "Use a tool, or call done."})
            continue
        results = []
        for c in calls:
            trace.append({"tool": c.name, "args": c.input})
            if c.name == "done":
                return {"summary": c.input["summary"], "success": c.input.get("success", True), "steps": step + 1,
                        "trace": trace, "latency": time.perf_counter() - t0, "llm_time": llm_time, "error": None}
            try:
                out = await browser.run_tool(c.name, c.input)
            except Exception as e:
                out = f"ERROR: {type(e).__name__}: {str(e)[:200]}\n" + await browser.observe()
            results.append({"type": "tool_result", "tool_use_id": c.id, "content": out})
        # keep context small: only the latest observation stays in full
        for m in messages[:-1]:
            if m["role"] == "user" and isinstance(m["content"], list):
                for r in m["content"]:
                    r["content"] = r["content"][:300] + " …(truncated)"
        messages.append({"role": "user", "content": results})
    return {"summary": "I ran out of steps before finishing.", "success": False, "steps": max_steps, "trace": trace,
            "latency": time.perf_counter() - t0, "llm_time": llm_time, "error": "max_steps"}
