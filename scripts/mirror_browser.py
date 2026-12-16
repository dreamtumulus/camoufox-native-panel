#!/usr/bin/env python3
"""Install the pinned browser from fixed release assets when discovery is unavailable.

The installed library selects the browser build. This module carries the exact
asset digests for that build and refuses anything that does not match them. The
browser was renamed Camoucat upstream; the Camoufox compatibility package and
this project's public naming remain unchanged.

Only the desktop build uses this: a shipped installer carries the browser, so
the fixed release assets are a build-time dependency, not something an installed
app needs.
"""

import json
import platform
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

# Fixed assets from the release paired with camoucat 0.5.12.
RELEASE_REPOSITORY = "daijro/camoucat"
RELEASE_TAG = "v159.0-beta.48"
RELEASE_BASE = f"https://github.com/{RELEASE_REPOSITORY}/releases/download/{RELEASE_TAG}"

# Digests published by the release API, with the corresponding asset sizes.
BROWSER_ASSETS = {
    "lin.arm64": (
        "c3e1fb4aa9106180140fdda723c061e6f193aee0ad8a07e5f27000ede421955a",
        1331711768,
    ),
    "lin.x86_64": (
        "712e6b1c7485e040ac12b37444730c59623b79276260b99bb7c77295ac6d170b",
        1339237509,
    ),
    "mac.arm64": (
        "262d445e35e62294f8dbd83c7f9fc61df8c388440620f84d38c2041c14162047",
        1329434980,
    ),
    "mac.x86_64": (
        "260cca12992c34b5db464dfa4ee7b52a54dd304a1b97cf223250444b78d22042",
        1337476384,
    ),
    "win.i686": (
        "90d035268ad1193029a21b429408bfed741032b3f2c72efe82b058a0e4c3a2d3",
        1337130067,
    ),
    "win.x86_64": (
        "680adb4fe1f55bfd558a37fe7066ec9f1fa399f618b48e8c0387a24e59661e03",
        1354248940,
    ),
}

# The default source (daijro/geoip-all-in-one) went away with the repository.
# The library's other source is still published, and it is taken whole: the
# name, the download addresses and the field paths all come from its one entry
# in the library's repos.yml, so the file on disk always has the layout its
# source describes and later refreshes fetch the same thing.
#
# Do not store another publisher's database under this name. The source reads a
# flat record (`country_code`); MaxMind's own GeoLite2-City nests the same value
# (`country.iso_code`), opens without complaint and then places every address in
# the country "NONE".
GEOIP_SOURCE_NAME = "MaxMind GeoLite2"


def platform_key() -> str:
    """The archive suffix this interpreter's browser would come from."""
    if sys.platform.startswith("linux"):
        name = "lin"
    elif sys.platform == "darwin":
        name = "mac"
    elif sys.platform == "win32":
        name = "win"
    else:
        raise SystemExit(f"No mirrored browser for {sys.platform}")
    arch = {"amd64": "x86_64", "x86_64": "x86_64", "arm64": "arm64", "aarch64": "arm64"}.get(
        platform.machine().lower(), platform.machine().lower()
    )
    return f"{name}.{arch}"


def _download(url: str, destination: Path) -> None:
    print(f"Downloading {url}", file=sys.stderr)
    with urllib.request.urlopen(url, timeout=120) as response, destination.open("wb") as output:
        shutil.copyfileobj(response, output)


def _sha256(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def seed_browser() -> Path:
    """Install the pinned browser build into the SDK cache and mark it active."""
    from camoufox import multiversion
    from camoufox.browser_pin import load_pin

    pin = load_pin()
    if pin is None:
        raise SystemExit("This library carries no pinned browser; nothing to mirror")

    key = platform_key()
    if key not in BROWSER_ASSETS:
        raise SystemExit(f"No mirrored browser asset for {key}")
    expected, size = BROWSER_ASSETS[key]

    folder = f"{pin.version}-{pin.build}"
    repo_dir = multiversion.BROWSERS_DIR / pin.repo_name
    target = repo_dir / folder
    if (target / "version.json").is_file():
        print(f"The mirrored browser is already installed: {target}", file=sys.stderr)
        _activate(target, pin)
        return target

    name = f"camoucat-{pin.version}-{pin.build}-{key}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".cpm-mirror-") as workspace:
        archive = Path(workspace) / name
        _download(f"{RELEASE_BASE}/{name}", archive)
        downloaded = archive.stat().st_size
        if downloaded != size:
            raise SystemExit(f"{name} is {downloaded} bytes; the pinned size is {size}")
        digest = _sha256(archive)
        if digest != expected:
            raise SystemExit(f"{name} does not match the recorded digest: {digest}")
        staging = Path(workspace) / "browser"
        with zipfile.ZipFile(archive) as source:
            source.extractall(staging)
        (staging / "version.json").write_text(
            json.dumps(
                {
                    "version": pin.version,
                    "build": pin.build,
                    "prerelease": True,
                    "sha256": expected,
                    "interface": 1,
                }
            ),
            encoding="utf-8",
        )
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(staging), str(target))

    if sys.platform != "win32":
        for path in target.rglob("*"):
            path.chmod(0o755 if path.is_dir() else 0o755)
    _activate(target, pin)
    print(f"Installed the mirrored browser at {target}", file=sys.stderr)
    return target


def _activate(target: Path, pin) -> None:
    from camoufox import multiversion

    multiversion.COMPAT_FLAG.touch()
    config = multiversion.load_config()
    config["active_version"] = target.relative_to(multiversion.INSTALL_DIR).as_posix()
    multiversion.save_config(config)


def seed_geoip() -> None:
    """Select the location source that is still published and install its database."""
    from camoucore import geolocation

    from camoufox_pm.core.browser_install import geoip_lookup_works

    selected = geolocation.load_geoip_config().get("name") == GEOIP_SOURCE_NAME
    if selected and geoip_lookup_works():
        print("The location database is already installed", file=sys.stderr)
    else:
        # Naming the source makes it the explicit choice. That matters: the
        # built-in default is gone, and a cache that still names it would go
        # back to it on every launch and fail the download.
        geolocation.download_mmdb(GEOIP_SOURCE_NAME)
    if not geoip_lookup_works():
        raise SystemExit(
            f"The location database installed as {GEOIP_SOURCE_NAME} cannot place a known "
            "address through that source's field paths; refusing to build with it"
        )
    print(f"Selected location database: {GEOIP_SOURCE_NAME}", file=sys.stderr)
