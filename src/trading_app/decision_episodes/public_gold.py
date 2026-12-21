"""P1-only, immutable monthly XAUUSD candles. Never import a broker or trading service."""

import gzip
import hashlib
import io
import json
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import urlopen

import numpy as np

from .artifacts import _contained, read_metadata
from .chart_dataset import _write_json
from .protocol import content_hash

SOURCE = "kevingtlin/Market-Data-Lab"
REVISION = "9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7"
TREE_HASH = "8ffe9af012c80997a71559f7086812daf46823933ca350bb022067582da4985b"
RAW = Path("data/raw/public/xauusd/dukascopy-m1-2016-2025-01")
YEARS = range(2016, 2026)
MONTHS = tuple(f"{y}-{m:02}" for y in YEARS for m in range(1, 13))
# S05.3 is an independent, earlier snapshot. Never expand the original catalog.
EARLY_RAW = RAW.parent/"dukascopy-m1-2010-2015-01"
EARLY_MONTHS = tuple(f"{y}-{m:02}" for y in range(2010, 2016) for m in range(1, 13))
EARLY_HASH = "fb7ab92cc505cfff21e53b9c58a957fe676be446800142b0e2cc4db15cf81ec4"
SIDES = ("bid", "ask")
SIZE_LIMIT = 3_000_000


def local(root, relative):
    path = root.resolve() / relative
    if _contained(root, path) != path:
        raise ValueError("redirected archive path")
    return path


def key(month, side, *, early=False):
    if month not in (EARLY_MONTHS if early else MONTHS) or side not in SIDES:
        raise ValueError("unregistered gold month or price side")
    return f"xauusd/{side}/m1/xauusd_{side}_m1_{month.replace('-', '_')}.csv"


def download(url, limit):
    """Single low-concurrency fetch. Never work around a provider rate limit."""
    for attempt in range(3):
        try:
            with urlopen(url, timeout=35) as response:
                if response.status != 200 or response.url != url:
                    raise ValueError("unexpected public source response")
                data = response.read(limit + 1)
                if not 0 < len(data) <= limit:
                    raise ValueError("invalid public file size")
                return data
        except HTTPError as exc:
            if exc.code not in (500, 502, 503, 504) or attempt == 2:
                raise
        except OSError:
            if attempt == 2:
                raise
        time.sleep(2 ** (attempt + 1))


def catalog(folder, *, online=False, early=False):
    path = local(folder, "catalog.json")
    if path.exists():
        hashes = read_metadata(path)[0]
    elif online:
        raw = download(f"https://api.github.com/repos/{SOURCE}/git/trees/{REVISION}?recursive=1",
                       4_000_000)
        tree = json.loads(raw)
        if tree["truncated"]:
            raise ValueError("incomplete source tree")
        indexed = {item["path"]: item["sha"] for item in tree["tree"]}
        selected = EARLY_MONTHS if early else MONTHS
        names = [key(m, s, early=early) for m in selected for s in SIDES]
        hashes = {name: indexed[name] for name in names}
    else:
        raise FileNotFoundError("missing catalog; run fetch first")
    expected = EARLY_HASH if early else TREE_HASH
    if hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest() != expected:
        raise ValueError("unexpected public source snapshot")
    if not path.exists():
        with TemporaryDirectory(dir=folder) as work:
            tmp = Path(work)/"catalog.json"
            _write_json(tmp, hashes)
            tmp.rename(path)
    return hashes


def check_blob(data, expected):
    # Compare raw bytes to the pinned Git inventory, not to a moving branch name.
    blob = b"blob %d\0" % len(data) + data
    if hashlib.sha1(blob, usedforsecurity=False).hexdigest() != expected:
        raise ValueError("monthly file differs from pinned source")
    return hashlib.sha256(data).hexdigest()


def read_month(folder, month, hashes, *, early=False):
    key(month, "bid", early=early)
    directory = local(folder, month)
    receipt = read_metadata(local(directory, "receipt.json"))[0]
    if (receipt["month"] != month or receipt["revision"] != REVISION
            or receipt["source"] != SOURCE or receipt["sha256"] != content_hash(receipt["files"])):
        raise ValueError("changed monthly receipt")
    pair = {}
    for side in SIDES:
        with gzip.open(local(directory, side+".csv.gz"), "rb") as stream:
            data = stream.read(SIZE_LIMIT + 1)
        meta = receipt["files"][side]
        if len(data) > SIZE_LIMIT or check_blob(data, hashes[key(month, side, early=early)]) != meta["sha256"]:
            raise ValueError("changed monthly content")
        if datetime.fromisoformat(meta["received_utc"]).tzinfo != UTC:
            raise ValueError("missing retrieval timestamp")
        pair[side] = data
    return receipt, pair


