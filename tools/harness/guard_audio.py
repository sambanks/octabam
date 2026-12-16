#!/usr/bin/env python3
"""Inspect suspected 16-sample blocks in ot_emu --audio-out core 0 captures."""

import argparse
import io
import re
import wave


BLOCK = 16
CHANNELS = 8
WIDTH = 3
RATE = 44100
CONTEXT = 4
# The ESAI sink de-rotates the physical slots to ring words before capture.
OUTPUTS = (("MAIN L", 2), ("MAIN R", 3), ("CUE L", 4), ("CUE R", 5))


def inspect(capture, sample, outputs=OUTPUTS):
    """Read the suspect block, up to two earlier blocks, and its exit samples."""
    length = capture.getnframes()
    if sample < 0 or sample + BLOCK > length:
        raise ValueError(f"sample {sample} needs a complete {BLOCK}-sample block in {length} WAV frames")

    first = max(0, sample - 2 * BLOCK)
    stop = min(length, sample + BLOCK + CONTEXT)
    capture.setpos(first)
    raw = capture.readframes(stop - first)
    stride = CHANNELS * WIDTH
    if len(raw) != (stop - first) * stride:
        raise ValueError(f"truncated WAV data around sample {sample}")

    index = sample - first
    lines = [f"WAV frames {sample}–{sample + BLOCK - 1} (signed 24-bit PCM counts)"]
    for name, channel in outputs:
        words = [int.from_bytes(raw[i:i + WIDTH], "little", signed=True)
                 for i in range(channel * WIDTH, len(raw), stride)]
        before = words[max(0, index - CONTEXT):index]
        block = words[index:index + BLOCK]
        after = words[index + BLOCK:]
        entry = f"{block[0] - before[-1]:+d}" if before else "unavailable"
        exit_ = f"{after[0] - block[-1]:+d}" if after else "unavailable"
        lines.append(f"  {name}   before {before} | suspect {block} | after {after}")
        lines.append(f"    Boundary jumps   entry {entry}, exit {exit_}")
        lines.extend(f"    {line}" for line in compare(words, index, block))
    return "\n".join(lines)


def delayed_blocks(lines):
    """Use the TX callback offsets. ColdFire IRQ and DSP bank counters start at different times."""
    pending_bank = None
    remaining = 0
    for line in lines:
        if not remaining and line.startswith("ftr pc=073 "):
            fields = dict(item.split("=") for item in line.split()[1:])
            pending_bank = int(fields["bank"])
        elif line.startswith("ftrdelay "):
            if pending_bank is None:
                raise ValueError("no bank announcement before the delayed interrupt")
            remaining = 3
        elif remaining and line.startswith("ftrout "):
            fields = dict(item.split("=") for item in line.split()[1:])
            bank = int(fields["bank"])
            if bank != pending_bank:
                raise ValueError("output bank does not match the expected DMA phase")
            yield bank, int(fields["main"]), int(fields["cue"])
            remaining -= 1
            if not remaining:
                return
            pending_bank = 1 - bank
    raise ValueError("need a delayed interrupt and three output blocks in a lockstep frame trace")


def compare(words, index, block):
    """Report observable equality, including when silence makes it ambiguous."""
    comparisons = []
    exact = []
    partial = False
    for distance in (BLOCK, 2 * BLOCK):
        if index < distance:
            comparisons.append(f"-{distance} samples   reference unavailable")
            continue

        earlier = words[index - distance:index - distance + BLOCK]
        matched = [offset for offset, (now, prior) in enumerate(zip(block, earlier)) if now == prior]
        nonzero = [offset for offset in matched if block[offset]]
        comparisons.append(f"-{distance} samples   {len(matched)}/{BLOCK} equal, "
                           f"nonzero matches at block offsets {nonzero}")
        if len(matched) == BLOCK:
            exact.append(distance)
        elif nonzero:
            partial = True

    zeros = block.count(0)
    if zeros == BLOCK:
        summary = "Silent block. Equal zero samples give no evidence of reuse."
    elif exact and len(set(block)) == 1:
        summary = "Exact equality on a constant signal. Reuse is ambiguous."
    elif len(exact) == 2:
        summary = "Both references match exactly. Source is ambiguous."
    elif exact:
        summary = f"Exact match at -{exact[0]} samples. Equality alone leaves the cause open."
    elif partial:
        summary = "Partial nonzero matches. Reuse is ambiguous."
    elif index >= BLOCK:
        summary = "Available references have no nonzero matches."
    else:
        summary = "Earlier blocks are unavailable."
    return [*comparisons, f"Zeros   {zeros}/{BLOCK}. {summary}"]


