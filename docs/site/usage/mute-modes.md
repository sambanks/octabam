MUTE MODES lets you choose how muted or soloed-out audio tracks behave. The
default setting, OT, matches stock firmware.

## Access

Open PERSONALIZE > MUTE MODE, on the second row after PREVIEW WITHOUT FX. The
setting survives a power cycle.

## Modes

| Mode | What happens |
|---|---|
| OT | stock behavior: instant cut after the FX |
| OTFX | dry sound cuts, FX tails ring out, and the sequencer keeps running |
| OTFX-T | same as OTFX, with new trigs suppressed |
| DT-T | sounding note plays out on its amp envelope, with new trigs suppressed |

In OTFX-T and DT-T a muted track's trigs are ignored completely: they make no
sound and change nothing on a note that is still ringing, parameter locks
included, so a DT-T tail keeps the pitch of the last step it played.

## THRU, PICKUP and NEIGHBOR tracks

- A THRU or PICKUP track never stops by itself, so OTFX-T and DT-T give it
  OTFX's cut: the dry sound drops, its FX tails ring, and unmuting brings it
  back at once.
- A NEIGHBOR chain mutes as on stock firmware: mute its last track and the
  whole chain follows MUTE MODE. Muting an earlier track of the chain does
  nothing.

## Notes

- A muted track used as a COMPRESSOR KEY continues feeding the compressor as
  on stock firmware, including SIDECHAIN COMPRESSOR when installed, unless its
  [MUTE STOPS](sidechain-compressor.md#a-muted-key-track-mute-stops) setting
  is on. Such a
  track, or a NEIGHBOR chain with one in it, mutes with OT's cut in every mode,
  so its FX tails stop with it.
- If a track is already muted when you switch MUTE MODE away from OT, it keeps
  OT's cut until you unmute it, so any note triggered while muted under OT is
  never heard.
- **OTFX** and **OTFX-T** let ordinary FX tails ring on a muted track. **VOID**
  is different: it can keep generating noise from a **KEY** track while the VOID
  track is muted, so VOID restores the post-FX cut on that track in every mode.
  See the **VOID** manual under **Muting and MUTE MODES**.
