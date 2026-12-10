"""Run the 20-task eval: success rate, P50/P95 latency, failure taxonomy.
Usage: python -m eval.run_eval [--ids 1,2,3] [--out eval/results.json]"""
import argparse, asyncio, json, statistics, time
from collections import Counter
from dotenv import load_dotenv
load_dotenv()
from agent.browser import Browser
from agent.planner import run_task

async def check(b: Browser, r: dict, c: dict) -> bool:
    if "url" in c: return c["url"] in b.page.url
    if "text" in c: return c["text"].lower() in (await b.page.inner_text("body")).lower()
    if "js" in c: return bool(await b.page.evaluate(f"() => {c['js']}"))
    if "summary" in c: return c["summary"].lower() in r["summary"].lower()
    if "summary_nonempty" in c: return r["success"] and len(r["summary"]) > 10
    return False

def classify(r: dict, ok: bool) -> str | None:
    if ok: return None
    if r.get("error") == "max_steps": return "max_steps"
    if r.get("error"): return "exception"
    if not r["success"]: return "agent_gave_up"
    if any("ERROR" in str(t) for t in r["trace"]): return "action_error"
    return "wrong_result"  # agent claimed success but check failed (hallucinated success)

def pct(xs, p):
    xs = sorted(xs); k = (len(xs) - 1) * p / 100
    f = int(k); return xs[f] + (xs[min(f + 1, len(xs) - 1)] - xs[f]) * (k - f)

async def main(ids, out):
    tasks = [t for t in json.load(open("eval/tasks.json")) if not ids or t["id"] in ids]
    rows = []
    for t in tasks:
        b = await Browser().start()
        try:
            r = await asyncio.wait_for(run_task(t["task"], b, start_url=t["start"]), timeout=180)
            state_ok = await check(b, r, t["check"])
            ok = state_ok and r.get("error") != "max_steps"  # must finish on its own, not just end in the right state
        except Exception as e:
            r = {"summary": "", "success": False, "steps": 0, "trace": [], "latency": 180.0, "llm_time": 0, "error": f"{type(e).__name__}: {str(e)[:150]}"}
            ok = state_ok = False
        finally:
            await b.close()
        row = {"id": t["id"], "task": t["task"], "ok": ok, "state_ok": state_ok, "failure": classify(r, ok), **{k: r[k] for k in ("latency", "llm_time", "steps", "summary")}}
        rows.append(row)
        print(f"[{'PASS' if ok else 'FAIL'}] #{t['id']:>2} {r['latency']:6.1f}s {r['steps']:>2} steps  {row['failure'] or ''} {r.get('error') or ''}  {t['task'][:60]}")
    lat = [r["latency"] for r in rows]
    summary = {
        "n": len(rows), "success_rate": round(sum(r["ok"] for r in rows) / len(rows), 3),
        "latency_p50_s": round(pct(lat, 50), 2), "latency_p95_s": round(pct(lat, 95), 2),
        "state_success_rate": round(sum(r["state_ok"] for r in rows) / len(rows), 3),
        "mean_steps": round(statistics.mean(r["steps"] for r in rows), 1),
        "failure_taxonomy": dict(Counter(r["failure"] for r in rows if r["failure"])),
        "timestamp": time.strftime("%Y-%m-%d %H:%M"),
    }
    print(json.dumps(summary, indent=2))
    json.dump({"summary": summary, "rows": rows}, open(out, "w"), indent=2)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--ids"); ap.add_argument("--out", default="eval/results.json")
    a = ap.parse_args()
    asyncio.run(main([int(x) for x in a.ids.split(",")] if a.ids else None, a.out))
