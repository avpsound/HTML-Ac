# Dormany-like pipeline

Тема → сценарий → озвучка с таймингами → кадры → вставки → монтаж (зум, субтитры) → превью. Очередь и Telegram-пульт.

## Быстрый старт (без ключей, mock-режим)
```
pip install -r requirements.txt     # нужен ffmpeg в PATH
python -m pipeline.run "Тема ролика" --name demo                 # 16:9, projects/demo/final.mp4
python -m pipeline.run "Тема" --name demo_s --format short       # 9:16, субтитры по слову
```
Без ключей сценарий, голос и картинки заглушки: проверяется сборка, а не качество.

## Реальные провайдеры
Заполните `.env` (см. `.env.example`): `ANTHROPIC_API_KEY` включает сценарий через Claude (план → раздел за разделом),
`ELEVENLABS_API_KEY` — озвучку с пословными таймингами. Картинки: `pipeline/providers.py::image` — подключите API (IMAGE_PROVIDER).
На ПК с NVIDIA: `VIDEO_ENCODER=h264_nvenc`.

## Очередь и бот
```
python -m pipeline.queue add "Тема" [long|short]
python -m pipeline.queue work        # воркер: по одному ролику
python -m pipeline.bot               # Telegram: /new /short /queue /pause /resume /remove /first
```

## Структура проекта ролика (`projects/<имя>/`)
`script.json` → `timeline.json` + `voice.wav` → `shots/*.png` → `motion/*.png` → `clips/` → `final.mp4`, `thumb.png`.
Этап пропускается, если его результат уже есть: после сбоя запуск продолжает с места остановки.

## Дальше (см. docs/plan.md)
Картинки через реальный API, вставки Remotion (карты, инфографика), шаблоны каналов и радар ниш, превью с автоправками, режим анимации 9:16, десктоп-UI.
