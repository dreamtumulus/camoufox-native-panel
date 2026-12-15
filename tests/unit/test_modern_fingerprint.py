import json

from camoufox_pm.core import fingerprint_store
from camoufox_pm.core.modern_fingerprint import _pool, apply_modern_device, install


def test_pool_contains_only_rtx_40_and_50_devices():
    pool = _pool()
    assert len(pool) == 143
    assert sum("RTX 5080" in item["gpu"]["renderer"] for item in pool) == 1
    for item in pool:
        renderer = item["gpu"]["renderer"]
        assert "RTX 40" in renderer or "RTX 50" in renderer
        assert "GTX 980" not in renderer and "R9 200" not in renderer
        assert item["config"]["webGl:renderer"] == renderer
        assert item["config"]["webGl:supportedExtensions"]
        assert item["config"]["webGl2:supportedExtensions"]


def test_modern_sample_replaces_hardware_without_changing_browser_data():
    sample = {
        "os": "Windows",
        "navigator": {"userAgent": "Firefox/159.0", "hardwareConcurrency": 4},
        "screen": {"width": 800, "height": 600},
        "gpu": {"renderer": "old GPU"},
        "fonts": ["Old Font"],
    }
    result = apply_modern_device(sample)

    assert result["navigator"]["userAgent"] == "Firefox/159.0"
    assert result["navigator"]["hardwareConcurrency"] > 0
    assert result["screen"]["width"] >= 800
    assert "RTX 40" in result["gpu"]["renderer"] or "RTX 50" in result["gpu"]["renderer"]
    assert result["_modern_config"]["webGl:renderer"] == result["gpu"]["renderer"]
    assert result["_modern_source_id"]
    assert sample["gpu"]["renderer"] == "old GPU"


def test_non_windows_samples_are_left_alone():
    sample = {"os": "MacOS", "gpu": {"renderer": "Apple M4"}}
    assert apply_modern_device(sample) is sample


def test_launcher_accepts_modern_gpu_records():
    install()
    from camoufox.utils import webgl_for_gpu

    for modern in _pool():
        config = webgl_for_gpu("win", modern["gpu"]["vendor"], modern["gpu"]["renderer"])
        candidates = [
            item["config"]
            for item in _pool()
            if (item["gpu"]["vendor"], item["gpu"]["renderer"])
            == (modern["gpu"]["vendor"], modern["gpu"]["renderer"])
        ]
        assert config in candidates
        assert config["webGl2Enabled"] is True


def test_resolve_uses_the_modern_webgl_configuration(monkeypatch):
    sample = apply_modern_device(
        {"os": "Windows", "navigator": {"hardwareConcurrency": 8}, "gpu": {}}
    )
    monkeypatch.setattr(
        "camoufox.utils.launch_options",
        lambda **_kwargs: {
            "env": {
                "CAMOU_CONFIG_1": json.dumps(
                    {
                        "navigator.userAgent": "Mozilla/5.0 (Windows NT 10.0; rv:159.0) Firefox/159.0",
                        "webGl:renderer": "old GPU",
                    }
                )
            }
        },
    )

    pin = fingerprint_store.resolve({}, fpgen_fingerprint=sample)

    assert pin["webGl:renderer"] == sample["gpu"]["renderer"]
    assert pin["webGl:supportedExtensions"] == sample["_modern_config"]["webGl:supportedExtensions"]
