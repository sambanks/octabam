# `part-sram` — PART SRAM

Every frame costs the ColdFire a little less. Nothing on the panel changes
and the sound is the same.

`Kind.CF_PATCH`: one asserted poke, no code, no setting.

## How it works

The frame interrupt's per-track dispatcher (`0x4000d2a0`,
`docs/firmware/RECORDER.md`) calls `0x400068e4` twice a track, 16 times a
frame. The call's first load is the current Part:

```
400068f0: mvz.b 0x100b14cf,%d0     ; CS1
```

CS1 is slow: a read costs about half a microsecond on a MKII. Stock keeps
the same byte in on-chip SRAM at `0x80000003`, and most of its readers use
that copy. PART SRAM changes the operand:

```
400068f0: mvz.b 0x80000003,%d0     ; SRAM
```

It is the same instruction with the same flags. The result is the same
whenever the two copies hold the same byte, and stock writes them together:

| stock code | what it writes |
|---|---|
| `0x40062142`, `0x400621e2`, `0x40087ea6` | one register to SRAM, then to CS1 in the next instruction (Part changes) |
| `0x4001fb3c` (boot), `0x40025ada` (reset) | the CS1 globals `0x100b14cc..0x100b14e1` copied to SRAM `0x80000000` as one block |
| `0x40025aaa` (reset) | CS1 cleared, then copied to SRAM by the line above |

`tools/verify/verify_part_sram.py` finds every absolute store to either
address in the stock image and fails on one this table does not name.

## Limits

- The power-up validator (`0x4000fda8`, called by `0x40025770`) clamps a
  CS1 Part past 3 to 3 and leaves SRAM as it was. Only a corrupt battery
  block holds such a Part. Stock's other readers of the current Part read
  SRAM, so they see the unclamped byte too.
- If a frame interrupt lands between a Part change's two stores, this call
  sees the new Part one call earlier than stock did.
