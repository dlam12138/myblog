"""Export a small public reading-statistics snapshot using the official WeRead Skill API."""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SHANGHAI = timezone(timedelta(hours=8))
GATEWAY = "https://i.weread.qq.com/api/agent/gateway"
SKILL_VERSION = "1.0.5"
MODES = ("weekly", "monthly", "annually", "overall")


class CalendarDataError(ValueError):
    """Calendar validation errors with fixed messages safe to include in CI logs."""


def api_key() -> str:
    key = os.environ.get("WEREAD_API_KEY", "").strip()
    if not key and (ROOT / ".env").exists():
        for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
            name, sep, value = line.strip().partition("=")
            if sep and name == "WEREAD_API_KEY":
                key = value.strip().strip("\"'")
                break
    if not key:
        raise ValueError("Set WEREAD_API_KEY in the environment or the ignored .env file first.")
    return key


def number(value, field: str, *, optional: bool = False):
    if value is None and optional:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"Invalid reading statistic: {field}; keeping the previous snapshot.")
    return value


def request_api(key: str, api_name: str, **parameters) -> dict:
    body = json.dumps({"api_name": api_name, **parameters,
                       "skill_version": SKILL_VERSION}).encode()
    request = Request(GATEWAY, data=body, headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=30) as response:
            raw = response.read(4_000_001)
    except HTTPError as exc:
        raise ValueError(f"WeRead returned HTTP {exc.code}; keeping the previous snapshot.") from None
    except (URLError, TimeoutError, OSError):
        raise ValueError("WeRead is temporarily unreachable; keeping the previous snapshot.") from None
    if len(raw) > 4_000_000:
        raise ValueError("WeRead response exceeded the size limit.")
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeError):
        raise ValueError("WeRead returned an invalid response.") from None
    if not isinstance(payload, dict):
        raise ValueError("Unexpected WeRead response shape.")
    # An upgrade instruction is a hard stop: inspect official skill docs before retrying.
    if payload.get("upgrade_info"):
        raise ValueError("WeRead requires a Skill upgrade. Update official Skill docs and this exporter before retrying.")
    if payload.get("errcode", 0) != 0:
        raise ValueError("WeRead rejected the request. Check the API Key and official Skill version.")
    data = payload.get("data", payload)
    if not isinstance(data, dict):
        raise ValueError("Unexpected WeRead data shape.")
    if data.get("upgrade_info"):
        raise ValueError("WeRead requires a Skill upgrade before continuing.")
    if data.get("errcode", 0) != 0:
        raise ValueError("WeRead rejected the request.")
    return data


def request_stats(key: str, mode: str) -> dict:
    return request_api(key, "/readdata/detail", mode=mode, baseTime=0)


def normalize(data: dict, mode: str, now: datetime) -> dict:
    """Allowlist public statistics; never store the raw account response."""
    base = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    period = {"weekly": (now - timedelta(days=now.weekday())).date().isoformat(),
              "monthly": now.strftime("%Y-%m"), "annually": str(now.year), "overall": "overall"}[mode]
    result = {
        "period": period,
        # Official docs: all these durations are SECONDS, not minutes.
        "total_seconds": number(data.get("totalReadTime"), "totalReadTime"),
        "reading_days": number(data.get("readDays"), "readDays", optional=True),
        "daily_average_seconds": number(data.get("dayAverageReadTime"), "dayAverageReadTime", optional=True),
        "books": [], "trend": [],
    }
    ranking = data.get("readLongest", [])
    if not isinstance(ranking, list):
        raise ValueError("Invalid book ranking.")
    for item in ranking[:10]:
        info = item.get("book") or item.get("albumInfo") or {}
        title = info.get("title")
        if not isinstance(title, str) or not title.strip():
            continue
        result["books"].append({"title": title.strip(), "author": str(info.get("author") or ""),
                                "seconds": number(item.get("readTime"), "readLongest.readTime")})
    # readTimes is a chart only, never a substitute for the authoritative total.
    buckets = data.get("readTimes", {})
    if not isinstance(buckets, dict):
        raise ValueError("Invalid reading trend.")
    for stamp, seconds in sorted(buckets.items(), key=lambda item: int(item[0])):
        date = datetime.fromtimestamp(int(stamp), SHANGHAI)
        if mode == "annually" and date.year != now.year:
            raise ValueError("Annual trend belongs to another year.")
        if mode == "monthly" and (date.year, date.month) != (base.year, base.month):
            raise ValueError("Monthly trend belongs to another month.")
        label = date.strftime({"weekly": "%m-%d", "monthly": "%m-%d", "annually": "%m月", "overall": "%Y"}[mode])
        result["trend"].append({"date": date.date().isoformat(), "label": label,
                                "seconds": number(seconds, "readTimes")})
    return result


