#!/usr/bin/env python3
"""Reusable Grok-powered X/Twitter watchlist monitor for Hermes no-agent cron.

Configuration is via environment variables so the script can be shared without
hardcoding personal paths. Empty stdout means "no alert".
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

HOME = Path.home()
SOURCE_FILE = Path(os.environ.get("GROK_X_WATCH_SOURCE_FILE", "")).expanduser()
STATE_FILE = Path(os.environ.get("GROK_X_WATCH_STATE_FILE", str(HOME / ".hermes" / "state" / "grok_x_watch_seen.json"))).expanduser()
LOG_FILE = Path(os.environ.get("GROK_X_WATCH_LOG_FILE", str(HOME / ".hermes" / "logs" / "grok_x_watch.log"))).expanduser()
RESULTS_DIR = Path(os.environ.get("GROK_X_WATCH_RESULTS_DIR", str(HOME / "Desktop" / "X监测结果"))).expanduser()
TITLE = os.environ.get("GROK_X_WATCH_TITLE", "X 热帖提醒")
GROK = os.environ.get("GROK_CLI", "grok")
VIEW_THRESHOLD = int(os.environ.get("VIEW_THRESHOLD", "2000"))
RECENT_WINDOW = os.environ.get("RECENT_WINDOW", "最近 2 小时")
TIMEOUT_SECONDS = int(os.environ.get("GROK_WATCH_TIMEOUT", "170"))
WATCH_LIMIT = int(os.environ.get("WATCH_LIMIT", "0") or "0")

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "author_name": {"type": "string"},
                    "handle": {"type": "string"},
                    "posted_at": {"type": "string"},
                    "url": {"type": "string"},
                    "views": {"type": "integer"},
                    "text": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["handle", "posted_at", "url", "views", "text"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


def log(msg: str) -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(f"[{ts}] {msg}\n")


def load_handles() -> list[dict[str, str]]:
    if not SOURCE_FILE or not SOURCE_FILE.exists():
        raise FileNotFoundError(f"watchlist file not found: {SOURCE_FILE or 'GROK_X_WATCH_SOURCE_FILE is empty'}")
    text = SOURCE_FILE.read_text(encoding="utf-8")
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for line in text.splitlines():
        if "@" not in line:
            continue
        parts = [p.strip() for p in line.strip().strip("|").split("|")] if "|" in line else [line.strip()]
        handle = ""
        name = ""
        url = ""
        for p in parts:
            m = re.search(r"@([A-Za-z0-9_]{1,15})\b", p)
            if m:
                handle = "@" + m.group(1)
            if "x.com/" in p or "twitter.com/" in p:
                url = p.strip("<>()[] ")
        if len(parts) >= 3:
            name = parts[1]
        if not name and handle:
            name = handle
        if handle and handle.lower() not in seen:
            seen.add(handle.lower())
            rows.append({"name": name, "handle": handle, "url": url or f"https://x.com/{handle[1:]}"})
    if WATCH_LIMIT > 0:
        rows = rows[:WATCH_LIMIT]
    return rows


SEEN_MAX = 5000


def load_seen() -> list[str]:
    """Return already-alerted URLs in recency order (oldest first, newest last)."""
    if not STATE_FILE.exists():
        return []
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        # De-duplicate while preserving insertion order in case of a hand-edited file.
        result: list[str] = []
        seen_once: set[str] = set()
        for url in data.get("seen_urls", []):
            if url not in seen_once:
                seen_once.add(url)
                result.append(url)
        return result
    except Exception as e:
        log(f"failed to load state: {e}")
        return []


def save_seen(seen_urls: list[str]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    # Truncate by recency: drop the oldest, keep the most recent SEEN_MAX.
    recent = seen_urls[-SEEN_MAX:]
    STATE_FILE.write_text(json.dumps({"seen_urls": recent}, ensure_ascii=False, indent=2), encoding="utf-8")


def normalize_url(url: str) -> str:
    url = (url or "").strip()
    url = re.sub(r"\?.*$", "", url)
    url = url.replace("twitter.com/", "x.com/")
    return url


def is_valid_status_url(url: str) -> bool:
    return bool(re.match(r"^https://x\.com/[A-Za-z0-9_]{1,15}/status/\d+$", url))


def parse_first_json_object(text: str) -> dict[str, Any]:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    decoder = json.JSONDecoder()
    try:
        obj, _ = decoder.raw_decode(text)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    for m in re.finditer(r"{", text):
        try:
            obj, _ = decoder.raw_decode(text[m.start():])
            if isinstance(obj, dict):
                return obj
        except Exception:
            continue
    raise json.JSONDecodeError("no JSON object found", text, 0)


def run_grok(handles: list[dict[str, str]]) -> dict[str, Any]:
    handle_lines = "\n".join(f"- {h['name']} {h['handle']} {h['url']}" for h in handles)
    prompt = f"""
你是一个 X/Twitter 信息监测员。请调用你可用的联网/X 搜索能力，检查下面这些账号在 {RECENT_WINDOW} 发布、转发或引用中值得注意的最新帖子。

目标：只返回浏览量 views >= {VIEW_THRESHOLD} 的帖子。必须尽量读取真实 X 页面或搜索结果里的浏览量；不要用点赞数/转发数冒充浏览量；无法确认浏览量的帖子不要返回。

输出要求：
- 严格按 JSON Schema 输出。
- items 里只放符合条件的帖子。
- 每个帖子包含 author_name、handle、posted_at、url、views、text、reason。
- url 必须是具体状态链接，格式类似 https://x.com/handle/status/1234567890123456789；不能使用 xxx、占位符或个人主页链接。
- views 必须是页面显示的浏览量数字；无法确认就不要返回。
- reason 用一句中文说明为什么值得提醒。
- 不要编造 URL、时间、浏览量。
- 如果时间不够，优先返回你已经确认的 items，不要继续深挖。