def validate(capture):
    if (capture.getnchannels(), capture.getsampwidth(), capture.getframerate()) != (CHANNELS, WIDTH, RATE):
        raise ValueError("expected an ot_emu --audio-out WAV with 8 channels of 24-bit PCM at 44100 Hz")


def selftest():
    """Exercise the capture format, signed decoding, and distinct observations per channel."""
    trace = ["ftr pc=073 bank=1 frame=97", "ftrdelay irq=96",
             "ftrout bank=1 main=32 cue=33", "ftrout bank=0 main=48 cue=49",
             "ftrout bank=1 main=64 cue=65"]
    assert list(delayed_blocks(trace)) == [(1, 32, 33), (0, 48, 49), (1, 64, 65)]
    data = io.BytesIO()
    with wave.open(data, "wb") as capture:
        capture.setparams((CHANNELS, WIDTH, RATE, 0, "NONE", "not compressed"))
        frames = bytearray()
        for sample in range(4 * BLOCK):
            block, offset = divmod(sample, BLOCK)
            main_l, main_r = sample - 50, sample + 100
            cue_l, cue_r = sample + 200, sample + 300
            if block == 2:
                main_l -= 2 * BLOCK  # Full match at a 32-sample lag.
                main_r -= BLOCK      # Full match to the immediately preceding block.
                cue_l = 0
                if offset < 4:
                    cue_r -= BLOCK   # Partial matches with an active remainder.
            words = (11, 12, main_l, main_r, cue_l, cue_r, 16, 17)
            frames.extend(b"".join(word.to_bytes(WIDTH, "little", signed=True) for word in words))
        capture.writeframes(frames)

    data.seek(0)
    with wave.open(data, "rb") as capture:
        validate(capture)
        report = inspect(capture, 2 * BLOCK)
        _, main_l, main_r, cue_l, cue_r = re.split(r"\n  (?:MAIN|CUE) [LR]   ", report)
        assert "before [-22, -21, -20, -19] | suspect [-50, -49" in main_l
        assert "Boundary jumps   entry -31, exit +33" in main_l
        assert "Exact match at -32 samples" in main_l
        assert "Exact match at -16 samples" in main_r
        assert "Zeros   16/16. Silent block" in cue_l
        assert "4/16 equal, nonzero matches at block offsets [0, 1, 2, 3]" in cue_r
        assert "Partial nonzero matches. Reuse is ambiguous." in cue_r
        assert "Boundary jumps   entry unavailable" in inspect(capture, 0)
        assert "exit unavailable" in inspect(capture, 3 * BLOCK)
        for outside in (-1, 3 * BLOCK + 1):
            try:
                inspect(capture, outside)
            except ValueError:
                continue
            raise AssertionError(f"accepted out-of-range sample {outside}")

    repeating = list(range(1, BLOCK + 1))
    assert "Both references match exactly" in compare(repeating * 3, 2 * BLOCK, repeating)[-1]
    constant = [120] * BLOCK
    assert "constant signal" in compare(constant * 2, BLOCK, constant)[-1]
    print("PASS guard_audio selftest")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", nargs="?", help="ot_emu --audio-out PREFIX_core0.wav")
    offsets = parser.add_mutually_exclusive_group()
    offsets.add_argument("--sample", action="append", type=int, metavar="OFFSET",
                         help="zero-based WAV frame where the suspect block starts (repeatable)")
    offsets.add_argument("--trace", help="lockstep OT_DSP_FRAMETRACE log with one OT_FRAME_DELAY")
    parser.add_argument("--selftest", action="store_true", help="test against a synthetic ESAI WAV")
    args = parser.parse_args()
    if args.selftest:
        if args.wav or args.sample or args.trace:
            parser.error("--selftest takes no other arguments")
        selftest()
        return
    if args.wav is None or not (args.sample or args.trace):
        parser.error("provide a WAV and --trace or --sample")

    try:
        with wave.open(args.wav, "rb") as capture:
            validate(capture)
            reports = [inspect(capture, sample) for sample in args.sample or []]
            if args.trace:
                with open(args.trace) as lines:
                    for bank, main_sample, cue_sample in delayed_blocks(lines):
                        reports.append(f"Output bank {bank}\n" + inspect(capture, main_sample, OUTPUTS[:2])
                                       + "\n" + inspect(capture, cue_sample, OUTPUTS[2:]))
    except (ValueError, EOFError, OSError, wave.Error) as exc:
        parser.error(f"{args.wav}   {exc or 'incomplete WAV header'}")
    print("\n\n".join(reports))


if __name__ == "__main__":
    main()
