# `filler` -- FILLER

Choose, for each pattern, which tracks play FILL. The other tracks carry on as if FILL were off, so their **NOT FILL** trigs keep playing. With ONEHANDFILL, **[PAGE]** alone then fills only the tracks you chose.

Idea, listening and hardware tests: [braikomarko-hub](https://github.com/braikomarko-hub) (MaMarko). Code: written by Claude (Anthropic) for him.

## Use

| gesture | what it does |
|---|---|
| GRID RECORDING on, **[PAGE]** alone held ~1 s | opens the FILLER window for the pattern shown; the page does not change |
| GRID RECORDING on, **[PAGE]** tapped | changes the page, as stock (at the release, as stock) |
| in the window: **[TRACK 1..8]** | that track in / out of FILL (MIDI tracks 1..8 in MIDI mode) |
| in the window: **[YES]** or **[NO]** | closes it |

```
FILL  A01            AUDIO
  1   2   3   4   5   6   7   8
 [#] [ ] [ ] [ ] [#] [ ] [ ] [ ]     filled: plays FILL; empty: left out
TRACK: IN / OUT
YES / NO: CLOSE
```

A pattern never touched has every track in: stock's FILL. The choice applies to every way of playing FILL: **[UP]** + **[PAGE]**, the latched FILL, **[DOWN]** + **[PAGE]**, and ONEHANDFILL's **[PAGE]** alone.

The choice belongs to the pattern, as PATTERN MUTE's layer does. It is kept in `filler.work` beside the bank files (a STORE client). It is written when the window closes after a change, and with SAVE PROJECT; RELOAD brings back the saved one.

## Limits

- **Copying a pattern does not copy its choice.** The choice belongs to the pattern's place in the bank, not to its data (as PATTERN MUTE). Copy the pattern, then choose its fills.
- **TRACK PATTERNS.** The choice is read from the pattern the sequencer plays (`0x800065bd` bank, `0x800065be` pattern). A track playing another pattern under TRACK PATTERNS follows the global pattern's choice.
- **The FILL indicator.** Stock's per-track FILL read `0x400a5434` (called from `0x4004d1cc`) is not changed: where the screen shows FILL, it may show it for a left-out track too.
- **No CS1 copy.** Stock's free battery SRAM is all claimed, so an edit lives in DRAM until the window closes and writes the file. A power-off with the window open loses that edit.
- **Another TEMPO-class window.** The window is of MORPH's and SEQ's class: opening one closes the other.

## How it works

| site | stock | FILLER |
|---|---|---|
| `0x400a5224` | trig condition FILL: `tst.b 0x46107958` (global FILL), then the track's byte `0x46107959[t]` | `flr_fill`: left out → skip; else stock's rule |
| `0x400a523e` | trig condition NOT FILL: the same test, the other answer | `flr_nfill` |
| `0x4004ffe2` | GRID RECORDING, PAGE pressed: `pea 0x400beef0` (the PAGE-held key layer) | `flr_press`: the long press's soft timer, then the push |
| `0x4004fff4` | GRID RECORDING, PAGE released: `pea 0x400beef0` (its pop) | `flr_release`: a long press not yet due stops, then the pop |
| STORE's events | `filler.work` at load, save, store, reload and power-up | `flr_st_*` (client 13) |

**The condition.** Stock's trig condition test `0x400a5164(track, step, condition, first)` answers 1 when the trig is skipped. FILL (condition 1) and NOT FILL (condition 2) read the global FILL byte first (UP + PAGE, a latched FILL, ONEHANDFILL: FILL on every track), then, when it is clear, the track's own byte (DOWN + PAGE: FILL from that track's next cycle). `flr_on` keeps that rule and adds one test before it: a track whose bit is set in the playing pattern's mask is never in FILL. FILL answers `!on`, NOT FILL `on`, and both go on to stock's tail `0x400a5354`, which stores the answer as the track's PRE result.

**The mask.** `flr_tab` is 512 bytes: 16 banks × 16 patterns × 2 bytes (the audio tracks, then the MIDI tracks; bit `t` set = track `t` left out). Read as a word, track `k` (0..7 audio, 8..15 MIDI) is bit `k xor 8`.

**The long press.** In GRID RECORDING stock's PAGE handler pushes its PAGE-held layer at the press and pops it at the release, and changes the page at the release unless `0x460d1754` (set by PAGE + trig, PAGE + REC / PLAY / STOP) says not to. The press starts a soft timer when no track key, FUNC or CUE is down. The timer gives up if GRID RECORDING ends, `0x460d1754` is set, PAGE is let go or a new key goes down. After 58 ticks (~1 s, MORPH's long press) it sets `0x460d1754`, so the release keeps the page, and opens the window.

**The window.** A TEMPO-class window with an input layer pushed over the others: YES, NO and the eight track keys. The timer keeps running as its repaint tick (the shown pattern or its mask changed). It is stopped from inside its own callback by clearing its slot's callback field, never with `UNTIMER` ([TRAPS](../../docs/contributing/TRAPS.md#trap-timer-callback)). An edit sets stock's bank-edited flags (`bank + 0x9b332`, `0x100f8598`), as stock's rows do, and marks the file due.

**The file.** `filler.work`: `FILW`, version 1, payload length 512, CRC-32 of the payload, then `flr_tab`. Written at the window's close after an edit, at the bank writer's end and before the project store when due. The store copies it to `filler.strd` and a reload copies it back. Every project load reads it, and a project without one reads every track in. At power-up the current bank comes from the file with the others (`fromcs1` notes it, the masked load reads it), as AUDIOMIDIOUT does. A file that does not match is listed in STORE's prompt (`FILLER TRACKS NOT LOADED`) and never written over. The file code is AUDIOMIDIOUT's.

## Gate

`tools/verify/verify_filler.py` runs the image under the port (`remixes/test/filler`: FILLER, ONEHANDFILL, STORE):

- **condition:** 288 calls of stock's `0x400a5164` in the image: the 16 tracks × a mask of 0 / the track left out / every other track left out × FILL off / the global byte / the track's byte × FILL and NOT FILL, against the rule above; a mask of 0 is stock's answer;
- **pattern:** another pattern's mask leaves the answer stock's;
- **short:** a tapped PAGE in GRID RECORDING changes the page once, no window, the timer gone;
- **long:** PAGE held opens the window and sets `0x460d1754`; the release changes no page; the window stays;
- **track:** TRACK 1, 5, 1 toggle the shown pattern's bits; the bank is marked edited;
- **close:** YES closes the window, pops the layer, stops the timer; a TRACK key then changes nothing; a short PAGE pages again;
- **combo:** PAGE + trig 1 held: no window;
- **up:** UP + PAGE held in GRID RECORDING (stock's FILL): no window;
- **midi:** in MIDI mode TRACK 3 toggles the MIDI byte;
- **ohf:** with ONEHANDFILL, PAGE alone sets the global FILL byte and the condition test leaves the masked tracks out.

The port's soft timer runs about twice as slow as the MKI's, so the gate holds PAGE 3 s. Screen shots in `out/filler_verify/`.

**Not covered by the gate:** `filler.work` on a card (save, reload, power-up): the code is AUDIOMIDIOUT's file code with its own name and size.
