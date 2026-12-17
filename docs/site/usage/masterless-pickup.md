MASTERLESS PICKUP lets all 8 Pickup machines record, loop, and overdub at
completely independent lengths without ever changing Master Tempo or locking
tracks to a Master Pickup loop.

## Access

Toggle live at **MAIN MENU > BRAIN > SETTINGS > MASTERLESS PICKUP > ENABLED**
(default: **ON**, saved per card).

![BRAIN > SETTINGS: MASTERLESS PICKUP > ENABLED, on by default.](../../img/masterless-pickup/setting.png)

## Operation

| setting | what it does |
|---|---|
| **ENABLED = ON** | Every Pickup track records and loops at its own length; Master Tempo stays locked; no Master/Slave crowning; no `P%d DUB ABORTED` errors on mismatched loop lengths |
| **ENABLED = OFF** | Stock Octatrack Master/Slave Pickup behavior |

For free-length unquantized looping on a Pickup track, set `REC SETUP 1`
`RLEN = MAX` and `TRIG = ONE2`, then press **[REC1]** to start and **[REC2]**
to close and loop immediately. Each recorded Pickup slot is stamped with the
current Master Tempo so playback starts at 1.000× speed and per-track `TSTR`
(`AUTO`/`NORM`/`BEAT`) stretches smoothly if you change BPM later. To disable
timestretch on a Pickup buffer, leave `TSTR` on `AUTO` and set **TIMESTRETCH =
OFF** in **AED > ATTR**.

Flipping `ENABLED` live while Pickup loops are playing never interrupts running
loops mid-bar: toggling **OFF → ON** clears any existing Master Pickup state on
the next Pickup playback start or stop without changing the current tempo, and
toggling **ON → OFF** restores stock Master crowning and tempo calculation on
the next Pickup record or playback start.

## Limits

- Only affects Pickup machines; Flex, Static, Thru, and Neighbor tracks are
  untouched.
- Because no Pickup track is crowned Master, Pickup tracks do not sync their
  loop lengths to each other's multipliers (each loops independently at its own
  recorded length).
