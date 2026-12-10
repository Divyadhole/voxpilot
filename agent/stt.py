"""Speech-to-text with faster-whisper."""
import time
from functools import lru_cache
from faster_whisper import WhisperModel

@lru_cache(maxsize=1)
def _model(size: str = "base.en"):
    return WhisperModel(size, device="auto", compute_type="int8")

def transcribe(audio_path: str) -> tuple[str, float]:
    t = time.perf_counter()
    segments, _ = _model().transcribe(audio_path, beam_size=1, vad_filter=True)
    text = " ".join(s.text.strip() for s in segments)
    return text, time.perf_counter() - t
