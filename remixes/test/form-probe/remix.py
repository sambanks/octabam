"""FORM PROBE on FX1 beside the stock effects: PLATE REV and SPRING REV give up their words, and EQUALIZER's id is the probe's.

A measurement instrument for one hardware run (modules/formprobe/README.md): it runs single DSP
instructions from known states and reports the results in the audio of the track it sits on; USB carries
the tracks (16 channels, PRE) to the host, which is where the report is read."""
from remix.schema import Evidence, Level, Remix
from remix import stock
REMIX = Remix(family="effects", evidence=(Evidence(Level.EMULATOR),),
              name="form-probe", doc="FORM PROBE on FX1 and USB audio out (TRACKS) beside the stock effects (all but EQUALIZER, whose id it takes, and PLATE REV and SPRING REV, whose words it takes).",
              modules=("USB", "FORM PROBE",
                       *stock.effects("EQUALIZER", "PLATE REV", "SPRING REV")),
              fx1=("FORM PROBE",
                   *stock.fx1_effects("EQUALIZER")),
              fallback="NONE",
              settings={("octabam.usb", "TRACKS"): "PRE", ("octabam.usb", "MAIN"): 0,
                        ("octabam.usb", "CUE"): 0, ("octabam.usb", "MASTER"): 0,
                        ("octabam.usb", "IN"): "OFF"})
