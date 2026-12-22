# Tape Echo on the DSP

Compare the [Tape Echo](../../../modules/tapeecho/README.md) native C voice with a DSP56300 prototype. The DSP runs the audio loop at a fixed knob setting and tempo. The experiment leaves the selectable ColdFire effect and all remixes unchanged.

## Listen

From the checkout root, use a C compiler, Python 3 with NumPy and the DSP tools built by `make setup`. The bench also accepts absolute paths in `DSP_ASM`, `DSP_HOST` and `DSP_DISASM`. It synthesizes its own input and needs no OS image.

```sh
bash tools/harness/tapeecho/benchmark.sh
```

Open `Tape-Echo-A-B.wav` in the printed directory. Each pair plays the C version first and the DSP version second. Each pair shares one gain and fade. For a DAW, align `A-original.wav`, `B-DSP.wav` and `Dry-input.wav` at zero. The dry file is the input before audition gain. All are stereo 44.1 kHz, 24-bit PCM.

| A starts | B starts | Listen for | TIME / FDBK / WOW / AGE / SYNC / MIX |
| --- | --- | --- | --- |
| 0 s | 5 s | Short repeats on keys and rim hits | 64 / 76 / 44 / 64 / FREE / 64 |
| 10 s | 17 s | Dotted quarter at 120 BPM, 750 ms | 126 / 76 / 25 / 64 / BEAT / 92 |
| 24 s | 30 s | Worn tape on sustained chords, wet only | 127 / 75 / 92 / 127 / FREE / 127 |

## How it works

`dsp.py` generates one program per setting. The DSP runs both oscillators, fractional reads, the 106 Hz high-pass filter, the TIME/AGE biquad, feedback, hiss, the record filter, interpolated saturation and the linear stereo crossfade. The sequence of 128 flutter targets repeats. The C voice continues generating new targets.

Each instance uses 32 X words and 15,808 Y words. The FX2 buffer holds 15,744 mono tape samples and 64 words of filter history. The write stride ranges from one to nine depending on the delay. A low-pass filter before decimation limits aliasing. Compensation for the filter delay keeps a dotted quarter at three seconds at 30 BPM. The dry signal stays at 44.1 kHz. At three seconds the stored tape rate drops to 4.9 kHz, so long repeats lose high frequencies.

`bench.py` assembles and disassembles the program, then runs it in `dsp_host` with memory guards. `verify.py` checks impulse timing on twelve divisions at 30, 120 and 300 BPM, dirty initialization, trigger splits, ring wrap and exact dry output on both simulated cores.

The output directory includes `timing.json` for impulse peaks, `measured.json` for wet-only comparisons and `audition.json` for listening pairs before gain and fade. Relative error is 20 log10 of RMS(B − A) divided by RMS(A), with no time or gain correction. Peak cost is the maximum executed instructions per sample in a 16-frame block.

## Live changes

A live version needs to keep the feedback tail through TIME, tempo and parameter locks. A second experiment in `probe.c` and `study.py` tests one possible history layout on the host. It packs two 12-bit samples into each 24-bit word, retaining 10,800 recent samples at 44.1 kHz and a 20,800-sample archive at 7.35 kHz. It reconstructs older samples into a full-size buffer for the C reader. See `results.json`. The DSP audition uses the single-rate tape for each preset. The packed history's DSP cost, live control transitions and hardware headroom remain open.

The DSP study and synthetic signals come from [Jannik Aßfalg’s Tape Echo study](https://github.com/repeat98/modwerk/pull/3138). The native reference is this checkout’s [cpu.c](../../../modules/tapeecho/cpu.c).
