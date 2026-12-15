"""Modern real-device samples layered over Apify's browser-level fingerprint data."""

import copy
import json
import random
from functools import lru_cache, wraps
from pathlib import Path
from typing import Any

_POOL_PATH = Path(__file__).resolve().parent.parent / "modern_fingerprints.json"


@lru_cache(maxsize=1)
def _pool() -> tuple[dict[str, Any], ...]:
    return tuple(json.loads(_POOL_PATH.read_text(encoding="utf-8")))


def apply_modern_device(sample: dict[str, Any]) -> dict[str, Any]:
    if sample.get("os") != "Windows":
        return sample
    modern = random.SystemRandom().choice(_pool())
    result = copy.deepcopy(sample)
    for key in ("screen", "window", "gpu", "fonts"):
        result[key] = copy.deepcopy(modern[key])
    result["navigator"].update(modern["navigator"])
    result["_modern_config"] = copy.deepcopy(modern["config"])
    result["_modern_source"] = modern["source"]
    result["_modern_source_id"] = modern["source_id"]
    return result


def is_modern_renderer(renderer: Any) -> bool:
    return isinstance(renderer, str) and any(
        modern["gpu"]["renderer"] == renderer for modern in _pool()
    )


_original_webgl_for_gpu: Any = None


def install() -> None:
    global _original_webgl_for_gpu
    if _original_webgl_for_gpu is not None:
        return
    import camoufox.utils
    import camoufox.webgl

    _original_webgl_for_gpu = camoufox.utils.webgl_for_gpu

    @wraps(_original_webgl_for_gpu)
    def webgl_for_gpu(target_os, vendor, renderer, seed=None):
        if target_os == "win":
            for modern in _pool():
                if (vendor, renderer) == (
                    modern["gpu"]["vendor"],
                    modern["gpu"]["renderer"],
                ):
                    return copy.deepcopy(modern["config"])
        return _original_webgl_for_gpu(target_os, vendor, renderer, seed=seed)

    camoufox.utils.webgl_for_gpu = webgl_for_gpu
    camoufox.webgl.webgl_for_gpu = webgl_for_gpu
