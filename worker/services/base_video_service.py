"""Abstract base class for video generation services."""
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class GenerationResult:
    """Result returned by a video generation service."""
    external_id: str       # Job/task ID on the external service
    download_url: str      # Direct URL to download the mp4
    status: str            # "done", "processing", "error"
    error: str = ""


class BaseVideoService(ABC):
    """Interface that every video-generation adapter must implement."""

    @abstractmethod
    async def login(self) -> None:
        """Authenticate with the service (open browser, fill credentials, etc.)."""

    @abstractmethod
    async def submit_prompt(self, prompt: str, duration_seconds: int = 10) -> str:
        """
        Submit a prompt for video generation.

        Returns:
            external_id — the ID assigned by the service to this generation job.
        """

    @abstractmethod
    async def poll_status(self, external_id: str) -> GenerationResult:
        """
        Poll the status of a previously submitted job.

        Returns a GenerationResult with current status.
        """

    @abstractmethod
    async def download(self, download_url: str, output_path: str) -> str:
        """
        Download the generated video to output_path.

        Returns:
            The local file path of the downloaded clip.
        """

    @abstractmethod
    async def close(self) -> None:
        """Clean up browser / session resources."""
