#!/usr/bin/env python3
"""Capture manual screens through the emulator's actual panel UART.

Uses the existing MenuPort/PanelLink capture tooling. Builds are isolated
in this worktree; project changes are confined to out/manual-captures/.
    python3 tools/site/capture_manual.py core features inserts bus extras
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
import toolpath  # noqa: E402,F401
from stems_panel import MenuPort  # noqa: E402
from panel_server import setup_window_open, popup_geometry  # noqa: E402
import ot_project as otp  # noqa: E402
from remix import registry  # noqa: E402

OUT=ROOT/'out/manual-captures'
IMG=ROOT/'docs/site/img'
RECORDS=ROOT/'docs/site/screenshots.json'

# Shown as an MKII's panel lights them, white on black; the others as the manual prints them, black on white.
AS_LIT={'chords','machine-arp','kits','lazy-chop','lock-edit','trackpatterns','apply-scene'}


def shot(p, module, name, caption, remix):
    path=IMG/module/(name+'.png')
    path.parent.mkdir(parents=True,exist_ok=True)
    lit,off=(255,0) if module in AS_LIT else (0,255)
    path.write_bytes(p.link.render_png(scale=4,dark=lit,light=off))
    records=json.loads(RECORDS.read_text()) if RECORDS.exists() else {}
    records.setdefault(module,{})[name]={'image':f'{module}/{name}.png','caption':caption,
        'remix':remix,'source':'emulator panel UART',
        'firmware_sha256':hashlib.sha256((OUT/remix/'image.bin').read_bytes()).hexdigest()}
    RECORDS.write_text(json.dumps(records,indent=2)+'\n')
    print(f'Captured {module}/{name}: {caption}',flush=True)


def press(p, name, n=1):
    for _ in range(n): p.press(name,settle=80)


def enc(p,n,delta):
    while delta:
        step=max(-7,min(7,delta))
        p.proc.command(f'knob {0x30+n:#x} {step}', 'ok')
        p.run(60)
        delta-=step


def menu(p,section,row):
    if popup_geometry(p.rt.uc) != (5, 0, 0xf6, 0x40):
        p.open_menu()
    press(p,'left')  # MAIN MENU retains its previous submenu focus.
    press(p,'up',5)
    press(p,'down',section)
    press(p,'right')
    press(p,'up',15)
    press(p,'down',row)
    press(p,'yes')


def close(p):
    press(p,'no')


def capture_core(p,r):
    # Concrete status messages and pages, beyond effects and BRAIN.
    p.chord('t1','no')
    shot(p,'rec-trig-mute','muted','Recorder trigs muted on track 1.',r)
    p.chord('t1','yes')
    p.chord('rec','play')
    shot(p,'quantize-live-rec-toggle','status','Quantize live recording status shown by REC + PLAY.',r)
    # Redraw the base screen to dismiss transient overlays.
    press(p,'mixer',2)
    menu(p,1,3)
    shot(p,'mute-modes','personalize','MUTE MODE in the PERSONALIZE settings.',r)
    close(p)
    menu(p,2,2)
    press(p,'down',5)
    shot(p,'quantizer','settings','SCALE, ROOT, and GLIDE in sequencer settings.',r)
    close(p)
    # Recorder length extension (RLEN is encoder C).
    p.chord('func','recab')
    enc(p,2,127)
    close(p)
    p.chord('func','recab')
    shot(p,'rlen-plen','setup','RLEN set to PLEN in RECORDING SETUP 1.',r)
    close(p)
    press(p,'midi');press(p,'pg_playback')
    p.key('scene_a',True);p.run(200)
    shot(p,'midi-scenes','lock','MIDI track NOTE page while scene A is held.',r)
    p.key('scene_a',False);p.run(100)
    press(p,'midi')
    press(p,'pg_fx2')
    if not setup_window_open(p.rt.uc):
        p.chord('func','pg_fx2')
    p.key('scene_a',True);p.run(200)
    shot(p,'scenes-p2','lock','FX2 setup page with scene A held.',r)
    p.key('scene_a',False);p.run(100)
    close(p)
    press(p,'rec');p.key('trig1',True);p.run(100)
    press(p,'pg_fx2')
    if not setup_window_open(p.rt.uc):
        p.chord('func','pg_fx2')
    shot(p,'plocks-p2','lock','FX2 setup page with trig 1 held for parameter locking.',r)
    p.key('trig1',False);p.run(100)
    close(p);press(p,'rec')
    p.key('pattern',True);p.run(100);press(p,'yes')
    shot(p,'direct-jump-kyoti','status','DIRECT JUMP toggled with PTN + YES.',r)
    p.key('pattern',False);p.run(100)
    p.chord('pattern','t1')
    shot(p,'reload-from-project','status','Track 1 sequence reload from the saved project.',r)


def clyps_names(fixture):
    """Bank A's sequence names, as CLYPS saves them with the project: clyps01.work, "CLYP", version 1, 256 names
    of 10 bytes (9 characters and a NUL) at pattern * 16 + track (MIDI tracks 8-15). Each track's slots read like
    a clip list: its part with a song section, two slots borrowed from another part (4 and 9). Slots 13, 15 and 16
    stay unnamed and show their summaries; T1's pattern 13 is emptied so its slot shows ---."""
    parts=('BASS','KEYS','HH','GUIT','KICK','SNAR','PERC','PADS')
    sections={0:'INTR',1:'VERS',2:'PRE',3:'CHOR',4:'VRS2',5:'PRE2',6:'CHR2',7:'BRIG',8:'BRK',9:'BILD',10:'DROP',
              11:'CHR3',13:'OUTR'}
    borrowed={3:1,8:3}          # pattern: how many tracks along the borrowed part is
    names=bytearray(256*10)
    for pat,sec in sections.items():
        for trk in range(8):
            part=parts[(trk+borrowed.get(pat,0))%8]
            at=(pat*16+trk)*10
            names[at:at+9]=f'{part} {sec}'.encode().ljust(9,b'\0')
    data=b'CLYP'+(1).to_bytes(2,'big')+(256).to_bytes(2,'big')+bytes(names)
    for ext in ('work','strd'):
        (fixture/f'clyps01.{ext}').write_bytes(data)

    def empty(data):
        at=otp.trac_off(12,0)
        data[at:at+otp.NMASKS*8]=bytes(otp.NMASKS*8)          # trigs, trigless trigs, recorder trigs
        data[at+0x59:at+0x59+64*32]=b'\xff'*(64*32)           # locks: 64 steps x 32, 0xff = none
    otp._bank_write(fixture,1,empty,guard=False)


