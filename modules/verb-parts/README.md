# `verb-parts` — VERB PARTS

<!-- no-screen: Converts a Part as it is loaded; the reverb's own pages show the result. -->

A Part saved with PLATE REV, SPRING REV or DARK REV opens on [VERBERATION](../verberation/README.md), in PLATE, ROOM
or HALL mode at the nearest settings. In [`octabam-verbs`](../../remixes/octabam-verbs/README.md). The way back,
[STOCK VERB PARTS](../verb-parts-back/README.md) in `octabam`, is this source built the other way round.

## What carries over

| stock knob | VERBERATION's | how |
|---|---|---|
| TIME | TIME, and SIZE for a short decay | the same decay time |
| MIX | MIX | as it is: one law on both sides. With MIXF on, half |
| HP, LP | HP, LP | the same corner frequency; a filter left open is the mode's own value |
| DAMP (PLATE REV) | LP | the same damping in the tank |
| GATE (PLATE REV) | GATE | the same hold time, up to VERBERATION's 784 ms; a hold over about 1.5 s opens the gate |
| PRE (DARK REV) | PRE | the same predelay, up to VERBERATION's 69 ms |

Every other knob is the mode's default. The way back uses the same rules, and 80S opens as PLATE REV with its gate on.
The modes' defaults and a stock reverb with only TIME and MIX set come back as they were; TIME can land a step or two
off (SPRING REV up to six near its longest). BAL, MONO, GVOL, SHVG, SHVF, DIFF, MOD, RATE and GAIN are lost.
`convert.py` holds the measured decay times and builds the tables.

**Trig locks and scene locks are not converted.** Page 1 has TIME, HP, LP and MIX on the same knobs on both sides, so
a lock moves the same control, at a different decay for TIME.

## How it works

- **Where.** Every Part of a bank passes the stock Part validator `0x40002318(part)` as the bank is loaded, and KITS
  puts every Kit of `kits.work` through it. The detour is at the validator's body, `0x40002320`: every machine's own
  validator ends by jumping there. The two routines that apply a Part to the engine have one each, for a Part that
  reached RAM some other way: `0x400090aa` in the Part apply `0x40009094(bank, p)` (bank in a5, Part in a6) and
  `0x40009e10` in the pattern-change apply `0x40009e00(bank, p)` (bank in d6, Part in d5). Those routines' entries are
  VARISPEED's (`rp_apply1`, `rp_apply2`), whose stubs replay the prologue and come back; nothing between the entry and
  these sites reads the Part.
- **What.** For each track whose FX2 id (`+0x08 + t`) is `0x14`, `0x15` or `0x16`, the id becomes VERBERATION's and the
  six page-1 bytes (`+0x12c + t·24`) and six page-2 bytes (`+0x304 + t·30`) the converted ones. The defaults come from
  the hidden rows' manifests and the id from the remix's binding.
- **The sign.** The id itself: no chooser offers `0x14..0x16` in this remix, so a Part that holds one was saved with
  a stock reverb.

The Part in RAM is changed, not the card: the project is converted on the card when it is next saved.
