"""Text-to-speech: ElevenLabs if a key is set, else local Piper CLI."""
import os, subprocess, tempfile, time
import httpx

def speak(text: str) -> tuple[str, float]:
    t = time.perf_counter()
    out = tempfile.NamedTemporaryFile(suffix=".mp3" if os.getenv("ELEVENLABS_API_KEY") else ".wav", delete=False).name
    key = os.getenv("ELEVENLABS_API_KEY")
    if key:
        voice = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
        r = httpx.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
            headers={"xi-api-key": key},
            json={"text": text, "model_id": "eleven_flash_v2_5"},
            timeout=30,
        )
        r.raise_for_status()
        open(out, "wb").write(r.content)
    else:
        subprocess.run(["piper", "--model", os.getenv("PIPER_MODEL", "en_US-lessac-medium.onnx"),
                        "--output_file", out], input=text.encode(), check=True)
    return out, time.perf_counter() - t