def capture_clyps(p,r):
    p.run(8000)                 # a project with samples is still loading when settle() answers SET DATE/TIME
    press(p,'no')               # ... so answer it again once the load is done
    p.run(500)
    press(p,'t1')
    p.chord('pattern','bank')   # [PTN] + [BANK]: CLYPS opens on the active track, its arrows on the playing pattern
    p.run(300)
    press(p,'down',3)           # aim three slots below, at a slot with no box
    shot(p,'clyps','view',"CLYPS on T1, the bass track. The playing pattern (5) is highlighted and the arrows aim at slot 8. Each slot shows its sequence's name, here mostly bass parts by song section with two borrowed from other parts (4 and 9), or a summary where it has none: 15 and 16 have trigs on 5 steps, and 13 is empty (---).",r)
    press(p,'trig2');p.run(300)  # stopped, a load lands at once
    shot(p,'clyps','load',"Slot 2 loaded onto T1 with its trig: the playing pattern's slot now plays BASS VERS (x: changed from its original), the box marks where it came from, and the arrows stay on slot 8.",r)
    # Temp saves on pattern 7: the reload's toast covers rows 2-5, and row 7 stays in sight beside it.
    p.key('pattern',True);p.run(60);press(p,'trig7');p.key('pattern',False);p.run(300)   # [PTN] + trig: to pattern 7
    press(p,'trig15');p.run(300)                                               # A15, a sequence with no name
    p.key('t1',True);p.run(60);press(p,'yes');p.key('t1',False);p.run(500)    # TRACK + [YES]: temp save
    press(p,'trig12');p.run(300)                                               # another load ...
    p.key('t1',True);p.run(60);press(p,'no');p.run(200)                       # ... TRACK + [NO]: the temp save back
    shot(p,'clyps','temp',"On pattern 7, TRACK + YES saved T1 while it played A15's sequence, which has no name. After another load, TRACK + NO held put that temp save back: the header reads T1 LOAD: TEMP TRK, the message T1 TEMP RELOADED, and the playing pattern's slot TEMP TRK.",r)
    p.key('t1',False);p.run(500)
    p.key('func',True);p.run(60);p.key('pattern',True);p.run(60);press(p,'yes')   # [FUNC] + [PTN] + [YES]: pattern 7
    p.key('pattern',False);p.run(60);p.key('func',False);p.run(2500)              # ... back as originally loaded
    p.key('pattern',True);p.run(60);press(p,'trig5');p.key('pattern',False);p.run(300)   # back to pattern 5
    p.key('func',True);p.run(60);p.key('pattern',True);p.run(200)
    shot(p,'clyps','pattern',"FUNC + PTN held: the header reads PTN LOAD: ORIGINAL. A trig puts that pattern back as originally loaded and changes to it, and YES puts the pattern you're on back in place.",r)
    p.key('pattern',False);p.run(60);p.key('func',False);p.run(300)
    p.key('cue',True);p.run(60)
    for t in ('t1','t2','t3','t4'):
        press(p,t)
    p.key('cue',False);p.run(300)
    press(p,'down',5)
    shot(p,'clyps','multi',"A Multi of T1 to T4, on T4 (the guitar track): T4's tab is filled and T1 to T3 are outlined, the header reads MULTI LOAD, and T4's arrows aim at slot 10.",r)
    press(p,'no');press(p,'no')


def capture_plocks(p,r):
    """PLATE REV slot A: a held lock and the normal Part value on release."""
    press(p,'t1');p.press('pg_fx2',hold=180,settle=180)
    if not setup_window_open(p.rt.uc):
        p.press('pg_fx2',hold=30,settle=30)
        p.press('pg_fx2',hold=180,settle=180)
    assert setup_window_open(p.rt.uc), 'PLOCKS capture did not reach FX2 SETUP'
    # Establish a visible Part value through the encoder, regardless of defaults.
    enc(p,0,-127);enc(p,0,20)
    press(p,'rec');press(p,'trig1')
    p.key('trig1',True);p.run(180);enc(p,0,30)
    shot(p,'plocks-p2','lock','Trig 1 held: GVOL is locked to 50 with the value area highlighted.',r)
    p.key('trig1',False);p.run(350)
    shot(p,'plocks-p2','released','Trig released: GVOL shows the Part value 20; the step keeps its lock.',r)


def capture_morph(p,r):
    p.key('t1',True);p.run(60);p.press('up',settle=120)
    shot(p,'morph','window','T1 + UP: the MORPH window, T1 armed; STEPS, x and MODE on A, B and C; RET, CURV and END on D, E and F.',r)
    enc(p,0,-8);enc(p,1,-6);p.run(120)
    shot(p,'morph','settings','STEPS 8 and x 2: a cycle of 16 steps.',r)
    p.key('t1',False);p.run(300)


def _cc(p,ch,cc,v):
    p.proc.command(f'midi {0xb0+ch:02x} {cc:02x} {v:02x}','ok')


def _pedal(p,ch,cc=0x5a):
    _cc(p,ch,cc,0x7f);p.run(60);_cc(p,ch,cc,0)


def capture_free_loop(p,r):
    # The project is modules/free-loop/make_template.py's (prepare): T1 / T3 FREE, T2 / T4 GRID,
    # UNDO buffers R5-R8, POPUP ON on T1-T4. T1's pedals are CC 90 / 92 on channel 1, T2's on 2.
    p.key('t1',True);p.run(60);p.press('up',settle=120);p.key('t1',False);p.run(60)
    shot(p,'free-loop','window','T1 + UP: the FREE LOOP window for T1, ROLE FREE, 4/4, BARS AUTO, 70-160 BPM.',r)
    press(p,'down',6)
    shot(p,'free-loop','window-pattern','The window scrolled to ENTRY and PLAY: how T1 enters the pattern in the header (A01).',r)
    press(p,'down',4)
    shot(p,'free-loop','window-undo','The last rows: UNDO buffer R5, UNDO TO LAST, MUTE NOW, POPUP ON.',r)
    p.press('no',settle=200)
    # T2: POPUP OFF, so its marks show on the main screen.
    p.key('t2',True);p.run(60);p.press('up',settle=120);p.key('t2',False);p.run(60)
    press(p,'down',10);press(p,'left');p.press('no',settle=200)
    _pedal(p,0);p.run(3000)
    shot(p,'free-loop','popup','CC 90 on channel 1, 3 s into the free take: T1\'s REC popup, FIRST LOOP.',r)
    p.run(1000);_pedal(p,0);p.run(1500)
    _pedal(p,0);p.run(1500)
    shot(p,'free-loop','armed','CC 90 again, the loop playing: T1 ARMED, waiting for its loop start.',r)
    p.run(2700)
    shot(p,'free-loop','overdub','The overdub pass: OVERDUB, the bar and the pass\'s progress.',r)
    _pedal(p,0);p.run(1200)
    shot(p,'free-loop','finishing','CC 90 during the pass: FINISHING, the pass ends at the loop\'s end.',r)
    p.run(2000);_pedal(p,0,0x5c);p.run(400)
    shot(p,'free-loop','undo','CC 92: UNDO, the last pass taken back from the next loop start.',r)
    p.press('t1',settle=200);p.run(1300)     # T1 selected: T2's tab drawn plain, its mark readable
    def mark():                              # T2's mark, left of its icon: x 0-2, y 26-28
        rows=p.link.lcd_rows();return rows[27][0],rows[27][1]
    _pedal(p,1)
    for _ in range(40):                      # the ring blinks at 2 Hz: catch it lit (hollow)
        p.run(25)
        if mark()==(True,False):break
    shot(p,'free-loop','marks-armed','CC 90 on channel 2: T2 armed (POPUP OFF), a ring blinking left of its icon.',r)
    for _ in range(200):                     # the pass starts at T2's loop start: the dot
        p.run(25)
        if mark()==(True,True):break
    p.run(300)
    shot(p,'free-loop','marks-overdub','T2 overdubbing: a dot left of its icon.',r)