def fetch(root, progress=print, *, early=False):
    """Each validated bid/ask pair is a resumable unit. Never replace an existing month."""
    folder = local(root, EARLY_RAW if early else RAW)
    selected = EARLY_MONTHS if early else MONTHS
    folder.mkdir(parents=True, exist_ok=True)
    hashes = catalog(folder, online=True, early=early)
    saved = reused = 0
    for index, month in enumerate(selected, 1):
        target = local(folder, month)
        if target.exists():
            read_month(folder, month, hashes, early=early)
            reused += 1
            continue
        if shutil.disk_usage(folder).free < 2_000_000_000:
            raise OSError("less than 2 GB free; stop before downloading another month")
        progress(f"{index}/{len(selected)} requesting {month}")
        with TemporaryDirectory(dir=folder, prefix=".incoming-") as temp:
            work = Path(temp)
            files = {}
            for side in SIDES:
                name = key(month, side, early=early)
                url = f"https://raw.githubusercontent.com/{SOURCE}/{REVISION}/{name}"
                data = download(url, SIZE_LIMIT)
                files[side] = dict(received_utc=datetime.now(UTC).isoformat(),
                                   sha256=check_blob(data, hashes[name]), bytes=len(data))
                (work/(side+".csv.gz")).write_bytes(gzip.compress(data, compresslevel=2, mtime=0))
                time.sleep(0.2)
            receipt = dict(month=month, revision=REVISION, source=SOURCE,
                           files=files, sha256=content_hash(files))
            _write_json(work/"receipt.json", receipt)
            work.rename(target)
        saved += 1
    return dict(saved=saved, reused=reused, months=len(selected))


def parse(data, month):
    """Return UTC minute indexes and OHLC. Never sort, deduplicate or fill gaps."""
    if data.split(b"\n", 1)[0].strip() != b"timestamp,open,high,low,close":
        raise ValueError("unexpected XAUUSD header")
    rows = np.loadtxt(io.BytesIO(data), delimiter=",", skiprows=1, ndmin=2, comments=None)
    if rows.shape[1] != 5 or not len(rows) or not np.isfinite(rows).all():
        raise ValueError("invalid XAUUSD data")
    minutes = rows[:, 0] / 60_000
    start = np.datetime64(month, "M")
    left, right = (int(t.astype("datetime64[m]").astype(int))
                   for t in (start, start + np.timedelta64(1, "M")))
    if (minutes[0] < left or minutes[-1] >= right or np.any(minutes % 1)
            or np.any(np.diff(minutes) <= 0)):
        raise ValueError("invalid, duplicate or unordered UTC minute")
    op, high, low, close = rows[:, 1:].T
    if np.any((low <= 0) | (low > np.minimum(op, close)) | (high < np.maximum(op, close))):
        raise ValueError("invalid OHLC")
    return minutes.astype(np.int64), rows[:, 1:]


def clean(times, bid, ask, previous=None):
    """A repeated, jointly flat quote is not evidence of a minute of trading."""
    flat = (bid[:, 1] == bid[:, 2]) & (ask[:, 1] == ask[:, 2])
    crossed = (ask < bid).any(axis=1)
    same = (bid[1:, 3] == bid[:-1, 3]) & (ask[1:, 3] == ask[:-1, 3])
    initial = previous is None or previous[0] != times[0] - 1 or (
        bid[0, 3] == previous[1] and ask[0, 3] == previous[2])
    unchanged = flat & np.r_[initial, same | (np.diff(times) != 1)]
    keep = ~(unchanged | crossed)
    stats = dict(paired=len(times), stale=int(unchanged.sum()), crossed=int(crossed.sum()),
                 kept=int(keep.sum()), absent_inside=int(np.sum(np.diff(times)-1)))
    return times[keep], bid[keep], stats, (times[-1], bid[-1, 3], ask[-1, 3])


def months(root, *, early=False):
    """Stream verified quotes; downstream research uses bid charts, never simulated fills."""
    folder = local(root, EARLY_RAW if early else RAW)
    hashes = catalog(folder, early=early)
    previous = None
    for month in (EARLY_MONTHS if early else MONTHS):
        receipt, pair = read_month(folder, month, hashes, early=early)
        times, bid = parse(pair["bid"], month)
        ask_times, ask = parse(pair["ask"], month)
        if not np.array_equal(times, ask_times):
            raise ValueError(f"{month} bid/ask timestamp mismatch")
        t, prices, stats, previous = clean(times, bid, ask, previous)
        if not len(t):
            raise ValueError(f"{month} contains no usable prices")
        yield month, t, prices, dict(**stats, receipt_sha256=content_hash(receipt))
