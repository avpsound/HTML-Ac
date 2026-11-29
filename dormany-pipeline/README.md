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

## Картинки: API и браузер, переключение
Порядок бэкендов задаётся в `.env`; если первый упал или упёрся в лимит, берётся следующий. Можно смешивать:
```
IMAGE_SCENES=flow,openai      # кадры: сначала Google Flow (браузер), при лимите платный API
IMAGE_THUMBS=chatgpt,openai   # превью: ChatGPT в браузере, потом API
```
Браузерные бэкенды (`flow`, `chatgpt`) управляют вашим Chrome с отдельным профилем. Один раз войдите в аккаунт вручную:
```
pip install playwright
python -m pipeline.browser login flow            # откроется окно, войдите, нажмите Enter
python -m pipeline.browser login chatgpt second  # второй аккаунт ChatGPT (CHATGPT_ACCOUNTS=main,second)
python -m pipeline.browser check flow            # найдено ли поле ввода
```
Селекторы интерфейсов лежат в `browser_sites.json`: если Google или OpenAI поменяют вёрстку, правится там, код трогать не нужно.
Драйвер проверен на локальном макете страницы (`tests/`), на реальных Flow и ChatGPT он ещё не запускался.
Автоматизация чужих веб-интерфейсов может нарушать условия сервисов и ломаться при обновлениях, поэтому в смешанном режиме API остаётся запасным путём.

## Локальные картинки: ComfyUI / SimpleGen
Бэкенд `comfyui` отправляет задачу в локальный ComfyUI по HTTP (`COMFYUI_URL`) и забирает картинку: бесплатно, без лимитов, только видеокарта.
Запускайте ComfyUI (или SimpleGen, если он поднимает ComfyUI) и ставьте в `.env`, например: `IMAGE_SCENES=comfyui,flow,openai`.
Модели скачиваются одной командой на вашем ПК (RTX 4070 Super 12 ГБ: картинки да, видео не берём):
```
python tools/download_models.py --list
python tools/download_models.py --dir "D:\ComfyUI\models" --presets sdxl,flux-schnell-fp8     # ~24 ГБ
```
Свой workflow: в ComfyUI сохраните через «Save (API Format)», подставьте метки `__PROMPT__ __WIDTH__ __HEIGHT__ __SEED__ __CKPT__`
и укажите файл в `COMFYUI_WORKFLOW`. Лицензии: Flux schnell — Apache-2.0; Flux dev — некоммерческая, для монетизируемых роликов не берём.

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