def capture_drummer(p,r):
    # The project is modules/drummer/manual_fixture.py's: T1 FLEX on a sliced synthetic loop.
    p.press('t1',settle=300)
    p.chord('func','pg_playback',settle=400)
    press(p,'down',6)
    shot(p,'drummer','machines','FUNC + SRC on T1: the machine list, DRUMMER the last row.',r)
    p.press('yes',settle=1500)
    shot(p,'drummer','config','DRUMMER chosen: its CONFIG knobs STYL VEL ALT SWNG HUMN VAR.',r)
    p.press('no',settle=1500)
    shot(p,'drummer','ask','DRUMMER asks to make a kit from the slices (AUTO).',r)
    p.press('yes',settle=600)
    shot(p,'drummer','auto','AUTO done: the toast says how many slices were sorted.',r)
    p.run(3000)                    # the toast gone: the track is on its LIVE page already
    shot(p,'drummer','live','The LIVE page: SEED DENS CPLX ORN BRK GHST.',r)
    p.press('pg_playback',settle=600)
    shot(p,'drummer','balance','SRC again: KIT BALANCE, the mix of the drums.',r)
    p.press('pg_playback',settle=600)
    shot(p,'drummer','next','SRC a third time: NEXT, the orders, nothing armed, the sequencer stopped.',r)
    enc(p,1,1);enc(p,2,3);enc(p,3,1);p.run(400)
    shot(p,'drummer','next-ready','NEXT: STOP, FILL+CR, a TRIP fill set, each marked * while it waits for WHEN.',r)
    p.press('play',settle=2600)
    shot(p,'drummer','next-playing','PLAY: the phrase fills up to the playhead, bar 2 of 4.',r)
    enc(p,0,4);enc(p,0,4);enc(p,0,4);p.run(800)   # WHEN: four detents a value, PHRASE
    shot(p,'drummer','next-armed','A WHEN on PHRASE, the knob at rest: the order armed, ^ where it fires, the beats to go.',r)
    p.run(3800)
    shot(p,'drummer','next-close','The last beat before the phrase: the armed values blink.',r)
    p.run(1500)
    shot(p,'drummer','next-stopped','Done: the drummer stopped, WHEN back to --, B now reads RESUME.',r)
    p.press('stop',settle=300);p.press('stop',settle=300)
    p.press('pg_playback',settle=600)
    p.key('trig1',True);p.run(200);p.press('bank',settle=200);p.key('trig1',False);p.run(800)
    shot(p,'drummer','kit-zones','Trig 1 held + BANK: the KIT window, page 1 (zone, role).',r)
    p.press('right',settle=600)
    shot(p,'drummer','kit-align','KIT window page 2: ALIGN, GAIN, SCENE, DOSE.',r)
    p.press('right',settle=600)
    shot(p,'drummer','kit-track','KIT window page 3: the track\'s settings.',r)
    enc(p,5,1);p.run(600)
    shot(p,'drummer','redrum','Page 3, F turned once: REDRUM AUTO, the loop read as 1 bar of 16 slices.',r)
    p.press('right',settle=600)
    shot(p,'drummer','kit-fills','KIT window page 4: FILLS, the fills\' vocabulary (all AUTO).',r)
    enc(p,0,2);enc(p,3,1);enc(p,5,2);p.run(600)
    shot(p,'drummer','kit-fills-set','FILLS: RUDI, its first sticking, 6LET triplets (boxed: set by hand).',r)
    p.press('no',settle=600)


def capture_seq(p,r):
    p.chord('t1','page')
    enc(p,3,-127);p.run(400)  # select PTCH regardless of the saved destination
    shot(p,'seq','panel','SEQ Rhythm on an audio track.',r)
    p.press('right',settle=400)
    shot(p,'seq','tonal','SEQ Harmony on an audio track.',r)
    p.press('left',settle=400)
    p.chord('func','bank')
    shot(p,'seq','clear','SEQ clear menu.',r)
    p.press('no',settle=400)
    close(p)
    p.press('midi',settle=300)
    p.chord('t1','page')
    p.press('right',settle=400)
    shot(p,'seq','midi-tonal','SEQ Harmony on a MIDI track.',r)
    close(p)
    p.press('midi',settle=300)


def capture_features(p,r):
    capture_seq(p,r)
    p.chord('func','recab');enc(p,3,12);close(p)
    p.chord('func','recab')
    shot(p,'rec-threshold','trigger','TRIG set to THR in RECORDING SETUP 1.',r)
    close(p);p.chord('func','reccd')
    shot(p,'rec-threshold','level','Threshold LEV and live IN meter in RECORDING SETUP 2.',r)
    close(p)
    p.chord('up','rec')
    shot(p,'stems','recorder','The STEM REC recording window.',r)
    close(p)
    # Existing name-editor gate's measured path through PROJECT > CHANGE.
    p.open_menu();press(p,'left');press(p,'up',5);press(p,'yes',2);p.run(3000);press(p,'up');press(p,'yes');p.run(3000)
    p.chord('func','cue')
    shot(p,'rnd-name','name','Random project name after FUNC + CUE.',r)


def capture_buffer_saver(p,r):
    # TRIG to HOLD in RECORDING SETUP 1 (two steps of encoder D), a one-second
    # take on track 1 (TRACK 1 + REC AB held), then FUNC + PROJ: the module asks
    # before stock's SAVE runs.
    p.chord('func','recab');enc(p,3,8);close(p)
    p.key('t1',True);p.run(60);p.key('recab',True);p.run(1000)
    p.key('recab',False);p.run(60);p.key('t1',False);p.run(3000)
    p.chord('func','proj');p.run(3000)
    shot(p,'buffer-saver','ask','After a take, SAVE PROJECT asks SAVE SAMPLES? first.',r)
    close(p)


def capture_fx(p,r,assignments):
    for track,slot,key in assignments:
        m=registry.modules()[key]
        press(p,f't{track}')
        press(p,'pg_'+slot)
        p.chord('func','pg_'+slot)
        shot(p,m.name,'setup',f'{key}: effect selection and setup parameters.',r)
        close(p)
        shot(p,m.name,'main',f'{key}: main parameter page.',r)


def capture_void(p, r, assignments):
    capture_fx(p, r, assignments)
    records = json.loads(RECORDS.read_text()) if RECORDS.exists() else {}
    if "void" in records:
        records["void"].setdefault("setup", {})["caption"] = (
            "VOID SETUP: MODE, ATK, WID, SRC (LFO, TRCK, AB, CD), and EXT.")
        records["void"].setdefault("main", {})["caption"] = (
            "VOID page 1: BAL, RATE or REL, COLR, HPF, DRV, and FDBK.")
        RECORDS.write_text(json.dumps(records, indent=2) + "\n")


FX_CAPTIONS = {
    'mushrm': ('MU-SHRM in FX1 SETUP: MORF, KEY, SPD, DRIV, ASYM, DIRT.',
               'MU-SHRM page 1: BASE, SENS, DPTH, RES1, RES2, HARM.'),
    'atomizer': ('ATOMIZER in FX2 SETUP: DDEN, TONE, FBMD, SPRD, SYNC, RSPD.',
                 'ATOMIZER page 1: CHOP, DLY, DENS, FDBK, FREZ, MIX.'),
}


def capture_fx_named(p, r, assignments):
    """capture_fx, then the knob names in the captions (FX_CAPTIONS)."""
    capture_fx(p, r, assignments)
    records = json.loads(RECORDS.read_text())
    for track, slot, key in assignments:
        name = registry.modules()[key].name
        setup, main = FX_CAPTIONS[name]
        records[name]['setup']['caption'] = setup
        records[name]['main']['caption'] = main
    RECORDS.write_text(json.dumps(records, indent=2) + "\n")


def capture_bus(p,r):
    capture_fx(p,r,[(2,'fx2','SEND')])
    p.open_menu();press(p,'up',5);press(p,'down',4);press(p,'right');press(p,'down',3);press(p,'yes')
    shot(p,'load-meter','load','BRAIN performance: load display.',r)
    press(p,'right',2)
    shot(p,'load-meter','dsp','BRAIN performance: DSP display.',r)
    press(p,'right')
    shot(p,'memory','memory','BRAIN performance: sample and recorder memory.',r)
    press(p,'right',3)
    shot(p,'usb','performance','BRAIN performance: USB counters.',r)


