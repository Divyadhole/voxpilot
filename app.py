"""Gradio web UI (deploy to HF Spaces / VPS). Mic in → agent → spoken confirmation out."""
import asyncio
import gradio as gr
from dotenv import load_dotenv
load_dotenv()
from agent.main import pipeline

def handle(audio, text):
    r = asyncio.run(pipeline(text=text or None, audio=audio if not text else None))
    steps = "\n".join(f"{i+1}. {s['tool']} {s['args']}" for i, s in enumerate(r["trace"]))
    t = r["timings"]
    stats = " | ".join(f"{k}: {v:.1f}s" for k, v in t.items())
    return r["transcript"], r["summary"], r.get("audio"), steps, stats

with gr.Blocks(title="VoxPilot") as demo:
    gr.Markdown("# VoxPilot — voice-controlled browser agent\nSpeak a task (or type one). Whisper → Claude planner → Playwright → TTS.")
    with gr.Row():
        mic = gr.Audio(sources=["microphone"], type="filepath", label="Speak your task")
        txt = gr.Textbox(label="…or type it", placeholder="Log into saucedemo.com as standard_user and add the backpack to the cart")
    go = gr.Button("Run", variant="primary")
    heard = gr.Textbox(label="Heard"); said = gr.Textbox(label="Agent reply")
    voice = gr.Audio(label="Spoken confirmation", autoplay=True)
    trace = gr.Textbox(label="Action trace", lines=8); stats = gr.Textbox(label="Latency")
    go.click(handle, [mic, txt], [heard, said, voice, trace, stats])

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0")
