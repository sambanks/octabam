# `sc-mute-key` -- SC MUTE KEY with SIDECHAIN_COMPRESSOR

SIDECHAIN_COMPRESSOR, SC MUTE KEY and BRAIN (which holds SC MUTE KEY's setting), with the stock effects less SPRING REV.

## What is in it

- **SC MUTE KEY** -- [`modules/sc-mute-key/README.md`](../../../modules/sc-mute-key/README.md). BRAIN > SETTINGS > SC MUTE KEY > MUTE STOPS: on, a muted KEY track stops keying the compressor.
- **SIDECHAIN_COMPRESSOR** -- [`modules/sidechain-compressor/README.md`](../../../modules/sidechain-compressor/README.md), in COMPRESSOR's row.
- **BRAIN** -- [`modules/brain/README.md`](../../../modules/brain/README.md).
- 13 of the 14 stock FX2 effects. SPRING REV gives up its words for SIDECHAIN_COMPRESSOR's DSP section.

## Build

```bash
make image REMIX=sc-mute-key BUILD=1
```

`make check REMIX=sc-mute-key` runs every gate first, `verify_sc_mute_key` among them.
