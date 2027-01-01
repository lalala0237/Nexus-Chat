import json
import os
import re
import sys
import time

import httpx

VERSION_URL = "https://lalala0237.github.io/NC-Updater/version.json"
HISTORY_URL = "https://lalala0237.github.io/NC-Updater/version_history.json"

# 预发布标记的排序权重；正式版（无标记）固定排在最后
_PRE_RELEASE_RANKS = {
    "dev": 0,
    "a": 1,
    "alpha": 1,
    "b": 2,
    "beta": 2,
    "rc": 3,
    "pre": 3,
    "preview": 3,
}
_VERSION_RE = re.compile(
    r"^(\d+(?:\.\d+)*)(?:[.\-]?(dev|a|alpha|b|beta|rc|pre|preview)\.?(\d+)?)?$",
    re.IGNORECASE,
)
_FINAL_RANK = 4


def parse_version(version):
    """解析版本号，返回 (数字段元组, 预发布等级, 预发布序号)。

    无法解析时返回 None。
    """
    if not isinstance(version, str):
        return None

    value = version.strip().lstrip("vV")
    if not value:
        return None

    match = _VERSION_RE.match(value)
    if not match:
        return None

    numbers = tuple(int(part) for part in match.group(1).split("."))
    label = match.group(2)
    label_number = int(match.group(3)) if match.group(3) else 0

    if label is None:
        rank = _FINAL_RANK
    else:
        rank = _PRE_RELEASE_RANKS[label.lower()]

    return numbers, rank, label_number


def compare_versions(left: str, right: str) -> int:
    """比较两个版本号，返回 -1 / 0 / 1；任一无法解析时抛 ValueError。"""
    left_key = parse_version(left)
    right_key = parse_version(right)
    if left_key is None or right_key is None:
        raise ValueError(f"无法解析版本号: {left!r} / {right!r}")

    left_numbers, right_numbers = left_key[0], right_key[0]
    width = max(len(left_numbers), len(right_numbers))
    left_numbers += (0,) * (width - len(left_numbers))
    right_numbers += (0,) * (width - len(right_numbers))

    left_final = (left_numbers, left_key[1], left_key[2])
    right_final = (right_numbers, right_key[1], right_key[2])

    if left_final < right_final:
        return -1
    if left_final > right_final:
        return 1
    return 0


def strip_json_comments(text: str) -> str:
    """去掉以 // 开头的注释行，便于解析 NC-Updater 的版本文件。"""
    return "\n".join(
        line for line in text.splitlines() if not line.strip().startswith("//")
    )


def normalize_history(data) -> list:
    """把新旧两种历史格式统一成 [{version, release_date, ...}, ...]。"""
    entries = []

    if isinstance(data, dict):
        if isinstance(data.get("history"), list):
            entries = data["history"]
        else:
            # 旧格式: {"1.0.0": {"date": ..., "notes": ...}}
            for version, info in data.items():
                if not isinstance(info, dict):
                    continue
                entries.append(
                    {
                        "version": version,
                        "release_date": info.get(
                            "release_date", info.get("date", "")
                        ),
                        "notes": info.get("notes", info.get("release_notes", "")),
                        "is_prerelease": bool(info.get("is_prerelease", False)),
                    }
                )
    elif isinstance(data, list):
        entries = data

    return [entry for entry in entries if isinstance(entry, dict)]


def current_platform_key() -> str:
    """返回 downloads 字典使用的平台键：windows/macos/android/linux。

    只依赖 sys.platform，不要调用 platform.system()：
    在 Windows 上 platform.system() 可能走 WMI 查询，可能阻塞主线程数秒甚至更久，
    从而让 Toga 的 GUI 事件循环连同所有窗口一起卡死。
    """
    if (
        sys.platform == "android"
        or hasattr(sys, "getandroidapilevel")
        or "ANDROID_ROOT" in os.environ
    ):
        return "android"

    if sys.platform == "darwin":
        return "macos"
    if sys.platform.lower().startswith("win"):
        return "windows"
    if sys.platform.startswith("linux"):
        return "linux"
    return "unknown"


class UpdateManager:
    def __init__(
        self,
        current_version: str,
        version_url: str = VERSION_URL,
        history_url: str = HISTORY_URL,
        timeout: float = 15.0,
    ):
        self.current_version = current_version
        self.version_url = version_url
        self.history_url = history_url
        self.timeout = timeout

    async def _fetch_json(self, url: str):
        separator = "&" if "?" in url else "?"
        cache_busted = f"{url}{separator}t={time.time():.6f}"
        # 使用默认 TLS 校验，不要关闭证书验证
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(cache_busted)
            response.raise_for_status()
            return json.loads(strip_json_comments(response.text))

    async def fetch_version_history(self) -> list:
        data = await self._fetch_json(self.history_url)
        return normalize_history(data)

    async def check_for_updates(self) -> dict:
        data = await self._fetch_json(self.version_url)
        if not isinstance(data, dict):
            raise RuntimeError("version.json 格式无效")

        remote_version = str(
            data.get("latest_version") or data.get("version") or ""
        ).strip()
        result = {
            "has_update": False,
            "new_version": remote_version,
            "release_notes": data.get("release_notes", ""),
            "download_url": self._get_platform_url(data.get("downloads")),
            "warning": "",
        }

        if remote_version:
            try:
                is_newer = compare_versions(remote_version, self.current_version) > 0
            except ValueError:
                is_newer = False
                result["warning"] = f"无法识别的远端版本号: {remote_version!r}"
            result["has_update"] = is_newer

        return result

    def _get_platform_url(self, downloads):
        if not isinstance(downloads, dict):
            return None
        return downloads.get(current_platform_key())