def capture_usb(p,r):
    # PROJ > BRAIN > SETTINGS. The cursor skips the group headings: APPLY DFLTS, EVENT LOG, MIDI LOG (BRAIN),
    # LIVE CHOP, ZERO SNAP (LAZY CHOP), ENABLED (PATTERN MUTE), MIDI = SRC3 (SRC3 KEY), then the USB group
    # (CUE, IN, MAIN, MASTER, MIDI, TRACKS). YES changes the selected value.
    p.open_menu();press(p,'up',5);press(p,'down',4);press(p,'right');press(p,'down',2);press(p,'yes')
    press(p,'down',3)
    shot(p,'pattern-mute','setting','BRAIN > SETTINGS: PATTERN MUTE > ENABLED, off by default. Turn it on to use pattern mutes.',r)
    press(p,'down',4)
    shot(p,'usb','settings','BRAIN > SETTINGS, the USB group: CUE, IN and MAIN. A change to a value that takes effect at the next boot shows a popup when SETTINGS is left.',r)
    press(p,'down',3)
    shot(p,'usb','settings-end','The end of the USB group: TRACKS.',r)
    press(p,'yes');press(p,'no')
    shot(p,'usb','reboot-popup','Leaving SETTINGS after TRACKS was changed: the popup says to reboot.',r)


def capture_analog(p,r):
    press(p,'t1')
    p.chord('func','pg_playback')
    press(p,'down',6)
    press(p,'yes')
    close(p)
    press(p,'pg_playback')
    shot(p,'analog-bassdrum','source','Analog BD source controls.',r)
    p.chord('func','pg_playback')
    shot(p,'analog-bassdrum','setup','Analog BD source setup.',r)


def capture_blackpyramids(p,r):
    # BLKPYRAMD is the sixth row of the machine list (STATIC + 5).
    press(p,'t1')
    p.chord('func','pg_playback')
    press(p,'down',5)
    press(p,'yes')
    close(p)
    press(p,'pg_playback')
    shot(p,'blackpyramids-303','source','BLKPYRAMD source controls: PTCH, CUT, RES, ENV, DEC, ACC.',r)
    p.chord('func','pg_playback')
    shot(p,'blackpyramids-303','setup','SRC SETUP with BLKPYRAMD: WAVE, TUNE, SLID, GATE, VOL.',r)


def capture_octa303(p,r):
    # OCTA-303 is the sixth row of the machine list (STATIC + 5), as BLKPYRAMD.
    press(p,'t1')
    p.chord('func','pg_playback')
    press(p,'down',5)
    press(p,'yes')
    close(p)
    press(p,'pg_playback')
    shot(p,'octa303','source','OCTA-303 source controls: TUNE, CUT, RES, ENV, DEC, ACC.',r)
    p.chord('func','pg_playback')
    shot(p,'octa303','setup','SRC SETUP with OCTA-303: WAVE, GATE, FINE, SLID, DRIV, ACCV.',r)


def capture_sawww(p,r):
    # SAWWW is the sixth row of the machine list (STATIC + 5), as OCTA-303 in its own test remix.
    press(p,'t1')
    p.chord('func','pg_playback')
    press(p,'down',5)
    press(p,'yes')
    close(p)
    press(p,'pg_playback')
    shot(p,'sawww','source','SAWWW PLAYBACK: TUNE, DETN, MIX, CHRD, FILT, SPRD.',r)
    p.chord('func','pg_playback')
    shot(p,'sawww','setup','SRC SETUP with SAWWW: GLID, OCT, VIB, VSPD, PENV, FTYP.',r)


def capture_delay_pingpong(p,r):
    # T2's FX2 is DELAY PINGPONG with X at -32 (stored 96, prepare): a value stock's OFF/ON switch cannot show.
    press(p,'t2')
    press(p,'pg_fx2')
    p.chord('func','pg_fx2')
    shot(p,'delay-pingpong','setup','FX2 SETUP with DELAY PINGPONG, X at −32: X, TAPE, DIR, SYNC, LOCK, PASS.',r)
    close(p)


def capture_cxosc(p,r):
    # Sixth machine-list row → CX OSC. PLAYBACK: PTCH RATO INDX FINE FOLD MIX.
    # FUNC+PLAYBACK SETUP: CAR MOD DEC SYMM FDBK PWM.
    press(p,'t1')
    p.chord('func','pg_playback')
    press(p,'down',5)
    press(p,'yes')
    close(p)
    press(p,'pg_playback')
    enc(p,2,48)   # INDX 0 → ~48: sideband icon readable
    enc(p,4,64)   # FOLD 0 → ~64: folder zig-zags
    enc(p,5,40)   # MIX mid: dial off the left stop
    shot(p,'cxosc','source','CX OSC PLAYBACK: PTCH RATO INDX FINE FOLD MIX.',r)
    p.chord('func','pg_playback')
    enc(p,0,40)   # CAR off sine
    enc(p,1,40)   # MOD off sine
    enc(p,2,-40)  # DEC off HOLD so the fall shows
    enc(p,3,20)   # SYMM off 64 (skew)
    enc(p,4,24)   # FDBK above 0 so the loop OR shows
    enc(p,5,0)    # PWM stays mid (~64)
    shot(p,'cxosc','setup','SRC SETUP with CX OSC: CAR MOD DEC SYMM FDBK PWM.',r)


def capture_synth(p,r):
    press(p,'t1');press(p,'pg_playback')
    shot(p,'synth','source','FM synth source page on a FLEX track assigned FMSYNTH.WAV.',r)
    press(p,'pg_lfo')
    shot(p,'synth','voices','Synth voice and chord controls on the LFO page.',r)
    menu(p,2,2)
    enc(p,6,-127)
    while p.peek(0x8000004e,1) != b'\x01':
        current=p.peek(0x8000004e,1)[0]
        enc(p,6,-1 if current > 1 else 1)
    shot(p,'direct-jump','settings','CHAIN AFTER set to DIRECT in sequencer settings.',r)


def capture_granular(p,r):
    press(p,'t1')
    if setup_window_open(p.rt.uc):
        close(p)
    press(p,'pg_playback')
    shot(p,'granular','source','GRANULAR PLAYBACK on a FLEX track assigned GRAN_PAD.WAV: PTCH, SCAN, SIZE, SPEED, DENS, SCAT.',r)


def capture_varispeed(p,r):
    # Track 1 to FLEX (the machine list on SRC SETUP), TSTR to VARI: a 5-position
    # select, so a long turn of encoder E lands on the last position.
    press(p,'t1')
    p.chord('func','pg_playback')
    press(p,'down')
    press(p,'yes')
    enc(p,4,40)
    shot(p,'varispeed','setup','SRC SETUP on a FLEX track: TSTR set to VARI.',r)
    close(p)
    press(p,'pg_playback')
    enc(p,0,3)  # one detent a ratio: 1/1 -> 5/4 -> 4/3 -> 3/2
    shot(p,'varispeed','quan','The SRC page of a VARI track: PTCH is QUAN, here 3/2.',r)


def capture_lfo_waves(p,r):
    # T1's LFO SETUP: WAVE (encoder B) stepped to three of the new values, one detent at a time
    # (a long turn accelerates; a value takes about four), reading WAVE back from T1's live lane
    # (LFO 1: 0x80000810 + 0x29).
    press(p,'t1')
    p.chord('func','pg_lfo')

    def wave(value):
        for _ in range(256):
            now=p.peek(0x80000839,1)[0]
            if now==value: return
            enc(p,1,1 if now<value else -1)
        raise SystemExit(f'lfo-waves capture: WAVE stays at {now}, not {value}')
    for value,name,caption in ((19,'sin','LFO SETUP with WAVE at SIN, the first value after T8.'),
                               (20,'srnd','LFO SETUP with WAVE at SRND, the random that glides.'),
                               (23,'usin','LFO SETUP with WAVE at +SIN, a sine above the knob only.'),
                               (30,'nrnd','LFO SETUP with WAVE at -RND, the last value.')):
        wave(value)
        shot(p,'lfo-waves',name,caption,r)

