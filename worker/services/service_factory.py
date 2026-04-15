"""Factory to instantiate the configured video service adapter."""
from worker.config import settings
from worker.services.base_video_service import BaseVideoService
from worker.services.grok_service import GrokService
from worker.services.kling_service import KlingService
from worker.services.luma_service import LumaService


def get_video_service() -> BaseVideoService:
    service = settings.video_service.lower()
    if service == "kling":
        return KlingService(
            email=settings.video_service_email,
            password=settings.video_service_password,
        )
    if service == "luma":
        return LumaService(
            email=settings.video_service_email,
            password=settings.video_service_password,
        )
    if service == "grok":
        return GrokService(
            email=settings.video_service_email,
            password=settings.video_service_password,
        )
    raise ValueError(f"Unknown video service: {service!r}. Supported: kling, luma, grok")
