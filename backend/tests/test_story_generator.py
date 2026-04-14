"""Unit tests for StoryGenerator (no LLM calls — parser logic only)."""
import json
import pytest

from app.services.story_generator import StoryGenerator, ShowOutline, SeasonOutline, EpisodeOutline


SAMPLE_SHOW_JSON = {
    "title": "Neon Dawn",
    "genre": "sci_fi",
    "description": "A cyberpunk thriller set in 2087 Neo-Tokyo.",
    "seasons": [
        {
            "number": 1,
            "synopsis": "The resistance awakens.",
            "episodes": [
                {
                    "number": 1,
                    "title": "Pilot",
                    "synopsis": "Mira discovers the truth.",
                    "scenes": [
                        {
                            "number": 1,
                            "description": "Mira walks through the neon-lit streets.",
                            "video_prompt": "Slow tracking shot behind Mira walking through neon-lit alley, rain, cyberpunk city, cinematic.",
                        },
                        {
                            "number": 2,
                            "description": "She finds a hidden terminal.",
                            "video_prompt": "Close-up of glowing terminal in dark corridor, green holographic text, dramatic lighting.",
                        },
                    ],
                }
            ],
        }
    ],
}


class TestStoryGeneratorParser:
    """Tests for StoryGenerator._parse_show (no network calls)."""

    def setup_method(self):
        self.gen = StoryGenerator()

    def test_parse_show_returns_correct_structure(self):
        raw = json.dumps(SAMPLE_SHOW_JSON)
        outline = self.gen._parse_show(raw)

        assert isinstance(outline, ShowOutline)
        assert outline.title == "Neon Dawn"
        assert outline.genre == "sci_fi"
        assert len(outline.seasons) == 1

    def test_parse_show_seasons(self):
        raw = json.dumps(SAMPLE_SHOW_JSON)
        outline = self.gen._parse_show(raw)

        season = outline.seasons[0]
        assert isinstance(season, SeasonOutline)
        assert season.number == 1
        assert "resistance" in season.synopsis.lower()

    def test_parse_show_episodes(self):
        raw = json.dumps(SAMPLE_SHOW_JSON)
        outline = self.gen._parse_show(raw)

        episode = outline.seasons[0].episodes[0]
        assert isinstance(episode, EpisodeOutline)
        assert episode.title == "Pilot"
        assert len(episode.scenes) == 2

    def test_parse_show_scenes_have_prompts(self):
        raw = json.dumps(SAMPLE_SHOW_JSON)
        outline = self.gen._parse_show(raw)

        scenes = outline.seasons[0].episodes[0].scenes
        assert all(s.video_prompt for s in scenes)
        assert "neon" in scenes[0].video_prompt.lower()

    def test_parse_show_missing_video_prompt_falls_back_to_description(self):
        data = json.loads(json.dumps(SAMPLE_SHOW_JSON))
        del data["seasons"][0]["episodes"][0]["scenes"][0]["video_prompt"]
        outline = self.gen._parse_show(json.dumps(data))

        scene = outline.seasons[0].episodes[0].scenes[0]
        # Should fall back to description
        assert scene.video_prompt == scene.description

    def test_parse_prompts_list(self):
        raw = json.dumps(["Prompt A", "Prompt B", "Prompt C"])
        prompts = self.gen._parse_prompts(raw, 3)
        assert prompts == ["Prompt A", "Prompt B", "Prompt C"]

    def test_parse_prompts_truncates_to_expected(self):
        raw = json.dumps(["P1", "P2", "P3", "P4"])
        prompts = self.gen._parse_prompts(raw, 2)
        assert len(prompts) == 2

    def test_parse_prompts_non_list_returns_repeated(self):
        raw = '"Single prompt string"'
        prompts = self.gen._parse_prompts(raw, 3)
        assert len(prompts) == 3
        assert all(p == "Single prompt string" for p in prompts)
