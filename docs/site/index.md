# ilia · octabam

One Octatrack image for live sampling and sound design:
[ilia-all](web-builder.md). It ships
[Complex Oscillator](reference/modules/cxosc.md) (panel **CX OSC**),
[Void](reference/modules/void.md),
[SHATTER](reference/modules/shatter.md),
[Resonator](reference/modules/resonator.md), and COMPRESSOR's
side-chain (Kyoti), plus the community CORE stack and the stock FX listed
below. KEYBUS and LOAD METER are omitted so resident SIDECHAIN owns those
dispatcher taps. VOID does not need KEYBUS.

Built with [octabam](https://sambanks.github.io/octabam/) from your own
OS 1.40C. This site is the builder and the fork-module notes. The general
manual, safety and FAQ stay upstream.

[**Build an image →**](web-builder.md)
· [What's in ilia-all](#whats-in-ilia-all)
· [Credits](#credits)
· [Upstream manual](https://sambanks.github.io/octabam/)
· [Safety & FAQ](https://sambanks.github.io/octabam/safety.html)

Unofficial community firmware. Not made, endorsed or supported by Elektron.

## What's in ilia-all

**ilia-all** is the only web build. No remix picker. The lists below are
generated from the remix and the module manifests.

--8<-- "reference/_builder-modules.md"

[Build](web-builder.md) flashes a `.bin` / `.syx`, or boots an `.RMX` on a
unit that already runs octabam.

## Why CX OSC

- **Complex Oscillator** is a local two-operator FM machine with a sine
  wavefolder, derived from Tim's FM SYNTH engine. It takes the machine-list
  seat that SYNTH MACHINE would use, so this image ships CX OSC only.
- **Scope** overlays TUNER's **`[DOWN]` + `[TEMPO]`** entry when both are
  present. TUNER remains Tim's.
- Everything else in CORE (Kits, scenes, USB, Kyoti workflow modules,
  and the rest in [Credits](#credits)) is still those authors' work.

## Credits

Same modules as above, grouped by author. URLs come from each
module's `manifest.py`.

--8<-- "reference/_credits-shipped.md"
