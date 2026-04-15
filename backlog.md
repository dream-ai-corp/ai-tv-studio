# AI TV Studio — Backlog

## Sprint 1 — MVP Scaffold [DONE]
- [x] Project bootstrap: Docker Compose, FastAPI backend, Next.js frontend, worker service
- [x] Data models: Show → Season → Episode → Scene → VideoJob hierarchy
- [x] Story generator: Claude API + LM Studio adapter with prompt caching
- [x] Video compiler: ffmpeg concat + xfade service
- [x] Kling AI browser automation adapter
- [x] Luma AI browser automation adapter
- [x] Worker polling loop
- [x] REST API: shows, seasons, episodes, scenes, jobs
- [x] Frontend: shows dashboard, show detail (seasons/episodes), jobs tracker
- [x] Unit tests: story generator parser, video compiler, API endpoints
- [x] E2E tests: Playwright (shows CRUD, jobs page, health)
- [x] GitHub repo created, PR opened

## Sprint 2 — Polish & Reliability
- [ ] Add episode page showing scenes with status + video preview
- [x] Grok (xAI / X.com) browser automation adapter (feat/grok-adapter)
- [ ] Pika AI adapter (fourth video service option)
- [ ] Auto-queue all scenes in an episode after story generation completes
- [ ] Show generation progress in UI (WebSocket or polling)
- [ ] Retry logic in worker (exponential backoff on transient failures)
- [ ] Unit tests for Kling service (with Playwright mocks)
- [ ] Docker health checks for worker
- [ ] Add `ruff.toml` for consistent linting config

## Sprint 3 — Features
- [ ] Video preview inline in episodes page
- [ ] Manual prompt editing UI (per scene)
- [ ] Bulk regenerate prompts for an episode
- [ ] Episode download button (frontend → media URL)
- [ ] Show analytics: total scenes, % done, % errored
- [ ] Support multiple concurrent workers (horizontal scaling)
- [ ] Export story as PDF/markdown

## Sprint 4 — Production Hardening
- [ ] Migrate from SQLite to PostgreSQL
- [ ] Add authentication (simple API key for now)
- [ ] Rate limiting on API
- [ ] Background story generation error notifications (Discord DM)
- [ ] Scheduled nightly runs (auto-generate queued episodes)
