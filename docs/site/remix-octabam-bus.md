# Octabam Bus v0.7.3

Octabam Bus adds a shared delay and reverb bus to Octabam's core features.
Every feature is documented in the [Octabam Manual](reference/manual/index.md);
this page summarizes what differs from the standard Octabam remix.

SCOPE is included by default. Hold **[DOWN]** and press **[TEMPO]** to open
OSC, XY, or ALL views of track audio.

## The bus

The delay and reverb run on their own stereo returns, off any track. Every
track sends to them with its own DEL and REV send, from the
[TEMPO window](reference/manual/bus/tempo-bus.md) or by MIDI CC, or with the
FX2 [SEND](reference/manual/bus/send.md) effect. The returns play into MAIN, or
into T8's input with MASTER TRACK on.

- TEMPO edits the delay and reverb engines. Press TEMPO again for the mixer
  page with the sixteen sends and a PRE or POST tap for each bus; NO closes
  the window. The values belong to the bank and Part and travel
  with their Kit.
- Hold a scene and turn a control in TEMPO to lock it to that scene.
- The same 37 controls take CCs on the BUS channel, set in PROJECT > MIDI >
  CHANNELS (OFF, 1-16 or AUTO). With AUDIO CC OUT on, the controller receives
  the Part's values.
- Any track's FX2 can be changed to the stock DELAY and back.

The CC table and the limits are in the
[octabam-bus README](https://github.com/sambanks/octabam/blob/main/remixes/octabam-bus/README.md).

## What the bus costs

To make room in DSP memory for the bus engines, the 13 stock effects other than
DELAY are removed. FX1 provides NONE,
[SPECTRUM](reference/manual/effects/spectrum.md),
[CHARACTER](reference/manual/effects/character.md), and
[MODULATION](reference/manual/effects/modulation.md), and the stock reverbs are
not available. SHATTER, the sidechain compressor and MIDI loopback are also
omitted. All other features listed under
[Octabam](remix-octabam.md#what-else-you-get) are included.

## Projects from the other remixes

A project from Octabam or Octabam Verbs keeps everything it holds. A track with
an effect this remix lacks plays dry and shows NONE; its effect and settings are
there again when you go back. Kits keep their bus settings in all three remixes.

## Install

1. **Back up your CF card.** KITS writes a `kits.work` file into every project
   it loads.
2. Open [Build and Install](web-builder.md) and select **octabam-bus**.
3. Follow [Install the image](web-builder.md#install-the-image).
4. Use SAVE PROJECT before powering off to save the bus settings and Kits
   together.
5. To return to stock OS, see [Safety and Recovery](safety.md).

## Everything in the image

??? note "Full list of features and authors"

    --8<-- "reference/_remix-octabam-bus.md"