def calendar_data(key: str, annual: dict, now: datetime, fetch_api=request_api) -> dict:
    """Use genuine daily buckets; never spread monthly totals across calendar cells."""
    days = {}
    seen = set()

    def add_buckets(buckets, year, month=None):
        if not isinstance(buckets, dict):
            raise CalendarDataError("Daily reading buckets are unavailable.")
        total = 0
        for stamp, value in buckets.items():
            date = datetime.fromtimestamp(int(stamp), SHANGHAI)
            if date.year != year or (month is not None and date.month != month):
                raise CalendarDataError("Daily reading bucket is outside its requested period.")
            if date.hour or date.minute or date.second:
                raise CalendarDataError("Expected daily buckets starting at midnight.")
            label = date.date().isoformat()
            if label in seen:
                raise CalendarDataError("Duplicate daily reading bucket.")
            seen.add(label)
            seconds = number(value, "daily reading seconds")
            # The API may pad the whole natural year/month with zero-valued days.
            # Future padding is not a reading record and must remain unknown in exports.
            if date.date() > now.date():
                if seconds != 0:
                    raise CalendarDataError("Future reading bucket contains nonzero time.")
                continue
            days[label] = seconds
            total += days[label]
        return total

    daily = annual.get("dailyReadTimes")
    expected = number(annual.get("totalReadTime"), "annual totalReadTime")
    if isinstance(daily, dict) and (daily or expected == 0):
        total = add_buckets(daily, now.year)
    else:
        total = 0
        for month in range(1, now.month + 1):
            data = fetch_api(key, "/readdata/detail", mode="monthly",
                             baseTime=int(datetime(now.year, month, 1, tzinfo=SHANGHAI).timestamp()))
            subtotal = add_buckets(data.get("readTimes"), now.year, month)
            if not math.isclose(subtotal, number(data.get("totalReadTime"), "monthly totalReadTime"), abs_tol=1):
                raise CalendarDataError("Monthly buckets are incomplete; cannot build an accurate heatmap.")
            total += subtotal
    if not math.isclose(total, expected, abs_tol=1):
        raise CalendarDataError("Daily buckets are incomplete; cannot build an accurate heatmap.")
    # Zero-fill only after complete coverage was validated. Future cells remain unknown.
    date = datetime(now.year, 1, 1, tzinfo=SHANGHAI).date()
    cells = []
    while date.year == now.year:
        cells.append({"date": date.isoformat(), "seconds": days.get(date.isoformat(), 0)
                      if date <= now.date() else None})
        date += timedelta(days=1)
    return {"year": now.year, "through": now.date().isoformat(), "days": cells}


def date_label(stamp) -> str:
    return datetime.fromtimestamp(int(stamp), SHANGHAI).date().isoformat() if stamp else ""


def cover_url(value) -> str:
    """Keep public HTTPS cover links only, without credentials or private account URLs."""
    if not isinstance(value, str):
        return ""
    try:
        url = urlsplit(value)
        allowed = ("qpic.cn", "gtimg.com", "weread.qq.com")
        if url.scheme == "https" and not url.username and not url.password and url.port in (None, 443) and any(
                url.hostname == domain or (url.hostname or "").endswith("." + domain) for domain in allowed):
            return value
    except ValueError:
        pass
    return ""