待监测账号：
{handle_lines}
""".strip()
    cmd = [
        GROK,
        "--single",
        prompt,
        "--output-format",
        "json",
        "--json-schema",
        json.dumps(SCHEMA, ensure_ascii=False),
        "--max-turns",
        "2",
        "--permission-mode",
        "bypassPermissions",
    ]
    started = time.time()
    proc = subprocess.run(cmd, text=True, capture_output=True, timeout=TIMEOUT_SECONDS)
    elapsed = time.time() - started
    if proc.returncode != 0:
        raise RuntimeError(f"grok exited {proc.returncode}: {proc.stderr[-800:] or proc.stdout[-800:]}")
    outer = parse_first_json_object(proc.stdout)
    data = outer.get("structuredOutput") if isinstance(outer.get("structuredOutput"), dict) else parse_first_json_object(outer.get("text", ""))
    log(f"run handles={len(handles)} elapsed={elapsed:.1f}s items={len(data.get('items') or [])}")
    return data


def format_message(items: list[dict[str, Any]]) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [f"{TITLE}（>{VIEW_THRESHOLD} 浏览）", f"检测时间：{now}", ""]
    for i, it in enumerate(items, 1):
        handle = str(it.get("handle", "")).strip()
        name = str(it.get("author_name", "")).strip()
        views = int(it.get("views") or 0)
        text = re.sub(r"\s+", " ", str(it.get("text", "")).strip())
        reason = str(it.get("reason", "")).strip()
        url = normalize_url(str(it.get("url", "")))
        posted_at = str(it.get("posted_at", "")).strip()
        lines.extend([
            f"{i}. {name} {handle}｜{views:,} 浏览｜{posted_at}",
            text,
            f"看点：{reason}" if reason else "",
            url,
            "",
        ])
    return "\n".join(line for line in lines if line is not None).strip()


def save_query_result(*, handles_count: int, raw_items: list[dict[str, Any]] | None = None, new_items: list[dict[str, Any]] | None = None, status: str = "ok", error: str | None = None) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    path = RESULTS_DIR / f"{now.strftime('%Y-%m-%d_%H-%M-%S')}_X监测结果.md"
    raw_items = raw_items or []
    new_items = new_items or []
    lines: list[str] = [
        f"# X 监测结果 · {now.strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        f"- 状态：{status}",
        f"- 监测人数：{handles_count}",
        f"- 时间窗口：{RECENT_WINDOW}",
        f"- 浏览量阈值：{VIEW_THRESHOLD}",
        f"- Grok CLI：{GROK}",
        f"- 原始命中数：{len(raw_items)}",
        f"- 新提醒数：{len(new_items)}",
    ]
    if error:
        lines.extend(["", "## 错误", "", error])
    for heading, items in (("本次新提醒", new_items), ("Grok 原始命中", raw_items)):
        lines.extend(["", f"## {heading}", ""])
        if items:
            for i, it in enumerate(items, 1):
                lines.extend([
                    f"### {i}. {it.get('author_name', '')} {it.get('handle', '')}",
                    "",
                    f"- 发布时间：{it.get('posted_at', '')}",
                    f"- 浏览量：{it.get('views', '')}",
                    f"- 链接：{it.get('url', '')}",
                    f"- 看点：{it.get('reason', '')}",
                    "",
                    str(it.get("text", "")).strip(),
                    "",
                ])
        else:
            lines.append("无")
    lines.extend(["", "## JSON 备份", "", "```json"])
    lines.append(json.dumps({"status": status, "error": error, "raw_items": raw_items, "new_items": new_items}, ensure_ascii=False, indent=2))
    lines.append("```")
    path.write_text("\n".join(lines), encoding="utf-8")
    log(f"saved query result: {path}")
    return path


def main() -> int:
    handles_count = 0
    try:
        handles = load_handles()
        handles_count = len(handles)
        if not handles:
            print(f"⚠️ X 监测失败：未从文件提取到 handle：{SOURCE_FILE}")
            return 0
        seen_urls = load_seen()
        seen_set = set(seen_urls)
        result = run_grok(handles)
        raw_items = result.get("items") or []
        new_items: list[dict[str, Any]] = []
        for it in raw_items:
            url = normalize_url(str(it.get("url", "")))
            if not url or not is_valid_status_url(url) or url in seen_set:
                continue
            try:
                views = int(it.get("views") or 0)
            except Exception:
                continue
            if views < VIEW_THRESHOLD:
                continue
            it["url"] = url
            new_items.append(it)
            seen_set.add(url)
            seen_urls.append(url)
        if new_items:
            save_seen(seen_urls)
        save_query_result(handles_count=handles_count, raw_items=raw_items, new_items=new_items, status="ok")
        if new_items:
            print(format_message(new_items))
        log(f"checked handles={handles_count} raw_items={len(raw_items)} new_items={len(new_items)}")
        return 0
    except subprocess.TimeoutExpired:
        try:
            save_query_result(handles_count=handles_count, status="timeout", error=f"grok timeout after {TIMEOUT_SECONDS}s")
        except Exception as save_error:
            log(f"failed to save timeout result: {repr(save_error)}")
        log(f"timeout after {TIMEOUT_SECONDS}s")
        return 0
    except Exception as e:
        try:
            save_query_result(handles_count=handles_count, status="error", error=repr(e))
        except Exception as save_error:
            log(f"failed to save error result: {repr(save_error)}")
        print(f"⚠️ X 监测失败：{e}")
        log(f"error: {repr(e)}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
