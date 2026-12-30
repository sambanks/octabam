# `test/delay-ring-reclaim`

Test remix for [`DELAY RING RECLAIM`](../../../modules/delay-ring-reclaim/README.md): the full `octabam-bus` selection with `DELAY RING RECLAIM` replacing `DELAY REST`.

For a rig whose tracks 1–7 feed the DSP bus via `SEND` and leave stock Echo Freeze `DELAY` (`0x08`) to track 8 (`octabam-bus` itself lets any track have it), `DELAY RING RECLAIM` reclaims tracks 1–7's `9,879,296`-byte (`9.42 MiB`) ColdFire delay-ring SDRAM (`0x47502c10..0x47e6eb10`), skips their boot clear and per-frame eDMA transfers from frame 0, and lets `STEM REC` place its `8 MiB` streaming ring there instead of reserving `1,366` pages from the sample arena.
