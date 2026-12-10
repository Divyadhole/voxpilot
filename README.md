# VoxPilot — voice-controlled browser agent

Speak a task → the agent drives a real browser → it speaks back the result.

```
 mic ──► Whisper (STT) ──► Claude planner (tool-calling loop) ──► async Playwright executor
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
cp .env.example .env   # add ANTHROPIC_API_KEY (+ ELEVENLABS_API_KEY, or install piper-tts)
```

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
| Success rate | _fill in_ |
| P50 latency | _fill in_ |
| P95 latency | _fill in_ |

## Deploy (HF Spaces)
Create a Gradio Space, push this repo, add `ANTHROPIC_API_KEY` as a secret, and add a `packages.txt`/Dockerfile that runs `playwright install --with-deps chromium`. A Docker Space is the most reliable for Playwright.
