"""What the installed apps ask at startup (platform/docs/app-config.md)."""

import json

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.app_config import check_settings, parse_app_config, resolve_app_config
from app.main import app

NOTHING = {"min_build": 0, "update_url": None, "features": {}}
RAW = json.dumps({
    "retailer": {
        "features": {"collect_payment": False},
        "android": {"min_build": 7, "update_url": "https://fidelia.ci/pro"},
    }
})


def test_empty_blocks_nothing_and_hides_nothing():
    assert resolve_app_config(parse_app_config("  "), "retailer", "android") == NOTHING


def test_configured_app_and_platform():
    assert resolve_app_config(parse_app_config(RAW), "retailer", "android") == {
        "min_build": 7,
        "update_url": "https://fidelia.ci/pro",
        "features": {"collect_payment": False},
    }


@pytest.mark.parametrize("app_id, platform", [("user", "android"), ("nope", "ios")])
def test_unknown_app_gets_the_defaults(app_id, platform):
    assert resolve_app_config(parse_app_config(RAW), app_id, platform) == NOTHING


@pytest.mark.parametrize("platform", ["ios", "web", "features", ""])
def test_switches_apply_without_a_platform_block(platform):
    assert resolve_app_config(parse_app_config(RAW), "retailer", platform) == {**NOTHING, "features": {"collect_payment": False}}


@pytest.mark.parametrize(
    "raw",
    [
        "{not json",
        "[]",
        '{"user": 1}',
        '{"user": {"andriod": {}}}',
        '{"user": {"android": {"minbuild": 2}}}',
        '{"user": {"android": {"min_build": "2"}}}',
        '{"user": {"android": {"min_build": -1}}}',
        '{"user": {"android": {"min_build": true}}}',
        '{"user": {"android": {"update_url": "http://example.com"}}}',
        '{"user": {"features": {"pay": "off"}}}',
        '{"user": {"features": []}}',
    ],
)
def test_a_mistake_is_refused(raw):
    with pytest.raises(ValueError):
        parse_app_config(raw)


def test_a_mistake_stops_the_start(monkeypatch):
    monkeypatch.setenv("FIDELIA_APP_CONFIG", "{not json")
    with pytest.raises(ValueError):
        check_settings()


@pytest.mark.asyncio
async def test_endpoint_needs_no_sign_in(monkeypatch):
    monkeypatch.setenv("FIDELIA_APP_CONFIG", RAW)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.get("/api/app-config", params={"app": "retailer", "platform": "android"}, headers={"Authorization": "Bearer stale"})
        bare = await client.get("/api/app-config")
    assert res.status_code == 200
    assert res.json()["min_build"] == 7
    assert res.json()["features"] == {"collect_payment": False}
    assert bare.status_code == 200
    assert bare.json() == NOTHING