def capture_howto(p,r):
    """The how-to pages' own screens, on the drum loop: LAZY CHOP, LOCK EDIT, KITS, TRACK PATTERNS, APPLY SCENE."""
    p.run(4000);press(p,'no');p.run(300)          # the project's sample is still loading when settle() ends
    press(p,'t1');press(p,'pg_playback')
    p.chord('t1','bank');p.press('pg_amp',settle=400);p.chord('func','bank',settle=400)
    shot(p,'lazy-chop','menu','LAZY CHOP at the top of the SLICE menu in the audio editor.',r)
    p.press('yes',settle=1500);enc(p,5,-60)       # F zooms out: the whole loop
    for t in range(1,17):                         # one slice a 16th note at 120 BPM
        p.press(f'trig{t}',hold=40,settle=85)
    p.press('yes',settle=2600)
    shot(p,'lazy-chop','tempo','The tempo LAZY CHOP works out from the cuts, with the other likely one in brackets.',r)
    p.press('pg_amp',settle=600)
    shot(p,'lazy-chop','slices','A drum loop after LAZY CHOP: each line is a cut.',r)
    p.press('no',settle=500)
    press(p,'rec');press(p,'trig5')
    p.key('trig5',True);p.run(60);enc(p,1,8);p.run(500);p.press('bank',settle=600)
    shot(p,'lock-edit','slice','Trig 5 held and BANK pressed: the editor opens on the slice that step plays.',r)
    p.key('trig5',False);p.run(100);p.press('no',settle=400);press(p,'rec')
    p.key('pattern',True);p.run(60);p.key('func',True);p.run(60);p.press('right',settle=700)
    shot(p,'kits','copied','PTN + FUNC + RIGHT: the pattern and its Kit are copied, and the copy plays.',r)
    p.key('func',False);p.run(60);p.key('pattern',False);p.run(1500)
    p.key('t2',True);p.run(60);p.key('pattern',True);p.run(60);p.press('trig3',settle=200)
    shot(p,'trackpatterns','track','Track 2 plays pattern A03 while the other tracks carry on.',r)
    p.key('pattern',False);p.run(60);p.key('t2',False);p.run(1500)
    press(p,'t1')
    for scene,delta in (('scene_a',12),('scene_b',-12)):
        p.key(scene,True);p.run(60);enc(p,0,delta);p.key(scene,False);p.run(100)
    p.key('scene_a',True);p.run(60);p.key('scene_b',True);p.run(60);p.press('trig5',settle=300)
    shot(p,'apply-scene','blend','SCENE A + SCENE B + trig 5: the crossfader position is saved as scene 5.',r)
    p.key('scene_b',False);p.key('scene_a',False);p.run(1500)
    p.key('scene_a',True);p.run(60);p.press('yes',settle=300)
    shot(p,'apply-scene','commit','SCENE A + YES: scene A becomes the sound of the Kit.',r)
    p.key('scene_a',False);p.run(100)


def kit_scale(p):
    # FUNC + PART: EDIT KIT, the Kit's scale beside the list: A two detents (D), B two (DORIAN).
    p.chord('func','part');p.run(400)
    enc(p,0,4);enc(p,0,4);enc(p,1,4);enc(p,1,4)


def capture_machine_arp(p,r):
    # T1 OCTA-303, T2 WAVE with a CHRD of its own (prepare), T4 as the fixture has it (FLEX): AMP SETUP's list, a scale set first.
    kit_scale(p);press(p,'no');p.run(300)
    press(p,'t1');p.run(400);p.chord('func','pg_amp');p.run(200);press(p,'down')
    enc(p,0,4);enc(p,0,4);enc(p,2,4)
    shot(p,'machine-arp','chord',"AMP SETUP on an OCTA-303 track, the CHORD row: SHPE, STYL and BASS build the chord from the Kit's scale, SCAL says whether the track plays in it.",r)
    press(p,'down');enc(p,1,4);enc(p,2,4);enc(p,4,4)
    shot(p,'machine-arp','arp','The ARP row: TRAN, LTCH, MODE, SPD, RNGE and NLEN. Under the list, what the arp plays.',r)
    press(p,'up');press(p,'t2');p.run(400)
    shot(p,'machine-arp','chord-src',"The CHORD row on a WAVE track whose SRC page has a chord of its own: SRC and its name. SHPE turned takes over.",r)
    press(p,'t4');p.run(400);press(p,'down',2)
    shot(p,'machine-arp','scale','The SCALE row on a FLEX track: whether it plays in the Kit\'s scale.',r)


def capture_lfo_phase_smooth(p,r):
    # T1's LFO page, LFO again: PHS and SMT over the six knobs; then the same in MIDI mode.
    press(p,'t1');press(p,'pg_lfo');p.run(800);press(p,'pg_lfo')   # apart: two quick presses are LFO SETUP
    enc(p,0,32);enc(p,2,64);enc(p,3,64);enc(p,5,20)
    shot(p,'lfo-phase-smooth','page','LFO pressed again on the LFO page: PHS1-3 over SMT1-3. Here LFO 1 starts a quarter cycle on and glides (SMT 64), LFO 3 starts half a cycle on and glides briefly.',r)
    p.run(800);press(p,'pg_lfo')
    shot(p,'lfo-phase-smooth','stock','LFO a third time: the stock LFO page again.',r)


def capture_scales_harm(p,r):
    # MIDI T1's NOTE SETUP (FUNC + SRC): HARM (encoder F) turned ON, read back from the
    # window's staged value of slot F (0x460d5cb4 + 4 * 5) and pushed, which commits it to the
    # Part as stock commits CHAN, BANK and PROG; then the NOTE page with NOT2 turned
    # to +4 (encoder D), read back from bank 1 Part 1's page-1 record (0x400e21e0 + 0x8f162 + 3).
    press(p,'midi');press(p,'t1')
    p.chord('func','pg_playback')
    for _ in range(64):
        if p.peek(0x460d5cc8,4)[3]==1: break
        enc(p,5,1)
    else:
        raise SystemExit('scales capture: HARM does not reach ON')
    press_encoder(p,5)
    press(p,'pg_playback')
    for _ in range(64):
        if p.peek(0x40171345,1)[0]==68: break
        enc(p,3,1 if p.peek(0x40171345,1)[0]<68 else -1)
    else:
        raise SystemExit('scales capture: NOT2 does not reach +4')
    shot(p,'scales','harm-note','The NOTE page with HARM ON: NOTE 1:3, degree 1 in octave 3; NOT2 +4 plays the scale\'s third, E 3 on KEY OFF.',r)


def press_encoder(p, n):
    # Encoder push switches are panel matrix row 0x27, A-F = bits 0-5.
    p.proc.command(f'key 0x27 {1 << n:#x}', 'ok');p.run(40)
    p.proc.command('key 0x27 0', 'ok');p.run(80)


def capture_aux_control(p,r):
    # TEMPO opens the window on the engines; TEMPO again alternates with the sends mixer.
    press(p,'tempo')
    shot(p,'aux-control','engine','TEMPO: the DELAY and REVERB engine controls, stored per bank and Part.',r)
    press(p,'tempo')
    shot(p,'aux-control','mixer','TEMPO pressed again: the sends page. The knobs sit where their encoders are: DRTN and RRTN (the bus returns), the track\'s DEL and REV sends, and TAP. LEFT and RIGHT pick the track, shown large over the bars. In TAP, the arrow on the D (delay) and R (reverb) lines leaves before or after the fader. The bars on the left are the eight tracks\' DEL and REV sends.',r)
    press(p,'right')
    enc(p,3,40)
    enc(p,4,25)
    shot(p,'aux-control','sends','TEMPO: RIGHT selects T2; D and E set its DEL and REV sends.',r)
    enc(p,5,1)
    shot(p,'aux-control','tap','TEMPO: encoder F turned once moves the delay\'s tap from after the fader (POST) to before it (PRE).',r)
    close(p)
    # PROJECT > MIDI > CHANNELS: the BUS row follows the eight track rows.
    press(p,'proj');press(p,'down',3);press(p,'right');press(p,'down',2);press(p,'yes')
    press(p,'right',9)
    shot(p,'aux-control','bus-channel','PROJECT > MIDI > CHANNELS: BUS:16, the channel the bus controls answer on.',r)
    enc(p,6,-16)
    shot(p,'aux-control','bus-off','CHANNELS: BUS OFF ignores the bus CCs.',r)
    enc(p,6,17)
    shot(p,'aux-control','bus-auto','CHANNELS: BUS AUTO listens on every assigned audio track channel and AUTO CH.',r)


