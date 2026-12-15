# CF STOPWATCH — five frame-interrupt calls timed

Measurement only, never in a user remix. Wraps five calls the frame
interrupt makes and keeps the count, sum and longest of each call's time on
DMA timer 3: the FLEX renderer (every call in a frame, summed) and the
frame interrupt's jsr to `0x4001c9b0`, `0x400208d4`, `0x40004db8` and
`0x40004bd4`. `tools/hw/cf_stopwatch.py` reads it over USB and shows what
the five leave of the frame interrupt's mean as REST.

## Use

```bash
make rmx REMIX=cfm-swf RMX="CFM SWF"
python3 tools/hw/cf_stopwatch.py --for 20 --log run.jsonl
```

A slot's time includes any interrupt that nests inside the call.
