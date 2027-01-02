# octabam-verbs

[`octabam`](../octabam/README.md) with [VERBERATION](../../modules/verberation/README.md) in place of the three
stock reverbs. Everything else is octabam's: the core ColdFire modules, including [SCOPE](../../modules/scope/README.md)
(**DOWN + TEMPO** opens OSC / XY / ALL), every other ColdFire module that fits,
the 11 other stock effects, and SPECTRUM, CHARACTER, MODULATION, SHATTER, LOFI2, TUNED COMB, ROLLOFF and
COMPRESSOR's side-chain loaded on demand into the DSP's shared window. VIBRATO, TRANSIENT and RESONATOR are resident in the reverbs' words. Where octabam promises that every stock effect stays and works as stock,
this remix does not.

## The reverbs

| row | FX1 | FX2 | id | |
|---|---|---|---|---|
| VERBERATION | | ✓ | 0x1a | rooms to halls with a desk-style gate; TYPE (ROOM, PLATE, HALL, 80S), SIZE, PRE, MOD, RATE, GAIN on page 2 |
| VERB PLATE | | hidden | 0x14 (PLATE REV's) | no chooser row: VERB PARTS turns the id into VERBERATION in PLATE mode |
| VERB ROOM | | hidden | 0x15 (SPRING REV's) | the same, ROOM mode |
| VERB HALL | | hidden | 0x16 (DARK REV's) | the same, HALL mode |

- **The stock reverbs are given up.** PLATE REV, SPRING REV and DARK REV are off both choosers; their DSP code is
  harvested (VERBERATION's 822 words go over PLATE's and part of SPRING's). Their ids are three hidden rows
  (`Remix.hidden`: no chooser row, no knob names) that run VERBERATION's one copy of code (`MenuEntry.dsp_of`: the
  build reports `VERB PLATE id 0x14 -> VERBERATION's code` on both payloads), so an id that reached the engine some
  way other than a Part apply still runs VERBERATION, not harvested words.
- **Old Parts.** A Part saved with a stock reverb opens on VERBERATION: [VERB PARTS](../../modules/verb-parts/README.md)
  rewrites the track's FX2 id to VERBERATION's (PLATE REV in PLATE, SPRING REV in ROOM, DARK REV in HALL), with
  the decay time, MIX, filters, gate and predelay carried over, as the bank and the Kits are loaded. The card holds
  the new id once the project is saved. `octabam` converts them back
  ([STOCK VERB PARTS](../../modules/verb-parts-back/README.md)).
- **No reverb guard.** In octabam the stock reverbs run behind a guard (`window_guard`, `modules/dlcopy/dlwrap.asm`)
  and the choosers refuse a reverb over loaded code, with a toast. Here nothing reaches the homes: VERBERATION's ring
  ends at slot offset `0x381d` (14,366 words), the other stock
  effects stop by `0xbff`, MODULATION's FX2 buffer is 2,048 words. So VERBERATION can sit on any track's FX2 beside
  any loaded effect, and the guard, its trampolines and the reverb toasts are not built.
- **Cost.** VERBERATION counts 255 cycles a sample in every mode, about 9.1 % of a core a slot. With it on all four
  FX2 slots of a core and MODULATION (8.96 %) on the four FX1 slots, the core is at about 94.6 %, under the 95 %
  limit.

## Three more effects, loaded on demand

These demand effects are not in octabam. Each fits any of the four blocks of the window, and they come last in
`window_demand`. All three run on FX1 and FX2.

| effect | words | cost a slot, probably | |
|---|---|---|---|
| [LOFI2](../../modules/lofi2/README.md) | 1,312 | 10 % at its heaviest | ring modulator or frequency shifter into sample-rate and bit reduction |
| [TUNED COMB](../../modules/tuned-comb/README.md) | 1,328 | 8 to 10 % | stock COMB FILTER's page with the note in tune at any LP and FB; `SLOTS` at `FX1+FX2` |
| [ROLLOFF](../../modules/rolloff/README.md) | 787 | 5 % still, up to 10 % with every knob moving | highpass and lowpass that never add level |

- **Four at once.** The window holds four different demand effects. With a fifth in use on another track, the last
  one wanted stays dry and a toast names what to remove. Any number of tracks can share one loaded effect.
- **Cost.** Code in the shared window costs about one cycle more for each word it fetches, so these cost more here
  than the figures in their READMEs. Like CHARACTER, any of them at its heaviest in both FX slots of all four tracks
  of a core can probably overload the DSP.

`pack_tables` places the menu tables of MUTE MODES, SCALES, COPY PROJECT and LAZY CHOP end to end instead of on
128-byte boundaries: the three effects beside LAZY CHOP do not fit otherwise.

## Three resident effects

The stock reverbs' harvested words (2,724 a payload) hold more than VERBERATION. Three effects sit beside it there,
always in the upload and reached by id like a stock effect, so they take no block
of the window. `make bus` prints the words left free on each payload. octabam keeps every stock
effect and has no such words; octabam-bus's internal P is 584 words short of VIBRATO alone.

| effect | FX1 | FX2 | words | cost a slot | |
|---|---|---|---|---|---|
| [VIBRATO](../../modules/vibrato/README.md) | ✓ | ✓ | 583 + 103 table | 3 % | pitch vibrato: sine, triangle, square trill, random; `SLOTS` at `FX1+FX2` |
| [TRANSIENT](../../modules/transient/README.md) | ✓ | ✓ | 258 + 99 table | 5.3 % | transient shaper |
| [RESONATOR](../../modules/resonator/README.md) | ✓ | | 373 + 66 table | — | four resonant band-passes; FX1 only |

FX1 lists the stock effects, then SPECTRUM, CHARACTER, MODULATION, LOFI2, TUNED COMB, ROLLOFF,
VIBRATO, TRANSIENT and RESONATOR (20 rows with NONE).

The demand loader, the core modules and the ColdFire modules are octabam's; its README describes them. SCALES,
CHORDS FACTORY with PAGES, SCREEN, SLOW LFO, BAR LED, REC CS1 SKIP, TRACK TRIG MODE, XF CURVE,
LAZY CHOP with LAZY CHOP TEMPO, LOCK EDIT, ZOOM KEEP, SRC3 KEY, APPLY SCENE, LFO WAVES and MIDI FOLLOW are here as in octabam.

