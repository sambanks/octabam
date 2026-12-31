# `formprobe` -- FORM PROBE

<!-- no-screen: A test-only measurement insert; its result is read from the track's audio, and its only control is a GO knob on a stock FX page. -->

A measurement instrument: does the chip run an instruction form as the manual
says? `verify_dsp_forms` keeps out a form no stock payload runs unless a unit
has run it, and until now that meant an effect containing it had run. This runs the
form alone, from known registers and memory, and brings back everything it
left. It ships in no remix but `remixes/test/form-probe`.

It is an insert on EQUALIZER's id, on FX1, and replaces its track's audio with
a report. The DSP judges nothing: every register, the condition codes and the
memory go out in the audio, and `decode.py` compares them with what
`model.py` says. `model.py` is written from the DSP56300 Family Manual, not from the
emulator.

## Run it on a unit

About five minutes, most of it the flash. **Save your project first, and do
not save a project with GO on RUN**: a form that stops the core would stop it
again at every load.

```bash
make check REMIX=form-probe
make image REMIX=form-probe
```

1. Flash the image. Put FORM PROBE on a track's FX1, nothing on its FX2. The
   sequencer can be stopped.
2. Turn GO to RUN. The track now carries the report: a harsh noise at half
   scale, so keep the monitors down.
3. Record the unit's USB audio for 60 seconds (a pass takes 28, and it goes
   round until GO is turned off), then read it:

   ```bash
   python3 modules/formprobe/decode.py formprobe.wav --record 60 --json formprobe.json
   ```

   Or record the track in anything else, at 44.1 kHz with no processing, and leave out
   `--record 60`. The decoder finds the channels, the start and the polarity.
4. Turn GO to OFF.

One track of 1 to 4 and one of 5 to 8 cover both cores; read the second with
`--channels`.

`--json` is the evidence: for every test the form, its assembled words, the
inputs, the expected state and the actual state. A row for the instruction-form
register can cite it.

## What it says

| verdict | meaning |
|---|---|
| PASS | every register, pointer, condition code and memory word is the manual's, for all eight vectors |
| FLAGS | only condition codes differ |
| FAIL | something else differs; the first differences are printed |
| UNSTABLE | the same test gave two answers |
| STOPPED | the form was announced and nothing came after: the core stopped on it |
| STOPPED? | the capture ends there. The USB stream stops with the core, and so does a recording ended by hand: record again |
| CAUGHT | the control whose expected answer is wrong on purpose was reported, as it must be |

## The rungs

`forms.py` lists them; add a line there and run `gen_formprobe.py`.

- **Controls.** `move x0,a`, which stock runs, and the same again with one bit
  of the expected answer wrong.
- **LOFI2, the pass-by-pass engine**: every form no other octabam module,
  register row or earlier LOFI2 has, but for moves between registers alone. The
  thirty of the engine before it passed on both cores of a MKII (OCTABAM54, 31
  Dec 2026), and their rungs made room. `tge r1,r2` runs after a `tst a`
  (`pre=`), so it is taken for some vectors and not for others.
- **Modulo.** `x:-(r2)` at the base of a ring at address 0, which the vendored
  emulator once got wrong and the chip right (TRAPS.md, "The vendored DSP AGU
  left a modulo buffer"): with that bug put back in `dsp_host`, this rung fails with
  r2 = `ffffbf`. Then LOFI2's ring of 40, stepped both ways, stored and indexed past its ends.
- **Y memory, last.** `move a,y:(r3)+` and `move a,y:(r3+$1)`, image 44's store.

Each is run from eight vectors: small, negative, past the limiter both ways,
both extremes, zero, the edge of 56 bits, halves, and a mixed one.

An announcement of the rung is held 46 ms before its first vector and 9 ms
before the others. In the port, with a rung replaced by a branch to itself,
the last 123 of its 128 announcement frames reached the USB host before the stream
stopped, and the decoder named it.

## What it cannot say

- **Nothing about sequences or time.** One form runs between nops' worth of
  settled registers. `rep #$18 / div x0,a` ran in the emulator and crackled on the
  unit, which looks like interrupts: this would pass it.
- **Not every form.** The model refuses what it does not know (a branch, a
  loop, a Tcc of accumulators, an X:Y double move) until it is taught. A rung is 6 words
  and a word of table, so about a hundred fit this image. The rest of the
  census needs more images, or one that writes each form into P as it goes (PEXT
  PROBE's stores into P held on the unit).
- **The probe's own forms** (the load, the store, the sender) are proven only
  by the controls coming back right.

## Two things the emulator gets wrong

The manual and `dsp_host` agree on every register, pointer and memory word
here. They differ on two condition codes, and the unit will say which is right:

- **S** is not set when a whole accumulator is moved (the manual: MOVE changes S and L);
- **V**, and so L, is not set when a MAC or RND passes 56 bits (the manual: both change V).

The unit had both as the manual says (OCTABAM54, MOVE and MAC).

`verify_formprobe` allows these two and no others.

## Files

`forms.py` (the rungs and vectors), `model.py` (the manual), `gen_formprobe.py`
(writes `formprobe.asm` and the P table), `decode.py`, `manifest.py`, and
[`remixes/test/form-probe`](../../remixes/test/form-probe/README.md).
