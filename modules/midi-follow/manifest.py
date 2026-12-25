"""radiohagen's MIDI FOLLOW, built from the pinned upstream source, bound to octabam's own MIDI modules.

FOLLOW asks one optional pitch provider (a Harmony) and one scale reader
through build-time bindings (upstream/integration/pitch_response.py and
scale_provider.py). Upstream's bindings name radiohagen's MIDI HARMONY and
MIDI SCALES; octabam's main remixes carry octabam's own SCALES, with its HARM
switch, instead, so this wrapper binds FOLLOW's macros to two small units of
octabam's (pitch_bridge.s, scale_bridge.s) and links upstream's own
scale_math.s beside them. No upstream file is changed.
"""
from dataclasses import replace
from pathlib import Path
import runpy
from remix.schema import Gate, Linked

HERE = Path(__file__).resolve().parent
UP = HERE / 'upstream'
_up = runpy.run_path(str(UP / 'modules/midi-follow/manifest.py'), run_name='remix_manifest_midi_follow')
UPSTREAM = _up['MODULE']

SCALES = 'SCALES'               # octabam's (modules/scales): scale_bridge.s reads it, pitch_bridge.s its HARM
ROUTING = ('MIDI ROUTING', 'MIDI LOOPBACK')     # lb_track_send under either name


def _macros(kind, entries):
    out = []
    for callback, symbol in entries:
        out += [f'.macro {kind}_{callback}', f'    jsr {symbol}', '.endm']
    return out


def _ours(modules):
    """True when the remix carries octabam's MIDI modules, not radiohagen's."""
    return SCALES in modules and 'MIDI SCALES' not in modules


def _theirs(modules):
    """The set upstream sees: with radiohagen's MIDI SCALES selected, octabam's SCALES is
    not FOLLOW's provider, and upstream refuses SCALES by name. The ledger and the remixer
    try selections holding both; the two modules' own claims decide whether they fit."""
    return frozenset(modules) - {SCALES}


def include(modules, remix=None):
    if not _ours(modules):
        text = _up['pitch_inc'](_theirs(modules), remix)
        if 'HAVE_LOOPBACK' not in text and any(k in modules for k in ROUTING):
            text += '.set HAVE_LOOPBACK,1\n'
        return text
    out = ['.set SCALE_OWNS_KEY_UI,1']
    out += _macros('scale', (('read', 'scf_read'), ('quant', 'msp_quant'), ('legacy', 'msp_legacy')))
    if SCALES in modules:
        out.append('.set HAVE_PITCH_RESPONSE,1')
        out += _macros('pitch', ((c, f'hmf_{c}') for c in
                                 ('capture', 'prepare', 'owned', 'quant', 'target', 'shift')))
    if any(k in modules for k in ROUTING):
        out.append('.set HAVE_LOOPBACK,1')
    return '\n'.join(out) + '\n'


_LINKED = tuple(replace(u, include=include) if u.include is not None else u for u in UPSTREAM.linked)
_OWN = {u.label for u in _LINKED if u.include is include}


def _narrow(unit):
    """An upstream unit whose include reads the selection sees the set upstream sees."""
    if unit.label in _OWN:
        return replace(unit, include=include)
    if unit.include is None:
        return unit
    up = unit.include
    return replace(unit, include=lambda modules, remix=None: up(_theirs(modules), remix))


def select(modules):
    if not _ours(modules):
        picked = _up['select'](_theirs(modules))
        return {**picked, 'linked': tuple(_narrow(u) for u in picked.get('linked', UPSTREAM.linked))}
    # SCALES owns the KEY field (its formatter and encoder), so upstream's two
    # KEY detours stay out; a follower's KEY shows its own setting.
    linked = _LINKED + (Linked('followscales', str(HERE / 'scale_bridge.s'), dram=True),
                        Linked('followscalemath', str(UP / 'integration/scale_math.s'), dram=True),
                        Linked('followharmony', str(HERE / 'pitch_bridge.s'), dram=True))
    return {'linked': linked}


MODULE = replace(UPSTREAM, select=select, linked=_LINKED, proof_note=(
    "linked routing/register/response and eight-track stress checks; "
    "GRAV instruction/lifecycle and full-firmware captures (30 Oct 2026); "
    "MKII USB MIDI MFOL30U/FB (30 Oct 2026): seven four-note GRAV LIVE followers, "
    "10 min direct and 10 min chained, 5 min with eight audio tracks, STOP releases; "
    "MKII MFOL29U/FA Part save/reload and power-cycle (29 Oct 2026); "
    "MKI, DIN output/timing and maximum load not tested"
), gates=tuple(g for g in UPSTREAM.gates if (HERE.parents[1] / g.script).exists()) + (
    Gate('tools/verify/verify_midi_follow_cpu.py', stage='image', venv=True),
    Gate('tools/verify/verify_midi_follow_harm.py', stage='image', venv=True),
))