def capture_chords(p,r):
    # EDIT KIT's scale; RIGHT, CHORD FACTORY filled from it (YES), chord 2 chosen; then MIDI T1's NOTE SETUP, the CHORD row.
    kit_scale(p)
    shot(p,'kits','scale',"EDIT KIT: A KEY and B SCAL are the scale of the Kit you are on; RIGHT opens its chords.",r)
    press(p,'right');press(p,'yes');press(p,'trig2')
    shot(p,'chords','factory','CHORD FACTORY, in EDIT KIT: the 16 saved chords as boxes, the one edited underlined, its notes on the keys, and SHPE, STYL, BASS, DEGR and OCT.',r)
    press(p,'no');p.run(300)
    press(p,'midi');press(p,'t1');p.chord('func','pg_playback');p.run(200);press(p,'down')
    enc(p,0,4);enc(p,0,4)
    shot(p,'chords','chord-row',"MIDI NOTE SETUP, CHORD row: the chord the track's keys play, whether it plays in the Kit's scale (SCAL), and HARM.",r)


def capture_midi_scales(p,r):
    # Sample-free fixture starts in audio mode with MIDI KEY OFF.
    press(p,'midi');press(p,'t1');p.chord('func','pg_amp')
    shot(p,'midi-scales','key-off','MIDI ARP SETUP: KEY OFF bypasses scale correction.',r)
    press_encoder(p,5)
    enc(p,5,4)
    shot(p,'midi-scales','c-major','MIDI ARP SETUP: C Major selected with encoder F.',r)
    enc(p,5,4)
    shot(p,'midi-scales','c-dorian','MIDI ARP SETUP: C Dorian selected with encoder F.',r)
    for _ in range(3): enc(p,5,4)
    shot(p,'midi-scales','c-mixolydian','MIDI ARP SETUP: C Mixolydian selected with encoder F.',r)


def capture_midi_follow(p,r):
    press(p,'midi');press(p,'t2');p.chord('func','pg_playback')
    shot(p,'midi-follow','source-off','MIDI NOTE SETUP: RFOL OFF uses native notes.',r)
    enc(p,3,4)
    shot(p,'midi-follow','source-t1','MIDI NOTE SETUP: RFOL T1 follows MIDI track 1.',r)
    press_encoder(p,3)
    shot(p,'midi-follow','fixed','FOLLOW: FIXED octave 3 and TRIG update.',r)


def capture_pickup_window(p,r):
    # T1 is configured as PICKUP in prepare(); open Playback (SRC) page to show DIV (C) and SHFT (D).
    press(p,'t1');press(p,'pg_playback')
    shot(p,'pickup-window','src','Pickup SRC page showing DIV (Encoder C) and SHFT (Encoder D).',r)


def capture_masterless_pickup(p,r):
    # PROJ > BRAIN > SETTINGS. In test/masterless-pickup, APPLY DFLTS, EVENT LOG, MIDI LOG (BRAIN) precede MASTERLESS PICKUP > ENABLED.
    p.open_menu();press(p,'up',5);press(p,'down',4);press(p,'right');press(p,'down',2);press(p,'yes')
    press(p,'down',3)
    shot(p,'masterless-pickup','setting','BRAIN > SETTINGS: MASTERLESS PICKUP > ENABLED, on by default.',r)


def capture_audiomidiout(p,r):
    # An MKI capture (FUNC + BANK is the MKI's chord). FUNC + BANK opens PATTERN SETTINGS; DOWN, RIGHT enters T1's tab, five DOWNs scroll MIDI OUT (row 7) into view, a sixth MIDI DEST (row 8).
    p.chord('func','bank')
    press(p,'down');press(p,'right');press(p,'down',5)
    shot(p,'audiomidiout','row-off','PATTERN SETTINGS, track T1: MIDI OUT scrolled into view, OFF by default.',r)
    enc(p,6,1)  # the LEVEL encoder's row (0x36) edits the row
    shot(p,'audiomidiout','channel','PATTERN SETTINGS, track T1: MIDI OUT set to channel 1.',r)
    press(p,'down');enc(p,6,1)  # MIDI DEST: BOTH (the default) -> DIN
    shot(p,'audiomidiout','dest','PATTERN SETTINGS, track T1: MIDI DEST set to DIN, below MIDI OUT on channel 1.',r)


def capture_microtuning(p,r):
    # PROJ > BRAIN > SETTINGS: BRAIN's three rows (APPLY DFLTS, EVENT LOG, MIDI LOG), then MICROTUNING (ROOT, TUNE).
    p.open_menu();press(p,'up',5);press(p,'down',4);press(p,'right');press(p,'down',2);press(p,'yes')
    press(p,'down',4)
    shot(p,'microtuning','settings','BRAIN > SETTINGS: MICROTUNING with default ROOT C and TUNE 12-TET.',r)
    press(p,'up');press(p,'yes',2)
    press(p,'down');press(p,'yes',2)
    shot(p,'microtuning','active','BRAIN > SETTINGS: MICROTUNING set to ROOT D and TUNE 7-LIM HARM.',r)


def capture_locks_neighbor(p, r):
    press(p, 't1')
    p.rt.uc.mem_write(0x460d16f0, (6).to_bytes(4, 'big'))
    p.key('func', True)
    press(p, 'up')
    press(p, 'down')
    shot(p, 'locks', 'trig-mode', 'LOCKS audio trig mode in the trig-mode selector.', r)
    p.key('func', False)
    press(p, 'no')
    press(p, 't2')
    p.chord('func', 'pg_playback')
    enc(p, 0, 1)
    shot(p, 'neighbour-link', 'setup', 'Stock NEIGHBOR SRC SETUP with the LINK switch.', r)


def capture_filler(p,r):
    # GRID RECORDING on, PAGE alone held: the window (the port's soft timer runs about twice as slow as the unit's).
    press(p,'rec')
    p.key('page',True);p.run(3000);p.key('page',False);p.run(300)
    for k in ('t2','t3','t4','t6','t7','t8'):
        press(p,k)
    p.run(200)
    shot(p,'filler','audio','REC + PAGE held: the FILLER window of the pattern shown; T1 and T5 play FILL, the others are left out.',r)
    press(p,'yes')
    press(p,'midi')
    p.key('page',True);p.run(3000);p.key('page',False);p.run(300)
    press(p,'t1');press(p,'t2')
    p.run(200)
    shot(p,'filler','midi','In MIDI mode the window shows the MIDI tracks: here MIDI 1 and 2 are left out.',r)
    press(p,'yes');press(p,'midi');press(p,'rec')


