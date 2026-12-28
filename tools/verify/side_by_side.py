"""A gate's independent port checks, run side by side.

A gate made of separate boots of the port (verify_wavecf_ui, verify_octa303_ui) ran them one after another on a
4-core runner. `side_by_side(checks)` runs the checks (callables, each returning its PASS line) at once, at most
OCTABAM_GATE_JOBS at a time (each boot holds about 1 GB; unset it is 3, 0 is no cap), prints their lines in the
order the checks were given, and raises the first failure in that order once every check has finished. A check
that shares nothing with the others can go here: its own output directory, its own copy of the card.
"""
import os
from concurrent.futures import ThreadPoolExecutor


def jobs(n):
    """The checks to run at once, of n."""
    v = os.environ.get("OCTABAM_GATE_JOBS", "").strip()
    j = int(v) if v else 3
    return n if j <= 0 else max(1, min(j, n))


def side_by_side(checks):
    if not checks:
        return
    with ThreadPoolExecutor(jobs(len(checks))) as pool:
        futures = [pool.submit(c) for c in checks]
    first = None
    for c, f in zip(checks, futures):
        try:
            print(f.result(), flush=True)
        except BaseException as e:      # noqa: BLE001  (every check reports before the first failure is raised)
            print(f"FAIL {getattr(c, '__name__', 'check')}: {e!r}", flush=True)
            first = first or e
    if first is not None:
        raise first
