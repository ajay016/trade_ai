"""Offline P1: lossless development quote cache for repeated source comparisons."""

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from . import shape_dataset, tick_source, trade_group_labels
from .artifacts import read_metadata
from .chart_dataset import file_hash, _write_json
from .protocol import content_hash
from .public_gold import local
from .tick_outcomes import QuoteWindow

CACHE = Path("data/research/xauusd/source_retest/quotes-01")


def identity(chunks):
    if len(chunks) != 64 or sum(c[1]["quality"]["tick_count"] for c in chunks) != 40_117_559:
        raise ValueError("wrong development quote inventory")
    return dict(protocol=shape_dataset.DIGEST, reader=file_hash(Path(tick_source.__file__)),
                chunks=[c[1]["file"]["sha256"] for c in chunks])


def prepare(root, chunks):
    """Write only after the original decoder has verified each source file twice."""
    target = local(root, CACHE)
    source = identity(chunks)
    if target.exists():
        return verify(root, chunks)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".quotes-") as work:
        folder = Path(work)
        hashes = []
        blocks = trade_group_labels.quote_blocks(chunks, lambda s: print(s, flush=True))
        for start, q in blocks:
            path = folder/f"{start}.npz"
            np.savez_compressed(path, t=q.t, bid=q.bid, ask=q.ask)
            hashes.append(file_hash(path))
        manifest = dict(source=source, hashes=hashes)
        if identity(chunks) != source or len(hashes) != len(chunks):
            raise ValueError("quote source changed")
        _write_json(folder/"manifest.json", dict(manifest, digest=content_hash(manifest)))
        folder.rename(target)
    return verify(root, chunks)


def verify(root, chunks):
    data = read_metadata(local(root, CACHE/"manifest.json"))[0]
    if (data.pop("digest") != content_hash(data) or data["source"] != identity(chunks)
            or len(data["hashes"]) != len(chunks)):
        raise ValueError("wrong P1 quote cache")
    return data["hashes"]


def read(root, chunk, digest):
    _, meta, start, end = chunk
    path = local(root, CACHE/f"{start}.npz")
    if file_hash(path) != digest:
        raise ValueError("P1 quote cache mismatch")
    with np.load(path, allow_pickle=False) as rows:
        q = QuoteWindow(rows["t"], rows["bid"], rows["ask"], coverage_end=end)
    if len(q.t) != meta["quality"]["tick_count"] or q.t[0] < start or q.t[-1] >= end:
        raise ValueError("invalid quote bounds")
    return start, q


if __name__ == "__main__":
    root = Path.cwd()
    sources = tick_source.tick_chunks(root, shape_dataset._protocol(root))
    print("P1 cache ready", content_hash(prepare(root, sources)))
