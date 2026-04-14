"""
Story generator service.

Uses Claude (or local LM Studio) to generate a complete TV show structure:
  Show → Seasons → Episodes → Scenes (each ~10 seconds of content)

Prompt caching is applied to the system prompt so repeated calls within
a session are cheap.
"""
import json
import logging
from dataclasses import dataclass

import anthropic
import httpx

from app.config import settings

logger = logging.getLogger(__name__)

# ── System prompt (cached) ─────────────────────────────────────────────────

_SYSTEM_PROMPT = """You are a creative TV show writer and story architect.
Your job is to generate detailed, engaging TV show structures in JSON format.
Always respond with valid JSON only — no markdown fences, no extra commentary.
Keep scene descriptions vivid and visual since they will be turned into video clips."""


@dataclass
class SceneOutline:
    number: int
    description: str
    video_prompt: str


@dataclass
class EpisodeOutline:
    number: int
    title: str
    synopsis: str
    scenes: list[SceneOutline]


@dataclass
class SeasonOutline:
    number: int
    synopsis: str
    episodes: list[EpisodeOutline]


@dataclass
class ShowOutline:
    title: str
    genre: str
    description: str
    seasons: list[SeasonOutline]


class StoryGenerator:
    """Generate TV show story structure using LLM."""

    def __init__(self) -> None:
        self._provider = settings.llm_provider

    # ── Public API ────────────────────────────────────────────────────────

    async def generate_show(
        self,
        title: str,
        genre: str,
        description: str,
        target_seasons: int,
        episodes_per_season: int,
        scenes_per_episode: int,
    ) -> ShowOutline:
        """Generate complete show structure with all seasons/episodes/scenes."""
        prompt = self._build_show_prompt(
            title, genre, description, target_seasons, episodes_per_season, scenes_per_episode
        )
        raw = await self._call_llm(prompt)
        return self._parse_show(raw)

    async def generate_video_prompts(self, scene_descriptions: list[str], show_context: str) -> list[str]:
        """Generate optimised video generation prompts for a batch of scenes."""
        prompt = self._build_prompt_batch(scene_descriptions, show_context)
        raw = await self._call_llm(prompt)
        return self._parse_prompts(raw, len(scene_descriptions))

    # ── Prompt builders ───────────────────────────────────────────────────

    def _build_show_prompt(
        self,
        title: str,
        genre: str,
        description: str,
        target_seasons: int,
        episodes_per_season: int,
        scenes_per_episode: int,
    ) -> str:
        return f"""Create a detailed TV show structure for:

Title: {title}
Genre: {genre}
Concept: {description}
Seasons: {target_seasons}
Episodes per season: {episodes_per_season}
Scenes per episode: {scenes_per_episode} (each scene is ~10 seconds of visual action)

Return a JSON object with this exact schema:
{{
  "title": "string",
  "genre": "string",
  "description": "string (2-3 sentence show overview)",
  "seasons": [
    {{
      "number": 1,
      "synopsis": "string (season arc)",
      "episodes": [
        {{
          "number": 1,
          "title": "string",
          "synopsis": "string (episode summary)",
          "scenes": [
            {{
              "number": 1,
              "description": "string (what happens in this 10-second moment)",
              "video_prompt": "string (cinematic prompt for AI video generation: describe visuals, camera angle, lighting, mood)"
            }}
          ]
        }}
      ]
    }}
  ]
}}

Requirements for video_prompt:
- Start with camera movement (e.g. "Slow pan across...", "Close-up of...", "Aerial shot...")
- Include lighting and time of day
- Describe character actions and environment
- End with mood/tone descriptor (e.g. "cinematic, dramatic", "bright, hopeful")
- Keep under 120 words
"""

    def _build_prompt_batch(self, descriptions: list[str], show_context: str) -> str:
        scenes_json = json.dumps([{"number": i + 1, "description": d} for i, d in enumerate(descriptions)])
        return f"""Show context: {show_context}

For each scene below, create an optimised AI video generation prompt.
Return a JSON array of strings (one prompt per scene, same order).

Scenes:
{scenes_json}

Each prompt must:
- Be 40-120 words
- Start with camera movement
- Include lighting, setting, character actions
- End with cinematic style descriptor
"""

    # ── LLM calls ─────────────────────────────────────────────────────────

    async def _call_llm(self, user_prompt: str) -> str:
        if self._provider == "local":
            return await self._call_lm_studio(user_prompt)
        return await self._call_claude(user_prompt)

    async def _call_claude(self, user_prompt: str) -> str:
        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        response = client.messages.create(
            model=settings.claude_model,
            max_tokens=8192,
            system=[
                {
                    "type": "text",
                    "text": _SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},  # prompt caching
                }
            ],
            messages=[{"role": "user", "content": user_prompt}],
        )
        return response.content[0].text

    async def _call_lm_studio(self, user_prompt: str) -> str:
        """Call a local LM Studio compatible endpoint (OpenAI-compatible API)."""
        payload = {
            "model": settings.lm_studio_model,
            "messages": [
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.8,
            "max_tokens": 8192,
        }
        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                f"{settings.lm_studio_base_url}/chat/completions",
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    # ── Parsers ───────────────────────────────────────────────────────────

    def _parse_show(self, raw: str) -> ShowOutline:
        data = json.loads(raw.strip())
        seasons = []
        for s in data.get("seasons", []):
            episodes = []
            for ep in s.get("episodes", []):
                scenes = [
                    SceneOutline(
                        number=sc["number"],
                        description=sc["description"],
                        video_prompt=sc.get("video_prompt", sc["description"]),
                    )
                    for sc in ep.get("scenes", [])
                ]
                episodes.append(
                    EpisodeOutline(
                        number=ep["number"],
                        title=ep["title"],
                        synopsis=ep.get("synopsis", ""),
                        scenes=scenes,
                    )
                )
            seasons.append(
                SeasonOutline(
                    number=s["number"],
                    synopsis=s.get("synopsis", ""),
                    episodes=episodes,
                )
            )
        return ShowOutline(
            title=data["title"],
            genre=data["genre"],
            description=data.get("description", ""),
            seasons=seasons,
        )

    def _parse_prompts(self, raw: str, expected: int) -> list[str]:
        data = json.loads(raw.strip())
        if isinstance(data, list):
            return [str(p) for p in data[:expected]]
        logger.warning("Unexpected prompts response shape: %s", type(data))
        return [str(data)] * expected
