MASTERLESS PICKUP lets all 8 Pickup machines record, loop, and overdub at
completely independent lengths without ever changing Master Tempo or locking
tracks to a Master Pickup loop.

## Access

Toggle live at **MAIN MENU > BRAIN > SETTINGS > MASTERLESS PICKUP > ENABLED**
(default: **ON**, saved per card).

## Operation

| setting | what it does |
|---|---|
| **ENABLED = ON** | Every Pickup track records and loops at its own length; Master Tempo stays locked; no Master/Slave crowning; no `P%d DUB ABORTED` errors on mismatched loop lengths |
| **ENABLED = OFF** | Stock Octatrack Master/Slave Pickup behavior |

For free-length unquantized looping on a Pickup track, set `REC SETUP 1`
`RLEN = MAX` and `TRIG = ONE2`, then press **[REC]** to start and **[REC]**
again to close and loop. Each recorded Pickup slot is stamped with the current
Master Tempo so playback starts at 1.000× speed and per-track `TSTR` works
normally if you change BPM later.

## Limits

- Only affects Pickup machines; Flex, Static, Thru, and Neighbor tracks are
  untouched.
- Because no Pickup track is crowned Master, Pickup tracks do not sync their
  loop lengths to each other's multipliers (each loops independently at its own
  recorded length).
