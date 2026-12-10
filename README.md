# VoxPilot — voice-controlled browser agent

Speak a task → the agent drives a real browser → it speaks back the result.

```
 mic ──► Whisper (STT) ──► LLM planner (tool-calling loop) ──► async Playwright executor
                                   ▲                                      │
                                   └──────── page observation ◄───────────┘
                                                   │ done(summary)
                                                   ▼
                                     ElevenLabs / Piper (TTS) ──► speaker
```

## Setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env   # add LLM_API_KEY (free Gemini key) (+ ELEVENLABS_API_KEY, or install piper-tts)
```

## LLM providers (all OpenAI-compatible)
| Provider | Cost | LLM_BASE_URL | MODEL |
|---|---|---|---|
| Gemini | free tier | https://generativelanguage.googleapis.com/v1beta/openai/ | gemini-3.5-flash-lite |
| Groq | free tier | https://api.groq.com/openai/v1 | llama-3.3-70b-versatile |
| Ollama | free, local | http://localhost:11434/v1 | qwen2.5:7b |

## Run
```bash
python -m agent.main --text "Log into saucedemo.com as standard_user / secret_sauce and add the backpack to the cart" --no-tts
python -m agent.main --audio my_task.wav       # full voice pipeline
python app.py                                  # web UI on :7860
```

## Evaluate
```bash
python -m eval.run_eval            # all 20 tasks
python -m eval.run_eval --ids 1,6  # subset
```
Reports success rate, latency P50/P95, mean steps, and a failure taxonomy
(`max_steps`, `agent_gave_up`, `action_error`, `wrong_result` = claimed success but check failed, `exception`).
Tasks run on public practice sites (saucedemo, the-internet, TodoMVC, books/quotes.toscrape, demoqa) so the eval is reproducible and never submits real forms.

## Results
| Metric | Value |
|---|---|
| Success rate | 0.85 (17/20, agent must finish on its own) |
| P50 latency | 3.7 s |
| P95 latency | 113 s |
| Mean steps | 5.0 |
| Failures | 3 × max_steps (long checkout, cart navigation, dynamic wait) |

Model: gemini-3.5-flash-lite (free tier), 2026-12-09.

## Deploy (HF Spaces)
Create a Gradio Space, push this repo, add `ANTHROPIC_API_KEY` as a secret, and add a `packages.txt`/Dockerfile that runs `playwright install --with-deps chromium`. A Docker Space is the most reliable for Playwright.
