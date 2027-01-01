import asyncio

import pytest

import nexus_chat.updater as updater
from nexus_chat.updater import (
    UpdateManager,
    compare_versions,
    normalize_history,
    parse_version,
    strip_json_comments,
)


def test_parse_version_accepts_v_prefix_and_prerelease():
    assert parse_version("v1.2.3") == ((1, 2, 3), 4, 0)
    assert parse_version("1.0.0rc4") == ((1, 0, 0), 3, 4)
    assert parse_version("main") is None


def test_compare_versions_orders_prereleases_before_final():
    assert compare_versions("1.0.0", "1.0.0rc4") == 1
    assert compare_versions("1.0.0rc4", "1.0.0rc3") == 1
    assert compare_versions("1.0.0rc3", "0.9.9") == 1
    assert compare_versions("1.0.0-rc1", "1.0.0rc1") == 0
    assert compare_versions("v1.0.0", "1.0.0") == 0


def test_compare_versions_rejects_garbage():
    with pytest.raises(ValueError):
        compare_versions("main", "1.0.0rc4")


def test_strip_json_comments():
    text = "// header\n{\n  // note\n  \"a\": 1\n}\n"
    assert strip_json_comments(text) == '{\n  "a": 1\n}'


def test_normalize_history_supports_new_and_legacy_formats():
    new_format = normalize_history(
        {"history": [{"version": "1.0.0", "release_date": "2026-01-01"}]}
    )
    assert new_format[0]["version"] == "1.0.0"

    legacy_format = normalize_history(
        {"0.1.0": {"date": "2026-01-02", "notes": "initial"}}
    )
    assert legacy_format[0]["version"] == "0.1.0"
    assert legacy_format[0]["release_date"] == "2026-01-02"
    assert legacy_format[0]["notes"] == "initial"


def test_check_for_updates_reports_newer_version(monkeypatch):
    manager = UpdateManager("1.0.0rc4")

    async def fake_fetch(url):
        return {
            "latest_version": "1.0.0",
            "release_notes": "stable release",
            "downloads": {"windows": "https://example.com/app.msi"},
        }

    monkeypatch.setattr(manager, "_fetch_json", fake_fetch)
    monkeypatch.setattr(updater, "current_platform_key", lambda: "windows")

    result = asyncio.run(manager.check_for_updates())
    assert result["has_update"] is True
    assert result["new_version"] == "1.0.0"
    assert result["download_url"] == "https://example.com/app.msi"


def test_check_for_updates_does_not_raise_for_invalid_remote_version(monkeypatch):
    manager = UpdateManager("1.0.0rc4")

    async def fake_fetch(url):
        return {"latest_version": "main", "downloads": {}}

    monkeypatch.setattr(manager, "_fetch_json", fake_fetch)

    result = asyncio.run(manager.check_for_updates())
    assert result["has_update"] is False
    assert "main" in result["warning"]


def test_fetch_version_history_normalizes_entries(monkeypatch):
    manager = UpdateManager("1.0.0rc4")

    async def fake_fetch(url):
        return {"history": [{"version": "1.0.0", "release_date": "2026-01-01"}]}

    monkeypatch.setattr(manager, "_fetch_json", fake_fetch)

    entries = asyncio.run(manager.fetch_version_history())
    assert entries[0]["version"] == "1.0.0"


def test_current_platform_key_never_calls_platform_system(monkeypatch):
    import platform

    def fail(*args, **kwargs):
        raise AssertionError("platform.system() must not be called")

    monkeypatch.setattr(platform, "system", fail)
    assert updater.current_platform_key() in {
        "windows",
        "macos",
        "android",
        "linux",
        "unknown",
    }
