# Dormany-like pipeline

Конвейер: тема → сценарий → озвучка с таймингами → кадры → моушн-вставки → монтаж → превью.
Каждый этап пишет файлы в `projects/<имя>/` и пропускается, если результат уже есть (можно продолжить после сбоя).

## Запуск
```
pip install -r requirements.txt
cp .env.example .env   # ключи
python -m pipeline.run "Тема ролика" --name demo --format long
```
Этапы по отдельности: `python -m pipeline.run --name demo --only script`.

## Структура
- `pipeline/` — этапы (script, voice, shots, motion, edit, thumb) и оркестратор `run.py`
- `templates/motion/` — HTML-шаблоны вставок (дата, карта, число, карточка) для рендера
- `projects/` — результаты (в git не попадают)
- `docs/analysis.md` — разбор референса; `docs/reference/` — кадры из видео референса

## Состояние
Скелет: этапы описаны и подключены, провайдеры (LLM/TTS/картинки) — заглушки в `providers.py`.
