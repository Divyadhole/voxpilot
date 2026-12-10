"""CLI: python -m agent.main --audio task.wav   |   python -m agent.main --text "..." """
import argparse, asyncio, json
from dotenv import load_dotenv
load_dotenv()
from .browser import Browser
from .planner import run_task

async def pipeline(text: str | None = None, audio: str | None = None, speak_back: bool = True) -> dict:
    timings = {}
    if audio:
        from .stt import transcribe
        text, timings["stt"] = transcribe(audio)
    b = await Browser().start()
    try:
        result = await run_task(text, b)
    finally:
        await b.close()
    timings["agent"] = result["latency"]
    if speak_back:
        from .tts import speak
        result["audio"], timings["tts"] = speak(result["summary"])
    result.update(transcript=text, timings=timings)
    return result

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--text"); ap.add_argument("--audio"); ap.add_argument("--no-tts", action="store_true")
    a = ap.parse_args()
    r = asyncio.run(pipeline(a.text, a.audio, not a.no_tts))
    print(json.dumps({k: v for k, v in r.items() if k != "trace"}, indent=2, default=str))
