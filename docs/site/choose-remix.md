# Choose a Remix

A **remix** is one ready-made set of features, built into a single firmware
image. Octabam %VERSION% has three, and they share most of their features. They
differ in their effects, so choose by the effects you want.

| | Octabam | Octabam Verbs | Octabam Bus |
|---|---|---|---|
| **Choose it if** | You want new features and every stock effect | You want VERBERATION and extra effects, and can do without the stock reverbs | You want one delay and one reverb shared by all tracks |
| **Stock effects** | All 14 | 11: all but the three reverbs | DELAY only |
| **Reverb** | PLATE REV, SPRING REV, DARK REV | [VERBERATION](reference/manual/effects/verberation.md) | [Bus Reverb](reference/manual/bus/busverb.md), with a send from every track |
| **Delay** | Stock DELAY | Stock DELAY | [Bus Delay](reference/manual/bus/busdelay.md), with a send from every track, and stock DELAY |
| **[SPECTRUM](reference/manual/effects/spectrum.md), [CHARACTER](reference/manual/effects/character.md), [MODULATION](reference/manual/effects/modulation.md)** | FX1 and FX2 | FX1 and FX2 | FX1 |
| **[SHATTER](reference/manual/effects/shatter.md), [COMPRESSOR side-chain](reference/manual/effects/sidechain-compressor.md)** | Yes | Yes | No |
| **[VIBRATO](reference/manual/effects/vibrato.md), [TRANSIENT](reference/manual/effects/transient.md), [RESONATOR](reference/manual/effects/resonator.md)** | No | Yes | No |
| **[MIDI loopback](reference/manual/midi-usb/midi-loopback.md)** | Yes | Yes | No |

If you are not sure, take **Octabam**. You can change later: a project from one
of the three opens in the others ([what changes](#moving-a-project-between-remixes)).

**Next:** [build and install it](web-builder.md).

## What all three have

- **Sounds and Parts:** 255 [Kits](reference/manual/parts/kits.md) per project,
  [Morph](reference/manual/parts/morph.md), and parameter and scene locks on
  [effect page 2](reference/manual/parts/plocks-p2.md).
- **Scenes:** [MIDI scenes](reference/manual/parts/midi-scenes.md) and
  [Apply Scene](reference/manual/parts/apply-scene.md).
- **Machines:** [OCTA-303](reference/manual/machines/octa303.md),
  [WAVE](reference/manual/machines/wavecf.md) and
  [CX OSC](reference/manual/machines/cxosc.md).
- **Sequencer:** [SEQ](reference/manual/sequencer/seq.md) for rhythms and
  melodies, [Track Patterns](reference/manual/sequencer/trackpatterns.md),
  [Direct Jump](reference/manual/sequencer/direct-jump-kyoti.md) and
  [Pattern Mute](reference/manual/sequencer/pattern-mute.md).
- **Sampling:** [Lazy Chop](reference/manual/sampling/lazy-chop.md) and
  [stem recording](reference/manual/sampling/stems.md) to the card.
- **Computer and MIDI:** [USB audio and MIDI](reference/manual/midi-usb/usb.md),
  [scales](reference/manual/midi-usb/scales.md) and
  [chords](reference/manual/midi-usb/chords.md).
- **Tools:** [BRAIN](reference/manual/brain/index.md) for templates, settings and
  switching images, [SCOPE](reference/manual/utilities/scope.md) and
  [TUNER](reference/manual/utilities/tuner.md).

The manual has [every feature, remix by remix](reference/manual/index.md#which-remix-has-what).

## Octabam

SPECTRUM, CHARACTER, MODULATION, SHATTER and COMPRESSOR's side-chain load when a
track first uses them. The track plays dry for about 25 ms while an effect
loads. A pattern change that adds or removes a loaded effect on all eight tracks
is silent for about 0.34 s
([effect loader](reference/manual/inside.md#effect-loader-sender)).

A loaded effect and a stock reverb can need the same memory. The menu then
refuses the second one and shows a warning.

!!! warning "Known fault: DARK REV while MODULATION is loaded"
    The sound can stop if a program change puts DARK REV on several tracks while
    MODULATION is loaded, and you then press PLAY. MODULATION stays loaded for 10
    seconds after the last track stops using it. The panel and USB still answer,
    and a power-cycle clears it. Avoid DARK REV on several tracks in a song that
    uses MODULATION. Octabam Verbs and Octabam Bus do not have this fault.

??? note "Everything in Octabam, with authors"

    --8<-- "reference/_remix-octabam.md"

## Octabam Verbs

This is Octabam with [VERBERATION](reference/manual/effects/verberation.md) in
place of the three stock reverbs. VERBERATION covers rooms, plates, large halls
and a gated 80s sound, and runs on any track's FX2 alongside any other effect.

VIBRATO, TRANSIENT and RESONATOR are always loaded. The other new effects load
when a track first uses them, as in Octabam.

??? note "Everything in Octabam Verbs, with authors"

    --8<-- "reference/_remix-octabam-verbs.md"

## Octabam Bus

One delay and one reverb run outside the tracks, and every track has its own
send to each. You set the sends and edit both effects in the
[TEMPO window](reference/manual/bus/tempo-bus.md), by MIDI CC, or with the FX2
[SEND](reference/manual/bus/tempo-bus.md#send-effect) effect. They play into MAIN, or into T8's
input when MASTER TRACK is on.

The bus takes the memory of 13 stock effects. FX1 has SPECTRUM, CHARACTER and
MODULATION, and FX2 has SEND and the stock DELAY.

The bus settings belong to the Part and travel with its Kit. Use SAVE PROJECT
before powering off to save both.

??? note "Everything in Octabam Bus, with authors"

    --8<-- "reference/_remix-octabam-bus.md"

## Moving a project between remixes

- **To Octabam Verbs:** each stock reverb becomes VERBERATION in the nearest
  mode, with the nearest settings. Going back turns it into the nearest stock
  reverb. Trig locks and scene locks keep their values, so check any on TIME.
- **To Octabam Bus:** a track with an effect this remix lacks plays dry and shows
  NONE. The effect and its settings return when you go back.
- **Kits** load in all three and keep their bus settings.

## More choices

Contributors share their own selections as
[Community Remixes](reference/community.md), and you can
[make your own](own-remix.md).
