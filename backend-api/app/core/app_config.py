"""What the installed apps ask at startup: the oldest build still allowed, where to update, and which features are switched off.

One environment value, FIDELIA_APP_CONFIG, JSON: {"<app>": {"features": {"x": false}, "android": {"min_build": 3, "update_url": "https://..."}}}
with the apps "user", "retailer" and "admin". Empty: block nothing, hide nothing. Same shape and rules in every com_regisse backend
(platform/docs/app-config.md). Copied, not shared through the kit: the Render image runs without it.
"""

import json
import os

PLATFORMS = ("android", "ios", "web")


def _require(ok: bool, problem: str) -> None:
    if not ok:
        raise ValueError("app config: " + problem)


def parse_app_config(raw: str) -> dict:
    """The checked configuration. A typo must stop the start, not silently let an old app through."""
    if not raw.strip():
        return {}
    try:
        config = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"app config: not valid JSON ({exc})") from exc
    _require(isinstance(config, dict), "must be an object of apps")
    for app, entry in config.items():
        _require(isinstance(entry, dict), f"{app} must be an object")
        _require(set(entry) <= {"features", *PLATFORMS}, f"{app} accepts only features, {', '.join(PLATFORMS)}")
        features = entry.get("features", {})
        _require(isinstance(features, dict) and all(isinstance(v, bool) for v in features.values()), f"{app}.features values must be true or false")
        for platform in PLATFORMS:
            block = entry.get(platform, {})
            _require(isinstance(block, dict) and set(block) <= {"min_build", "update_url"}, f"{app}.{platform} accepts only min_build and update_url")
            build = block.get("min_build", 0)
            _require(type(build) is int and build >= 0, f"{app}.{platform}.min_build must be a whole number, 0 or more")
            url = block.get("update_url")
            _require(url is None or (isinstance(url, str) and url.startswith("https://")), f"{app}.{platform}.update_url must be https")
    return config


def resolve_app_config(config: dict, app: str, platform: str) -> dict:
    """The answer for one app on one platform. Anything not configured blocks and hides nothing."""
    entry = config.get(app, {})
    block = entry.get(platform, {}) if platform in PLATFORMS else {}
    return {"min_build": block.get("min_build", 0), "update_url": block.get("update_url"), "features": dict(entry.get("features", {}))}


def current_config() -> dict:
    return parse_app_config(os.getenv("FIDELIA_APP_CONFIG", ""))


def check_settings() -> None:
    """Called at startup: a bad value stops the start."""
    current_config()
