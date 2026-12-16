"""Generate persistent device identities through Camoufox's complete launch pipeline."""

import asyncio
import random
from typing import Any

from .models import BrowserSettings, Profile


def _integer(value: Any) -> int | None:
    return value if type(value) is int else None


class FingerprintGenerator:
    """Generate identities with Camoufox's own generator and coherence checks."""

    def __init__(self) -> None:
        self._last_gpu: str | None = None
        self.language_sets = {
            "us": ["en-US", "en"],
            "uk": ["en-GB", "en"],
            "russia": ["ru-RU", "ru", "en-US"],
            "germany": ["de-DE", "de", "en"],
            "france": ["fr-FR", "fr", "en"],
            "spain": ["es-ES", "es", "en"],
            "italy": ["it-IT", "it", "en"],
            "china": ["zh-CN", "zh", "en"],
            "japan": ["ja-JP", "ja", "en"],
        }
        self.locale_map = {
            "us": "en_US",
            "uk": "en_GB",
            "russia": "ru_RU",
            "germany": "de_DE",
            "france": "fr_FR",
            "spain": "es_ES",
            "italy": "it_IT",
            "china": "zh_CN",
            "japan": "ja_JP",
        }
        self.timezone_map = {
            "us": "America/New_York",
            "uk": "Europe/London",
            "russia": "Europe/Moscow",
            "germany": "Europe/Berlin",
            "france": "Europe/Paris",
            "spain": "Europe/Madrid",
            "italy": "Europe/Rome",
            "china": "Asia/Shanghai",
            "japan": "Asia/Tokyo",
        }
        self.coords_map = {
            "us": {"lat": 40.7128, "lon": -74.0060},
            "uk": {"lat": 51.5074, "lon": -0.1278},
            "russia": {"lat": 55.7558, "lon": 37.6176},
            "germany": {"lat": 52.5200, "lon": 13.4050},
            "france": {"lat": 48.8566, "lon": 2.3522},
            "spain": {"lat": 40.4168, "lon": -3.7038},
            "italy": {"lat": 41.9028, "lon": 12.4964},
            "china": {"lat": 31.2304, "lon": 121.4737},
            "japan": {"lat": 35.6762, "lon": 139.6503},
        }

    async def generate_fingerprint(
        self, constraints: dict[str, Any] | BrowserSettings | None = None
    ) -> BrowserSettings:
        """Draw a coherent fpgen sample and retain its user-editable constraints."""
        settings, _ = await self.generate_device(constraints)
        return settings

    async def generate_device(
        self,
        constraints: dict[str, Any] | BrowserSettings | None = None,
        *,
        avoid_gpu: str | None = None,
        any_gpu: bool = False,
    ) -> tuple[BrowserSettings, dict]:
        """Return editable settings and Camoufox's fully resolved native configuration."""
        if isinstance(constraints, BrowserSettings):
            constraints = constraints.model_dump()

        requested = constraints or {}
        settings = BrowserSettings(
            os=requested.get("os") or "windows", fingerprint_source="fpgen"
        )
        region = requested.get("region")
        if region:
            settings.languages = self.language_sets.get(region, ["en-US", "en"])
            settings.locale = self.locale_map.get(region, "en_US")
            settings.timezone = self.timezone_map.get(region, "UTC")
            settings.geolocation = self._geolocation_for_region(region)

        from . import fingerprint_store

        rejected_gpus = set() if any_gpu else {self._last_gpu, avoid_gpu} - {None}
        for attempt in range(12):
            options = Profile(name="generator", browser_settings=settings).to_camoufox_launch_options()
            pin = await asyncio.to_thread(fingerprint_store.resolve, options)
            if not pin:
                raise RuntimeError("Camoufox could not resolve a native fingerprint")
            gpu = pin.get("webGl:renderer")
            if gpu and gpu in rejected_gpus:
                if attempt + 1 == 12:
                    raise ValueError("Could not generate a different GPU; retry")
                continue
            if gpu and not any_gpu:
                self._last_gpu = gpu
            break

        settings.os = fingerprint_store.pinned_os(pin) or settings.os
        width, height = _integer(pin.get("screen.width")), _integer(pin.get("screen.height"))
        if width and height:
            settings.screen = f"{width}x{height}"
        settings.hardware_concurrency = _integer(pin.get("navigator.hardwareConcurrency"))
        settings.device_memory = _integer(pin.get("navigator.deviceMemory"))
        settings.max_touch_points = _integer(pin.get("navigator.maxTouchPoints")) or 0
        return settings, pin

    async def reset_fingerprint(self, profile_id: str) -> BrowserSettings:
        """Regenerate a fingerprint from scratch."""
        return await self.generate_fingerprint()

    async def rotate_fingerprint(self, current: BrowserSettings) -> BrowserSettings:
        """Rotate a fingerprint, keeping the same operating system."""
        return await self.generate_fingerprint({"os": current.os})

    def _geolocation_for_region(self, region: str) -> dict[str, float]:
        """Return approximate coordinates for a region with a small random offset."""
        base = self.coords_map.get(region, {"lat": 0.0, "lon": 0.0})
        return {
            "lat": base["lat"] + random.uniform(-0.5, 0.5),
            "lon": base["lon"] + random.uniform(-0.5, 0.5),
        }
