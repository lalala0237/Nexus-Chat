import importlib.util
import json
from pathlib import Path

SCRIPT = (
    Path(__file__).resolve().parent.parent
    / "scripts"
    / "update_version_files.py"
)


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "update_version_files", SCRIPT
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_build_version_files_writes_matching_asset_names(tmp_path):
    module = _load_script()
    version_json, history = module.build_version_files(
        target_repo=tmp_path,
        version="1.0.0rc5",
        tag="v1.0.0rc5",
        repo="owner/repo",
        windows_hash="win",
        macos_hash="mac",
        android_hash="and",
        date="2026-01-01 00:00:00 CST",
    )

    assert version_json["latest_version"] == "1.0.0rc5"
    assert version_json["is_prerelease"] is True
    assert version_json["downloads"]["windows"].endswith(
        "/v1.0.0rc5/Nexus-Chat-Windows-v1.0.0rc5.msi"
    )
    assert history[0]["version"] == "1.0.0rc5"

    saved = json.loads(
        (tmp_path / "version.json").read_text(encoding="utf-8")
    )
    assert saved["latest_version"] == "1.0.0rc5"

    history_text = (tmp_path / "version_history.json").read_text(
        encoding="utf-8"
    )
    assert history_text.lstrip().startswith("//")


def test_merge_history_deduplicates_versions():
    module = _load_script()
    existing = json.dumps(
        {"history": [{"version": "1.0.0"}, {"version": "1.0.0rc5"}]}
    )
    merged = module.merge_history(existing, {"version": "1.0.0rc5"})
    assert [entry["version"] for entry in merged] == ["1.0.0rc5", "1.0.0"]
