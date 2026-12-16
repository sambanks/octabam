# CF CALIB — the unit's price of each ColdFire memory class

Measurement only, never in a user remix. One DRAM unit runs one of ten small
kernels in every frame interrupt and times it on DMA timer 3 with the
interrupt mask at 7. Each kernel is 32 operations of one class: register
adds, taken forward branches, cache-hit loads, loads and stores that miss the
data cache, sequential loads over missed lines, uncached loads and stores,
on-chip SRAM loads. The port charges every kernel the same, one step an
instruction; the unit's time for each is the price that class really costs.
The kernels add a few µs to a frame.

## Use

1. `make rmx REMIX=cfm-cal RMX="CFM CAL"`, copy `out/CFM CAL.RMX` to
   `/BRAIN/REMIXES/` and switch to it (`tools/hw/ot_card.py boot "CFM CAL.RMX"`).
   No project needs to play.
2. `python3 tools/hw/cf_calib.py --for 30 --log cal.jsonl` prints a table every
   5 s and one for the whole run: ns and core cycles per operation, and how far
   off the port is for each class.
3. CFM CAL carries neither REMIX SWITCH nor REMOTE. To leave it, power-cycle
   holding FUNC and choose EXIT in the STARTUP MENU (the flashed image boots),
   then switch as usual.

`tools/hw/cf_calib.py --decode HEX` reads 64 bytes of `DL_DIAG` dumped under
the port, where every kernel reads 24 ticks.

The prices and what they explain are in
[`docs/firmware/CHIP.md`](../../docs/firmware/CHIP.md) "ColdFire memory
classes, priced"; `ot_emu_cost --cf-cost` applies them
([`tools/emu/README.md`](../../tools/emu/README.md)).

## How it works

`calib.s` takes the frame interrupt's `jsr 0x40004bd4` (`0x4000d0e4`), runs
one kernel, puts every register back and jumps on. Results go to `DL_DIAG`
(USB vendor request `0xc0/0x57`, block 3, 16 longs; DLPUMP's block, so the
two conflict): longs 0-9 each kernel's tick sum, longs 10-14 the minimums two
to a long, long 15 the rounds. The miss kernels push their lines out with
`cpushl` (untimed) first; the uncached kernels use the same buffer through the
`+0x08000000` alias.
