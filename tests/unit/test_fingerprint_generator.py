"""Tests for generation through Camoufox's complete native launch pipeline."""

import pytest

from camoufox_pm.core import fingerprint_store
from camoufox_pm.core.fingerprint_generator import FingerprintGenerator
from camoufox_pm.core.models import BrowserSettings

PIN = {
    "navigator.userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:159.0) Gecko/20100101 Firefox/159.0",
    "navigator.platform": "Win32",
    "navigator.oscpu": "Windows NT 10.0; Win64; x64",
    "navigator.hardwareConcurrency": 12,
    "navigator.deviceMemory": 16,
    "navigator.maxTouchPoints": 0,
    "screen.width": 2560,
    "screen.height": 1440,
    "webGl:vendor": "GPU vendor",
    "webGl:renderer": "GPU A",
}


def native_pin(monkeypatch, pin=PIN):
    calls = []

    def resolve(options, *args):
        calls.append((options, args))
        return pin

    monkeypatch.setattr(fingerprint_store, "resolve", resolve)
    return calls


@pytest.mark.asyncio
async def test_camoufox_receives_constraints_without_a_custom_fingerprint(monkeypatch):
    calls = native_pin(monkeypatch)

    settings = await FingerprintGenerator().generate_fingerprint({"os": "windows", "region": "us"})

    assert len(calls) == 1
    options, extra = calls[0]
    assert extra == ()
    assert options["os"] == "windows"
    assert "fingerprint" not in options
    assert settings.os == "windows"
    assert settings.screen == "2560x1440"
    assert settings.hardware_concurrency == 12
    assert settings.device_memory == 16
    assert settings.fingerprint_source == "fpgen"
    assert settings.fingerprint_preset_id is None
    assert settings.languages[0].startswith("en")
    assert settings.timezone == "America/New_York"
    assert settings.user_agent is None


@pytest.mark.asyncio
async def test_geolocation_is_set_only_for_an_explicit_region(monkeypatch):
    native_pin(monkeypatch)
    settings = await FingerprintGenerator().generate_fingerprint(
        {"os": "windows", "region": "germany"}
    )

    assert settings.geolocation is not None
    assert "lat" in settings.geolocation and "lon" in settings.geolocation


@pytest.mark.asyncio
async def test_a_profile_with_no_region_has_no_geography(monkeypatch):
    native_pin(monkeypatch)
    settings = await FingerprintGenerator().generate_fingerprint({"os": "windows"})

    assert settings.timezone is None
    assert settings.geolocation is None
    assert settings.languages == ["en-US", "en"]
    assert settings.hardware_concurrency == 12


@pytest.mark.asyncio
async def test_non_numeric_native_values_do_not_become_fake_hardware(monkeypatch):
    native_pin(monkeypatch, {**PIN, "navigator.deviceMemory": "undefined"})

    settings = await FingerprintGenerator().generate_fingerprint({"os": "windows"})

    assert settings.device_memory is None


@pytest.mark.asyncio
async def test_rotating_keeps_the_os_and_does_not_move_the_profile(monkeypatch):
    calls = native_pin(monkeypatch)
    current = BrowserSettings(os="macos", timezone="Europe/Berlin")

    rotated = await FingerprintGenerator().rotate_fingerprint(current)

    assert calls[0][0]["os"] == "macos"
    assert rotated.timezone is None
    assert rotated.geolocation is None


@pytest.mark.asyncio
async def test_consecutive_devices_do_not_repeat_the_gpu(monkeypatch):
    pins = iter((PIN, {**PIN, "webGl:renderer": "GPU B"}))
    monkeypatch.setattr(fingerprint_store, "resolve", lambda *_args: next(pins))
    generator = FingerprintGenerator()

    _, first = await generator.generate_device({"os": "windows"})
    _, second = await generator.generate_device({"os": "windows"})

    assert first["webGl:renderer"] == "GPU A"
    assert second["webGl:renderer"] == "GPU B"


@pytest.mark.asyncio
async def test_a_caller_may_take_whichever_card_is_drawn(monkeypatch):
    calls = 0

    def resolve(options):
        nonlocal calls
        calls += 1
        return {**PIN, "screen.width": 1440 + calls, "screen.height": 900}

    monkeypatch.setattr(fingerprint_store, "resolve", resolve)
    generator = FingerprintGenerator()

    _, first = await generator.generate_device({"os": "macos"}, any_gpu=True)
    _, second = await generator.generate_device({"os": "macos"}, any_gpu=True)

    assert (first["webGl:renderer"], second["webGl:renderer"], calls) == ("GPU A", "GPU A", 2)


@pytest.mark.asyncio
async def test_an_unresolved_native_identity_is_an_error(monkeypatch):
    monkeypatch.setattr(fingerprint_store, "resolve", lambda *_args: {})

    with pytest.raises(RuntimeError, match="could not resolve"):
        await FingerprintGenerator().generate_device({"os": "windows"})
