"""octabam-verbs with FRAME RECOVERY beside FRAME GUARD (local unit A-B only).

SHATTER is left out: its window block at 0x3be00 is the only 512 free words for the snapshot."""
import dataclasses, importlib.util, pathlib
_p = pathlib.Path(__file__).resolve().parents[2] / "octabam-verbs" / "remix.py"
_s = importlib.util.spec_from_file_location("_vrb", _p); _m = importlib.util.module_from_spec(_s); _s.loader.exec_module(_m)
R = _m.REMIX
_mods = [m for m in R.modules if m != "SHATTER"]; _mods.insert(_mods.index("FRAME GUARD") + 1, "FRAME RECOVERY")
_no = lambda t: tuple(x for x in t if (x[0] if isinstance(x, tuple) else x) != "SHATTER")
REMIX = dataclasses.replace(R, name="vrb-frrec", modules=tuple(_mods), evidence=(),
    fx2=_no(R.fx2), window=_no(R.window), window_demand=_no(R.window_demand), window_homes=_no(R.window_homes))
