# `lfo-reload` — LFO RELOAD

The stock LFO reload at a pattern change, with the same writes in about half the instructions. LFO AUTO CHANGE
behaves exactly as stock, on or off. In `octabam`, `octabam-verbs` and `octabam-bus`.

<!-- no-screen: The module changes how a stock routine runs, not what it does, and adds no controls or screens. -->

## What it does

With LFO AUTO CHANGE on (the default), stock reloads every track's three LFOs from the Part each time a pattern
starts, including every time a pattern loops. On a loop this happens inside the frame interrupt, on step 1's frame.
That is the longest frame of the bar and the one FRAME GUARD is most likely to skip. LFO RELOAD makes the same
reload cost about half as much, so step 1's frame ends 2 to 4 µs sooner. Nothing a musician sets or hears changes.

## How it works

- **Where.** A `jmp` detour at `0x40009ec8` in the pattern-change Part apply `0x40009e00(bank, p)`. That is the first
  instruction of the LFO loop, after stock's own `tst.b 0x80000050` / `beq.w 0x4000a138`, so the module runs only
  when LFO AUTO CHANGE is on. DIRECT JUMP KYOTI holds the `tst.b` itself (`dj_lfoq`), and VARISPEED and VERB PARTS
  hook the routine's entry and `0x40009e10`. None of these spans overlap. The module returns to `0x4000a138`
  (stock's two sys posts), with d5 and d6 (the Part and bank) unchanged.
- **What.** For each of 8 audio and 8 MIDI tracks and each of its 3 LFOs whose TRIG byte is 0, it makes the stock
  writes: the speed and depth bytes, the wave, the multiplier and start bytes, the phase and slide longs, and, for a
  designed wave (wave > 10), the design's 16 steps and its word. The working Part is `0x400e21e0 + bank·0x9b340 +
  p·0x18b2`; every address and stride is stock's own. The stock loop recomputes each address from the track and LFO
  numbers on every pass. This one walks pointers, one LFO at a time, unrolled per track.
- **Proof.** `tools/verify/verify_lfo_reload.py` runs stock's loop and the module from the same randomised memory
  (80 cases, every bank and Part), and requires every byte afterwards to match.
