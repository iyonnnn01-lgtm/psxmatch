# Small helpers for the soundtrack: run independent render tasks on every CPU core, and cache each result on disk.
# AUDIO_WORKERS=<n> overrides the worker count (1 = serial, useful for debugging).
import hashlib
import json
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "_cache")


def workers():
    try:
        n = int(os.environ.get("AUDIO_WORKERS", "0"))
    except ValueError:
        n = 0
    return max(1, n or (os.cpu_count() or 1))


def log(*a):
    print(f"[{time.strftime('%H:%M:%S')}]", *a, flush=True)


def source_hash(*files):
    """hash of the code files a result depends on (a change in a recipe or instrument invalidates the cache)"""
    h = hashlib.sha1()
    for f in files:
        p = os.path.join(HERE, f)
        if os.path.exists(p):
            h.update(open(p, "rb").read())
    return h.hexdigest()[:10]


def key_of(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:20]


def cache_get(key):
    p = os.path.join(CACHE, key + ".npy")
    if os.path.exists(p):
        try:
            return np.load(p)
        except Exception:
            return None
    return None


def cache_put(key, arr):
    os.makedirs(CACHE, exist_ok=True)
    tmp = os.path.join(CACHE, key + ".tmp.npy")
    np.save(tmp, np.asarray(arr, np.float32))
    os.replace(tmp, os.path.join(CACHE, key + ".npy"))


def pmap(fn, items, label="", chunksize=1):
    """fn(item) for every item, in worker processes (order of results = order of items).
    fn must be a module-level function. Falls back to serial when there is one worker or one item."""
    items = list(items)
    n = min(workers(), len(items))
    t0 = time.time()
    if n <= 1:
        out = [fn(x) for x in items]
    else:
        from concurrent.futures import ProcessPoolExecutor
        try:
            with ProcessPoolExecutor(max_workers=n) as ex:
                out = list(ex.map(fn, items, chunksize=chunksize))
        except (OSError, PermissionError, ImportError) as e:   # no multiprocessing here: serial
            log(f"{label}: parallel run not possible ({e}); serial")
            out = [fn(x) for x in items]
    if label:
        log(f"{label}: {len(items)} tasks on {max(n, 1)} worker(s) in {time.time() - t0:.1f} s")
    return out
