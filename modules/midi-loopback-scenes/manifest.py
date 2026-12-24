"""MIDI LOOPBACK's MIDI Scenes bridge: scene CCs follow each track's DEST.

A local fork of radiohagen's MIDI Loopback / MIDI Scenes bridge
(https://github.com/radiohagen/octatrack-modules, modules/midi-loopback-scenes at
0ebe11e7f19fd6c48bf0109544d5da84326db86d, MIT; NOTICE beside this file).

The bridge links against octabam's modules/midi-scenes/scenes.s, so the pin is
that file's hash. Changing scenes.s refuses the build until these producer
boundaries are re-audited:

- scn_pbi and scn_pp (the Part the mix plays) are at scn_state+288 and +292;
- the one `jsr MIDI_TX` (0x40010bc8) of the sequencer CC loop lies in
  scn_ccnote..scn_clear;
- the one `jsr CC_TX` (0x4009eec8) of the mixer lies in
  scn_morph..scn_invalidate (MIDI LOOPBACK's HAVE_SCENES_BRIDGE path).

tools/verify/verify_midi_loopback_scenes.py checks all three in the linked
runtime, then runs both producers for every track and route.
"""
import hashlib
from pathlib import Path
from remix.schema import Category, Detour, Gate, Kind, Linked, Module, Override, Proof

HERE = Path(__file__).resolve().parent
SCENES = HERE.parent / 'midi-scenes/scenes.s'
SCENES_SHA256 = '3fa73d32f4efb08d2bf3fcb35b5bf8777e5ac35524787ec45825c1585d64e1f5'


def boundaries(_modules, remix=None):
    if hashlib.sha256(SCENES.read_bytes()).hexdigest() != SCENES_SHA256:
        raise SystemExit('MIDI LOOPBACK SCENES: modules/midi-scenes/scenes.s changed; re-audit the '
                         'producer boundaries in modules/midi-loopback-scenes/manifest.py and re-pin')
    return ''


MODULE = Module(
    name='midi-loopback-scenes', key='MIDI LOOPBACK SCENES', kind=Kind.CF_PATCH,
    category=Category.MIDI_USB, author='radiohagen',
    author_url='https://github.com/radiohagen/octatrack-modules',
    doc='Compose MIDI Loopback destinations with MIDI Scenes CC output and USB MIDI.',
    proof=Proof.CHECK,
    proof_note='Producer and routing checks under the port; hardware testing outstanding',
    requires=('MIDI LOOPBACK', 'MIDI SCENES', 'USB'),
    linked=(Linked('loopbackscenes', str(HERE / 'bridge.s'), dram=True, include=boundaries),),
    detours=(Detour(0x40010bc8, bytes.fromhex('4fefffec48d7043c'),
                    'loopbackscenes', 'lb_scenes_send',
                    'Scenes CC loop routes before the unchanged USB/DIN sender', pad_to=8),),
    overrides=(Override(0x40010bc8, 'USB'),),
    # The bridge is meaningless without both; with both it is mandatory.
    joins=('MIDI LOOPBACK', 'MIDI SCENES'),
    gates=(Gate('tools/verify/verify_midi_loopback_scenes.py', venv=True, stage='image'),),
)
