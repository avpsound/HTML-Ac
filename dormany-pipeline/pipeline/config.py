import os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
try:
    from dotenv import load_dotenv; load_dotenv(ROOT / ".env")
except Exception:
    pass

def env(k, d=""): return os.getenv(k, d)

LLM = env("LLM_PROVIDER", "claude" if env("ANTHROPIC_API_KEY") else "mock")
TTS = env("TTS_PROVIDER", "elevenlabs" if env("ELEVENLABS_API_KEY") else "mock")
IMAGES = env("IMAGE_PROVIDER", "mock")
LLM_MODEL = env("LLM_MODEL", "claude-sonnet-5-5")
VOICE_ID = env("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
ENCODER = env("VIDEO_ENCODER", "libx264")          # h264_nvenc на ПК с NVIDIA
PRESET = env("VIDEO_PRESET", "veryfast")
FORMATS = {"long": (1920, 1080), "short": (1080, 1920)}
FPS = 25
