# AI TV Studio

Automated TV show generator. Give it a concept and it builds an entire show — writing the story, splitting it into seasons/episodes/scenes, generating AI video prompts, submitting them to a free video generation service via browser automation, and compiling clips into full episodes.

## How it works

```
You provide: title + genre + concept
      ↓
LLM (Claude or local LM Studio) generates:
  Show → Seasons → Episodes → Scenes (each 10 seconds)
  + a cinematic video prompt for every scene
      ↓
Worker uses Playwright to submit each prompt to
  Kling AI or Luma AI (free tier, no API cost)
      ↓
Worker downloads each 10-second clip
      ↓
ffmpeg compiles clips into a full episode (~1 min)
```

## Services

| Service  | Port  | Description                              |
|----------|-------|------------------------------------------|
| backend  | 8020  | FastAPI — story gen, job queue, REST API |
| frontend | 3010  | Next.js dashboard                        |
| worker   | —     | Playwright browser automation for video  |

## Quick start

```bash
cp .env.example .env
# Edit .env: set ANTHROPIC_API_KEY, VIDEO_SERVICE_EMAIL, VIDEO_SERVICE_PASSWORD

make dev
```

- Dashboard: http://localhost:3010
- API docs: http://localhost:8020/docs

## Development

```bash
make test          # run backend unit tests
make test:e2e      # run Playwright e2e tests (services must be running)
make lint          # ruff + eslint
make format        # ruff format + prettier
make logs          # tail all service logs
make shell-backend # shell into backend container
```

## LLM providers

Set `LLM_PROVIDER` in `.env`:

- `claude` (default) — uses Claude API via `ANTHROPIC_API_KEY`
- `local` — uses LM Studio at `LM_STUDIO_BASE_URL` (OpenAI-compatible endpoint)

## Video generation services

Set `VIDEO_SERVICE` in `.env`:

- `kling` (default) — Kling AI (klingai.com free tier)
- `luma` — Luma Dream Machine (lumalabs.ai free tier)
- `grok` — Grok on X (x.com/i/grok via xAI; requires X Premium account for video generation)

All use Playwright browser automation — **no API key or paid plan required**.
Provide your account credentials in `VIDEO_SERVICE_EMAIL` / `VIDEO_SERVICE_PASSWORD`.

> **Note for Grok**: Video generation requires an X Premium subscription. The adapter will
> raise a `RuntimeError` with a clear message if a paywall is detected.

## Project structure

```
backend/        FastAPI app (story gen, video compiler, REST API)
  app/
    models.py   SQLModel database models
    config.py   Settings (pydantic-settings)
    routers/    shows, seasons, episodes, scenes, jobs
    services/   story_generator.py, video_compiler.py
  tests/        pytest unit + integration tests

worker/         Background job processor
  services/     kling_service.py, luma_service.py (Playwright)
  __main__.py   Polling loop

frontend/       Next.js + Tailwind dashboard
  src/app/      page.tsx (shows), shows/[id]/ (episodes), jobs/

tests/e2e/      Playwright e2e tests
```
