"""Внешние сервисы. Подставьте реализации; остальной конвейер от них не зависит."""
import json, os


def llm_json(prompt: str) -> dict:
    """Вызов Claude, ответ — JSON. Требует ANTHROPIC_API_KEY."""
    import anthropic
    c = anthropic.Anthropic()
    r = c.messages.create(model=os.getenv("LLM_MODEL", "claude-sonnet-5-5"), max_tokens=16000,
                          messages=[{"role": "user", "content": prompt + "\nОтвет — только валидный JSON."}])
    return json.loads(r.content[0].text)


def tts(text: str, out_path: str) -> None:
    raise NotImplementedError("Подключите TTS (ElevenLabs/Google/др.) и сохраните аудио в out_path")


def align(audio_path: str, text: str) -> list[dict]:
    """Пословные тайминги [{word,start,end}] (WhisperX или аналог)."""
    raise NotImplementedError


def image(prompt: str, out_path: str) -> None:
    raise NotImplementedError("Подключите API картинок")
