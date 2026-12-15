# SAWWW — the generator, the model and the benches

The machine is `modules/sawww` (its README says what it does and how it works). This folder holds what generates
its DSP half and what checks both halves. The idea and the name are MaMarko's; the code was written by Claude.

- `gen_ssaw.py` generates `modules/sawww/ssaw.asm` (`--check`: the file is what it writes) and the tables, the
  module's ptable. The record's format, the voice block and the chords are in its docstring and `CHORDS`. Every
  instruction form has a stock site or a `CHIP.md` register row; the tables are read through `r5` with
  MODULATION's three forms.
- `ssaw_int.py`: the integer model (`Voice.frame`), word for word, and `record()`, the ColdFire's side.
- `gen_vec.py`, `ssawhost.cpp`: the bench. The assembled section runs in the dsp56300 emulator from the seam's
  `jsr`, on either payload, against the model: random records (every knob, chords, FTYP turned while it sounds,
  LFO fractions) and stock records between them, which must come back untouched.
- `render_int.py`: the integer model to a wav, measured against the same voice in floats.
- `test_sawww_cf.py` (the module's gate): `sw_render` in OCTA303's cfsim rig. The record word for word; the
  stock renderer skipped under a latched track and called, neutral, on a START; STOP and STOP STOP; a signature
  that goes; the limit; the LFO names; the page's names and enable nibbles; and the pitch functions (SPRD OCT GLID
  PENV VIB) frame by frame against the same arithmetic in Python.
- `tools/verify/verify_sawww_port.py` (the module's image gate): a SAWWW track played by the sequencer under the
  port with both DSPs, the main output read back: the notes, the chords, locks, the octave, the low-pass, a gated
  note, STOP and STOP STOP. `SWW_ONLY=name,name` runs a subset; `SWW_XARGS="--frame-profile FILE"` adds port flags
  and `SWW_PLAIN=1` leaves the track plain FLEX, for a ColdFire frame-time comparison
  (`tools/build/cf_frames.py`).

## Numbers

- 336 P words, 471 table words (the notes' steps, Szabo's detune curve, the gains, the sides' offsets, the
  chords).
- About 148 instructions a sample for one note and 230 for a three-note chord, the frame's work included.
- Against the float twin: 77 dB at 27.5 Hz, 82 dB on chords, 88 dB and more elsewhere.

## Run the bench

```bash
python3 tools/supersaw/gen_ssaw.py /tmp/ss_tab.hex                       # ssaw.asm, and the tables for the bench
(cd tools/supersaw && python3 gen_vec.py /tmp/ssaw_vec.bin 40000)
sed -e 's/\$fab1e0/$4840/' -e 's/p:(/x:(/g' modules/sawww/ssaw.asm > /tmp/ssaw_b.asm   # the table where the build parks it
vendor/dsp56300/build/source/dsp_host/dsp_asm -in /tmp/ssaw_b.asm -org 4000 -out /tmp/ssaw.bin
g++ -O2 -std=c++17 -I vendor/dsp56300/source -I vendor/dsp56300/source/asmjit/src tools/supersaw/ssawhost.cpp -o /tmp/ssawhost \
  vendor/dsp56300/build/source/dsp56kEmu/libdsp56kEmu.a vendor/dsp56300/build/source/dsp56kBase/libdsp56kBase.a \
  vendor/dsp56300/build/source/asmjit/libasmjit.a vendor/dsp56300/build/source/vtuneSdk/libvtuneSdk.a -lpthread -ldl
/tmp/ssawhost /tmp/ssaw.bin 4000 4000 /tmp/ss_tab.hex /tmp/ssaw_vec.bin A     # and B: "frames differing 0"
```

(clang: add `-Wno-c++11-narrowing`; macOS has no `libvtuneSdk.a`, leave it out.)

## Open

- While a SAWWW track is latched the DSP runs its voice, sounding or not, until STOP or the signature goes: the
  DSP half does not see the AMP envelope close.
- The filter's f is pi times the note's step, held at 0.9: 1.3 % high at 4 kHz, and never past 6.5 kHz.
- `gen(chain=True)` gives the lines to append to a section that already took the seam (the author's remix chains
  the voice after OCTA303 SEAM's); main has no such section, so SAWWW and OCTA303 SEAM conflict.
- SEQ (`modules/seq`) gives TUNE's note semantics to OCTA303 and WAVE tracks only.
