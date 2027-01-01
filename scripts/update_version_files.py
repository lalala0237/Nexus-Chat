#!/usr/bin/env python3
"""Update version.json / version_history.json in the NC-Updater repository.

Used by the release workflow. Kept as a standalone script so the JSON contract
can be tested locally without running the whole CI pipeline.
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib

HISTORY_HEADER = """// ====================================================================
//  Nexus Chat - 版本发布历史记录文件 (Version Release History)
// ====================================================================
//  本文件由 GitHub Actions 自动更新，请勿手动编辑。
//  顶部 "//" 开头的行是注释，客户端解析前会先剔除。
// ====================================================================
"""

CST = datetime.timezone(datetime.timedelta(hours=8))


def now_string() -> str:
    return datetime.datetime.now(CST).strftime("%Y-%m-%d %H:%M:%S CST")


def strip_json_comments(text: str) -> str:
    return "\n".join(
        line for line in text.splitlines() if not line.strip().startswith("//")
    )


def merge_history(existing_text: str, new_entry: dict) -> list:
    entries = []
    if existing_text:
        try:
            data = json.loads(strip_json_comments(existing_text))
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("history"), list):
            entries = [e for e in data["history"] if isinstance(e, dict)]
        elif isinstance(data, list):
            entries = [e for e in data if isinstance(e, dict)]

    return [new_entry] + [
        entry for entry in entries if entry.get("version") != new_entry["version"]
    ]


def build_version_files(
    target_repo: pathlib.Path,
    version: str,
    tag: str,
    repo: str,
    windows_hash: str = "",
    macos_hash: str = "",
    android_hash: str = "",
    date: str | None = None,
) -> tuple[dict, list]:
    date = date or now_string()
    is_prerelease = "rc" in version.lower()

    downloads = {
        "windows": (
            f"https://github.com/{repo}/releases/download/{tag}/"
            f"Nexus-Chat-Windows-v{version}.msi"
        ),
        "macos": (
            f"https://github.com/{repo}/releases/download/{tag}/"
            f"Nexus-Chat-MacOS-v{version}.dmg"
        ),
        "android": (
            f"https://github.com/{repo}/releases/download/{tag}/"
            f"Nexus-Chat-Android-v{version}.apk"
        ),
    }
    checksums = {
        "windows": windows_hash,
        "macos": macos_hash,
        "android": android_hash,
    }
    entry = {
        "version": version,
        "release_date": date,
        "is_prerelease": is_prerelease,
        "tag_name": tag,
        "release_page": f"https://github.com/{repo}/releases/tag/{tag}",
        "downloads": downloads,
        "checksums": checksums,
    }
    version_json = {
        "latest_version": version,
        "release_date": date,
        "release_notes": f"Release {version}",
        "is_prerelease": is_prerelease,
        "tag_name": tag,
        "release_page": entry["release_page"],
        "downloads": downloads,
        "checksums": checksums,
    }

    history_path = target_repo / "version_history.json"
    existing_text = (
        history_path.read_text(encoding="utf-8") if history_path.exists() else ""
    )
    history = merge_history(existing_text, entry)

    target_repo.mkdir(parents=True, exist_ok=True)
    (target_repo / "version.json").write_text(
        json.dumps(version_json, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    history_path.write_text(
        HISTORY_HEADER
        + json.dumps({"history": history}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    return version_json, history


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target_repo", type=pathlib.Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--windows-hash", default="")
    parser.add_argument("--macos-hash", default="")
    parser.add_argument("--android-hash", default="")
    args = parser.parse_args(argv)

    build_version_files(
        target_repo=args.target_repo,
        version=args.version,
        tag=args.tag,
        repo=args.repo,
        windows_hash=args.windows_hash,
        macos_hash=args.macos_hash,
        android_hash=args.android_hash,
    )
    print(f"Updated version files for {args.tag} ({args.version})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