def prepare(remix,project,assignments,loop=False,image=None):
    label='manual-features' if remix.startswith('../') else remix
    work=OUT/label;work.mkdir(parents=True,exist_ok=True)
    print(('Using '+image+' for ' if image else 'Building ')+remix,flush=True)
    env=dict(os.environ,REMIX=remix,XBUS='1',SPEC='1',BUILD='91')
    if image:
        shutil.copy2(image,work/'image.bin')
    else:
        with (work/'build.log').open('w') as f:
            subprocess.run([sys.executable,'tools/build/build_bus.py'],cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
        shutil.copy2(ROOT/'out/mainos_bus.bin',work/'image.bin')
    fixture=work/'project'
    if fixture.exists():
        shutil.rmtree(fixture)
    if remix=='free-loop':     # FREE LOOP's own template, made by this image: no project needed
        subprocess.run([str(ROOT/'.venv/bin/python3'),'modules/free-loop/make_template.py','--image',str(work/'image.bin'),'--out',str(work),'--name','project'],cwd=ROOT,check=True)
    else:
        shutil.copytree(project,fixture)
    # Hybrid/card dumps often land read-only; .strd copies and ot_project writes need u+w.
    for root, dirs, files in __import__('os').walk(fixture):
        __import__('os').chmod(root, 0o755)
        for name in files:
            fp=__import__('os').path.join(root, name)
            try: __import__('os').chmod(fp, 0o644)
            except OSError: pass
    # A SET folder nests the project one level (!DEF_N1 etc.); set_fx and
    # stage_card need the directory that actually holds bank*.work.
    if not any(fixture.glob('bank*.work')):
        nested=[d for d in fixture.iterdir() if d.is_dir() and (d/'project.work').is_file()]
        if len(nested)!=1:
            raise SystemExit(f'{fixture}: no bank*.work and no unique nested project')
        fixture=nested[0]
    if remix=='octabam':
        values=otp.module_defaults(registry.modules()['DELAY'])
        otp.set_fx(fixture,'fx2',1,'DELAY',page=values[:6],page2=values[6:],guard=False)
    if remix=='octabam-bus':
        # The remix has no hosts; T1 and T5 carry a filter, the rest SEND.
        (fixture/'auxbus.work').unlink(missing_ok=True)
        for t in range(1,9):
            otp.set_fx(fixture,'fx1',t,0,guard=False)
            otp.set_fx(fixture,'fx2',t,'FILTER' if t in (1,5) else 'SEND',guard=False)
    if remix=='test/locks-neighbor-link':
        for bank in fixture.glob('bank*.work'):
            for part in range(1, otp.NPARTS + 1):
                otp.set_machine_type(fixture, int(bank.stem[4:]), part, 2, 3, guard=False)
    if remix=='test/machine-arp':
        for bank in fixture.glob('bank*.work'):
            def mut(data):
                for part in range(otp.NPARTS_ALL):    # T1 OCTA-303, T2 WAVE: FLEX machines with the modules' signatures
                    base=otp.PART_BASE+part*otp.PART_STRIDE+9
                    for t,(sig,play) in enumerate(((b'TB\x01',(64,38,100,64,64,64)),(b'WV\x01',(64,0,4,64,0,0)))):
                        data[base+0x22+t]=1
                        data[base+0x3c+30*t:base+0x3f+30*t]=sig
                        data[base+0x30+30*t:base+0x36+30*t]=bytes(play)
            otp._bank_write(fixture,int(bank.stem[4:]),mut,guard=False)
    if remix=='test/seq':
        for bank in fixture.glob('bank*.work'):
            for part in range(1, otp.NPARTS + 1):
                otp.set_machine_type(fixture, int(bank.stem[4:]), part, 1, 1,
                                     guard=False)  # T1 FLEX: SRC/PTCH, not THRU's SRC/INAB
    if remix=='test/pickup-window':
        for bank in fixture.glob('bank*.work'):
            for part in range(1, otp.NPARTS + 1):
                otp.set_machine_type(fixture, int(bank.stem[4:]), part, 1, 4,
                                     guard=False)  # T1 PICKUP: SRC page shows DIV + SHFT
    for track,slot,key in assignments:
        m=registry.modules()[key]
        values=list(otp.module_defaults(m))
        if key=='DELAY PINGPONG':
            values[6]=96    # X stored 96, shown -32: the blend at mono
        otp.set_fx(fixture,slot,track,key,page=values[:6],page2=values[6:],guard=False)
    if assignments and not any(fixture.glob('bank*.work')):
        raise SystemExit(f'{fixture}: set_fx had no banks to write')
    audio=[]
    if remix=='drummer' or loop:
        # A synthetic drum loop on T1 (modules/drummer/manual_fixture.py), made at capture time.
        sys.path.insert(0,str(ROOT/'modules/drummer'))
        import manual_fixture
        audio=manual_fixture.build(fixture)
    if remix=='octatrick':
        import re,wave
        marker=fixture/'FMSYNTH.WAV'
        with wave.open(str(marker),'wb') as wav:
            wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(44100)
            wav.writeframes(bytes(44100*4*2))
        for pw in (fixture/'project.work',fixture/'project.strd'):
            if not pw.exists():continue
            raw=pw.read_bytes()
            raw=re.sub(rb'\[SAMPLE\]\r\nTYPE=FLEX\r\nSLOT=001\r\n.*?\[/SAMPLE\]\r\n\r\n',b'',raw,flags=re.S)
            block=b'[SAMPLE]\r\nTYPE=FLEX\r\nSLOT=001\r\nPATH=FMSYNTH.WAV\r\nTRIM_BARSx100=100\r\nLOOP_BARSx100=100\r\nBPMx24=2880\r\nTSMODE=0\r\nLOOPMODE=0\r\nGAIN=48\r\nTRIGQUANTIZATION=-1\r\n[/SAMPLE]\r\n\r\n'
            at=raw.index(b'[SAMPLE]');pw.write_bytes(raw[:at]+block+raw[at:])
        for bank in fixture.glob('bank*.work'):
            def mut(data):
                for i in range(otp.NPARTS_ALL):
                    base=otp.PART_BASE+i*otp.PART_STRIDE
                    data[base+otp.MTYPE_OFF]=1
                    data[base+0x2d3+otp.SLOT_KIND['flex']]=0
            otp._bank_write(fixture,int(bank.stem[4:]),mut,guard=False)
        audio=['--audio',str(marker)+':FMSYNTH.WAV']
    if remix=='granular':
        import re,wave
        marker=fixture/'GRAN_PAD.WAV'
        with wave.open(str(marker),'wb') as wav:
            wav.setnchannels(2);wav.setsampwidth(2);wav.setframerate(44100)
            wav.writeframes(bytes(44100*2*4))
        for pw in (fixture/'project.work',fixture/'project.strd'):
            if not pw.exists():continue
            raw=pw.read_bytes()
            raw=re.sub(rb'\[SAMPLE\]\r\nTYPE=FLEX\r\nSLOT=001\r\n.*?\[/SAMPLE\]\r\n\r\n',b'',raw,flags=re.S)
            block=b'[SAMPLE]\r\nTYPE=FLEX\r\nSLOT=001\r\nPATH=GRAN_PAD.WAV\r\nTRIM_BARSx100=100\r\nLOOP_BARSx100=100\r\nBPMx24=2880\r\nTSMODE=0\r\nLOOPMODE=0\r\nGAIN=48\r\nTRIGQUANTIZATION=-1\r\n[/SAMPLE]\r\n\r\n'
            at=raw.find(b'[SAMPLE]')
            if at<0:
                raw=raw.rstrip(b'\r\n')+b'\r\n\r\n'
                at=len(raw)
            pw.write_bytes(raw[:at]+block+raw[at:])
        for bank in fixture.glob('bank*.work'):
            def mut(data):
                for i in range(otp.NPARTS_ALL):
                    base=otp.PART_BASE+i*otp.PART_STRIDE
                    data[base+otp.MTYPE_OFF]=1
                    data[base+0x2d3+otp.SLOT_KIND['flex']]=0
                    at=base+0x033+6
                    data[at:at+6]=bytes((64,16,48,64,80,24))
            otp._bank_write(fixture,int(bank.stem[4:]),mut,guard=False)
        audio=['--audio',str(marker)+':GRAN_PAD.WAV']
    if remix=='test/clyps':
        clyps_names(fixture)
    # A saved bank is needed for the reload gesture demonstration.
    for bank in fixture.glob('bank*.work'):
        shutil.copy2(bank,bank.with_suffix('.strd'))
    with (work/'stage.log').open('w') as f:
        subprocess.run([str(ROOT/'.venv/bin/python3'),'tools/emu/ot_emu/stage_card.py',str(fixture),'MANUAL','SCREENS','--tree',str(work/'tree'),'--out',str(work/'card.img'),*audio],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True)
    return work


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('groups',nargs='+',choices=['aux-control','seq','core','plocks','features','inserts','bus','extras','machines','probes','midi-scales','midi-follow','utilities','varispeed','usb','octa303','cxosc','granular','distorx','verberation','devilish','delay-pingpong','morph','free-loop','vibrato','tremolo','rolloff','resonator','void','drummer','clyps','mushrm','atomizer','sawww','audiomidiout','filler','locks-link','masterless-pickup','microtuning','pickup-window','lfo-waves','lfo-phase-smooth','scales','chords','machine-arp','howto'])
    cfg=Path.home()/'.octabam_project'
    ap.add_argument('--project',default=os.environ.get('OT_PROJECT') or (cfg.read_text().strip() if cfg.is_file() else ''))
    ap.add_argument('--image',default='',help='capture this image (one remix\'s) instead of building it')
    a=ap.parse_args();OUT.mkdir(parents=True,exist_ok=True)
    for group in a.groups:
        assignments=[]
        if group=='locks-link': jobs=[('test/locks-neighbor-link',capture_locks_neighbor,[])]
        elif group=='seq': jobs=[('test/seq',capture_seq,[])]
        elif group=='howto': jobs=[('octabam',capture_howto,[])]
        elif group=='core': jobs=[('octabam',capture_core,[])]
        elif group=='midi-follow':jobs=[('midi-follow',capture_midi_follow,[])]
        elif group=='plocks': jobs=[('octabam',capture_plocks,[(1,'fx2','PLATE REV')])]
        elif group=='audiomidiout':jobs=[('audiomidiout',capture_audiomidiout,[])]
        elif group=='microtuning':jobs=[('microtuning',capture_microtuning,[])]
        elif group=='filler':jobs=[('filler',capture_filler,[])]
        elif group=='lfo-waves':jobs=[('test/lfo-waves',capture_lfo_waves,[])]
        elif group=='lfo-phase-smooth':jobs=[('test/lfo-phase-smooth',capture_lfo_phase_smooth,[])]
        elif group=='scales':jobs=[('test/scales',capture_scales_harm,[])]
        elif group=='machine-arp':jobs=[('test/machine-arp',capture_machine_arp,[])]
        elif group=='chords':jobs=[('test/machine-arp',capture_chords,[])]
        elif group=='pickup-window':jobs=[('test/pickup-window',capture_pickup_window,[])]
        elif group=='masterless-pickup':jobs=[('test/masterless-pickup',capture_masterless_pickup,[])]
        elif group=='midi-scales':jobs=[('midi-scales',capture_midi_scales,[])]
        elif group=='features':
            # A scratch selection: THR and REC_TRIG_MUTE share a hook and cannot coexist, and
            # LOAD METER declares a conflict with STEM REC (11 Oct 2026); its screens are the bus group's.
            scratch=OUT/'features.py'
            scratch.write_text('import dataclasses,runpy\nbase=runpy.run_path("remixes/octabam/remix.py")["REMIX"]\nREMIX=dataclasses.replace(base,name="manual-features",modules=tuple(k for k in base.modules if k not in ("REC_TRIG_MUTE","LOAD METER","SC LOAD METER BRIDGE","REC THRESHOLD","SEQ","RND NAME","STEM REC"))+("REC THRESHOLD","SEQ","RND NAME","STEM REC"),window=tuple(w for w in base.window if not w[0].startswith("LOAD METER")))\n')
            jobs=[('../out/manual-captures/features',capture_features,[])]
        elif group=='inserts':
            assignments=[(1,'fx1','SPECTRUM'),(2,'fx1','CHARACTER'),(3,'fx1','MODULATION'),(4,'fx2','DELAY')]
            jobs=[('octabam',capture_fx,assignments)]
        elif group=='aux-control':jobs=[('octabam-bus',capture_aux_control,[])]
        elif group=='bus':jobs=[('octabam-bus',capture_bus,[])]
        elif group=='usb':jobs=[('octabam-bus',capture_usb,[])]
        elif group=='octa303':jobs=[('octa303',capture_octa303,[])]
        elif group=='cxosc':jobs=[('cxosc',capture_cxosc,[])]
        elif group=='distorx':jobs=[('distorx',capture_fx,[(2,'fx2','DISTORX')])]
        elif group=='verberation':jobs=[('verberation',capture_fx,[(2,'fx2','VERBERATION')])]
        elif group=='morph':jobs=[('morph',capture_morph,[])]
        elif group=='free-loop':jobs=[('free-loop',capture_free_loop,[])]
        elif group=='clyps':jobs=[('test/clyps',capture_clyps,[])]
        elif group=='drummer':jobs=[('drummer',capture_drummer,[])]
        elif group=='machines':jobs=[('analog-bassdrum',capture_analog,[]),('octatrick',capture_synth,[]),('blackpyramids-303',capture_blackpyramids,[]),('octa303',capture_octa303,[]),('cxosc',capture_cxosc,[])]
        elif group=='mushrm':jobs=[('test/mushrm',capture_fx_named,[(2,'fx1','MU-SHRM')])]
        elif group=='atomizer':jobs=[('test/atomizer',capture_fx_named,[(2,'fx2','ATOMIZER')])]
        elif group=='sawww':jobs=[('test/sawww',capture_sawww,[])]
        elif group=='granular':jobs=[('granular',capture_granular,[])]
        elif group=='devilish':jobs=[('devilish',capture_fx,[(2,'fx2','DEVILISH')])]
        elif group=='delay-pingpong':jobs=[('delay-pingpong',capture_delay_pingpong,[(2,'fx2','DELAY PINGPONG')])]
        elif group=='vibrato':jobs=[('vibrato',capture_fx,[(2,'fx1','VIBRATO')])]
        elif group=='tremolo':jobs=[('tremolo',capture_fx,[(2,'fx1','TREMOLO')])]
        elif group=='resonator':jobs=[('resonator',capture_fx,[(2,'fx1','RESONATOR')])]
        elif group=='void':
            jobs=[('test/void',capture_void,[(2,'fx2','VOID')])]
        elif group=='probes':jobs=[('cfmeter',capture_fx,[(8,'fx2','CF METER')])]
        elif group=='utilities':jobs=[('buffer-saver',capture_buffer_saver,[])]
        elif group=='varispeed':jobs=[('varispeed',capture_varispeed,[])]
        else:
            jobs=[(r,capture_fx,[(2,'fx1' if r in ('character-txtr','testgen','resonator','vibrato','tremolo') else 'fx2',k)]) for r,k in [('character-txtr','CHARACTER TXTR'),('testgen','TESTGEN'),('resonator','RESONATOR'),('vibrato','VIBRATO'),('tremolo','TREMOLO'),('sidechain-compressor','SIDECHAIN_COMPRESSOR'),('miniverb','MINIVERB'),('bbd','BBD'),('tapeecho','TAPE ECHO'),('vocoder','VOCODER'),('wave','WAVE'),('shatter','SHATTER'),('void','VOID'),('stuttr','STUTTR'),('distorx','DISTORX'),('devilish','DEVILISH'),('transient','TRANSIENT'),('verberation','VERBERATION')]]
        for remix,fn,assignments in jobs:
            # Paths use a separate stable label even when registry selects a scratch file.
            label='manual-features' if remix.startswith('../') else remix
            work=prepare(remix,Path(a.project),assignments,loop=fn is capture_howto,image=a.image)
            print('Booting '+label,flush=True)
            with MenuPort((work/'image.bin').resolve(),(work/'card.img').resolve(),'MANUAL','SCREENS',fn is not capture_audiomidiout,log_path=work/'port.log') as p:
                p.settle()
                if fn in (capture_fx, capture_void, capture_fx_named): fn(p,label,assignments)
                else: fn(p,label)


if __name__=='__main__':main()
