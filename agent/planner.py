"""LLM planner + tool-calling agent loop.
Works with any OpenAI-compatible API: Gemini (free tier), Groq (free tier), Ollama (local, free), OpenAI."""
import asyncio, json, os, time
from openai import AsyncOpenAI, BadRequestError, RateLimitError
from .browser import Browser

SYSTEM = """You are a browser agent. Complete the user's task in the browser using the tools.
After every action you get the page text and a numbered list of interactive elements; refer to elements by id.
Be efficient. Never enter real personal, payment or credential data unless it is given in the task.
After EVERY action, check the new page: if the task's goal is already achieved (or the answer is visible), call `done`
immediately with a one-sentence spoken confirmation. Do not repeat an action that already worked.
If the task is impossible, call `done` with success=false."""

def _fn(name, desc, props, req):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": req}}}

TOOLS = [
    _fn("goto", "Open a URL.", {"url": {"type": "string"}}, ["url"]),
    _fn("click", "Click element by id.", {"id": {"type": "integer"}}, ["id"]),
    _fn("fill", "Type text into an input by id (replaces content).", {"id": {"type": "integer"}, "text": {"type": "string"}}, ["id", "text"]),
    _fn("select", "Choose a dropdown option by visible label.", {"id": {"type": "integer"}, "option": {"type": "string"}}, ["id", "option"]),
    _fn("press", "Press a keyboard key, e.g. Enter.", {"key": {"type": "string"}}, ["key"]),
    _fn("scroll", "Scroll the page.", {"direction": {"type": "string", "enum": ["up", "down"]}}, []),
    _fn("done", "Finish. `summary` is spoken to the user; `success` says whether the task was achieved.",
        {"summary": {"type": "string"}, "success": {"type": "boolean"}}, ["summary", "success"]),
]

client = AsyncOpenAI(base_url=os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"),
                     api_key=os.getenv("LLM_API_KEY") or "none")
MODEL = os.getenv("MODEL", "gemini-3.5-flash-lite")
if not os.getenv("LLM_API_KEY") and "localhost" not in str(client.base_url):
    raise SystemExit("LLM_API_KEY is empty in .env - add your Gemini key (https://aistudio.google.com/apikey)")

async def _chat(messages):
    for attempt in range(5):  # free tiers rate-limit: back off and retry
        try:
            return await client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS, tool_choice="auto")
        except RateLimitError:
            await asyncio.sleep(2 ** attempt * 5)
        except BadRequestError as e:  # some models occasionally emit an invalid tool call: just resample
            if "tool call validation" not in str(e) or attempt == 4:
                raise
    raise RuntimeError("rate limited after 5 retries")

async def run_task(task: str, browser: Browser, max_steps: int = 15, start_url: str | None = None) -> dict:
    t0 = time.perf_counter()
    if start_url:
        await browser.page.goto(start_url, wait_until="domcontentloaded")
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"TASK: {task}\n\nCurrent page:\n{await browser.observe()}"}]
    trace, llm_time = [], 0.0
    for step in range(max_steps):
        t = time.perf_counter()
        msg = (await _chat(messages)).choices[0].message
        llm_time += time.perf_counter() - t
        calls = msg.tool_calls or []
        messages.append({"role": "assistant", "content": msg.content or "",
                         **({"tool_calls": [c.model_dump() for c in calls]} if calls else {})})
        if not calls:
            messages.append({"role": "user", "content": "Use a tool, or call done."})
            continue
        # keep context small: shrink older page observations
        for m in messages:
            if m["role"] == "tool" and len(m["content"]) > 300:
                m["content"] = m["content"][:300] + " …(truncated)"
        for c in calls:
            args = json.loads(c.function.arguments or "{}")
            trace.append({"tool": c.function.name, "args": args})
            if c.function.name == "done":
                return {"summary": args.get("summary", ""), "success": args.get("success", True), "steps": step + 1,
                        "trace": trace, "latency": time.perf_counter() - t0, "llm_time": llm_time, "error": None}
            try:
                out = await browser.run_tool(c.function.name, args)
            except Exception as e:
                out = f"ERROR: {type(e).__name__}: {str(e)[:200]}\n" + await browser.observe()
            left = max_steps - step - 1
            out += f"\n--- {left} steps left. Is the task done? If yes, call done now. ---"
            messages.append({"role": "tool", "tool_call_id": c.id, "content": out})
    return {"summary": "I ran out of steps before finishing.", "success": False, "steps": max_steps, "trace": trace,
            "latency": time.perf_counter() - t0, "llm_time": llm_time, "error": "max_steps"}