def notebook_data(key: str, fetch_api=request_api, showcase_books: int = 6) -> dict:
    """Read the complete notebook overview; showcase contents of the latest six books."""
    books, ids, cursors = [], set(), set()
    parameters = {"count": 100}
    while True:
        page = fetch_api(key, "/user/notebooks", **parameters)
        rows = page.get("books")
        if not isinstance(rows, list):
            raise ValueError("Notebook overview is unavailable.")
        for row in rows:
            book_id = str(row.get("bookId") or "")
            if not book_id or book_id in ids:
                raise ValueError("Missing or repeated notebook book ID.")
            ids.add(book_id)
            info = row.get("book") or {}
            books.append({"id": book_id, "title": str(info.get("title") or "未命名书籍"),
                          "author": str(info.get("author") or ""),
                          "cover": cover_url(info.get("cover")),
                          "highlights": number(row.get("noteCount", 0), "noteCount"),
                          "thoughts": number(row.get("reviewCount", 0), "reviewCount"),
                          "bookmarks": number(row.get("bookmarkCount", 0), "bookmarkCount"),
                          "sort": number(row.get("sort", 0), "sort")})
        if not page.get("hasMore"):
            break
        cursor = rows[-1].get("sort") if rows else None
        if cursor is None or cursor in cursors or len(books) > 10000:
            raise ValueError("Notebook pagination did not advance.")
        cursors.add(cursor)
        parameters["lastSort"] = cursor
    books.sort(key=lambda book: book["sort"], reverse=True)
    entries = []
    for book in books[:showcase_books]:
        data = fetch_api(key, "/book/bookmarklist", bookId=book["id"])
        if not isinstance(data.get("updated"), list):
            raise ValueError("Book highlights are unavailable.")
        chapters = {str(chapter.get("chapterUid")): str(chapter.get("title") or "")
                    for chapter in data.get("chapters", [])}
        for mark in data["updated"]:
            if mark.get("type", 1) != 1 or not mark.get("markText"):
                continue
            entries.append({"book_id": book["id"], "kind": "highlight",
                            "text": str(mark["markText"]), "original": "",
                            "chapter": chapters.get(str(mark.get("chapterUid")), ""),
                            "date": date_label(mark.get("createTime"))})
        cursor, seen = 0, set()
        while True:
            page = fetch_api(key, "/review/list/mine", bookid=book["id"], synckey=cursor, count=100)
            if not isinstance(page.get("reviews"), list):
                raise ValueError("Personal thoughts are unavailable.")
            for item in page["reviews"]:
                review = item.get("review") or {}
                if review.get("content"):
                    entries.append({"book_id": book["id"], "kind": "thought",
                                    "text": str(review["content"]), "original": str(review.get("abstract") or ""),
                                    "chapter": str(review.get("chapterName") or chapters.get(str(review.get("chapterUid")), "")),
                                    "date": date_label(review.get("createTime"))})
            if not page.get("hasMore"):
                break
            cursor = page.get("synckey")
            if not cursor or cursor in seen or len(seen) >= 100:
                raise ValueError("Thought pagination did not advance.")
            seen.add(cursor)
    entries.sort(key=lambda entry: entry["date"], reverse=True)
    return {"books": books, "showcase_book_ids": [book["id"] for book in books[:showcase_books]],
            "entries": entries, "total_highlights": sum(book["highlights"] for book in books),
            "total_thoughts": sum(book["thoughts"] for book in books),
            "total_bookmarks": sum(book["bookmarks"] for book in books)}


def synchronize(path: Path, key: str, *, fetch=request_stats, now=None, fetch_api=None) -> bool:
    now = now or datetime.now(SHANGHAI)
    # Finish and validate every request before replacing a previously valid file.
    raw_periods = {mode: fetch(key, mode) for mode in MODES}
    snapshot = {"schema_version": 2, "periods": {
        mode: normalize(raw_periods[mode], mode, now) for mode in MODES}}
    if fetch_api is not None:
        snapshot["calendar"] = calendar_data(key, raw_periods["annually"], now, fetch_api)
        snapshot["notebooks"] = notebook_data(key, fetch_api)
    previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if {k: v for k, v in previous.items() if k != "updated_at"} == snapshot:
        return False
    snapshot["updated_at"] = now.isoformat(timespec="seconds")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
    return True


if __name__ == "__main__":
    try:
        changed = synchronize(ROOT / "data/weread.json", api_key(), fetch_api=request_api)
        print("Reading statistics updated." if changed else "No reading-statistic changes.")
    except CalendarDataError as exc:
        # This exception only contains fixed exporter messages, never raw API values.
        print(f"Reading sync failed: {exc} Existing data retained.", file=sys.stderr)
        sys.exit(1)
    except (ValueError, OSError, OverflowError):
        # Do not dump credentials, request headers, or private response bodies into CI logs.
        print("Reading sync failed; existing data retained. Check Key, network and official Skill compatibility.", file=sys.stderr)
        sys.exit(1)
