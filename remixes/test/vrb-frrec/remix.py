"""octabam-verbs with FRAME RECOVERY beside FRAME GUARD (local unit diagnostics only, not for merge)."""
import dataclasses, importlib.util, pathlib
_p = pathlib.Path(__file__).resolve().parents[2] / "octabam-verbs" / "remix.py"
_s = importlib.util.spec_from_file_location("_vrb", _p); _m = importlib.util.module_from_spec(_s); _s.loader.exec_module(_m)
R = _m.REMIX
_mods = list(R.modules); _mods.insert(_mods.index("FRAME GUARD") + 1, "FRAME RECOVERY")
REMIX = dataclasses.replace(R, name="vrb-frrec", modules=tuple(_mods), evidence=())
