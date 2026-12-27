# machines-coexistence (test remix)

Four [MACHINES](../../../modules/machines/README.md) clients — DRUMMER, WAVE CF, OCTA303 and SAWWW — share a nine-row scrolling machine list on `mc_pb_table` in DRAM beside [GRANULAR](../../../modules/granular/README.md), SCALE QUANTIZER and USB MIDI TRACKS, with [HOOKS](../../../modules/hooks/README.md) chaining the FLEX/STATIC kind-table renderers, command-byte retrig, CHROMATIC pitch, paste guard and tab glyphs (`D`, `W`, `O`, `S`).

`tools/verify/verify_machines_coexistence.py`, `modules/machines/verify.py machines-coexistence` and
`tools/verify/verify_hooks.py machines-coexistence` check it after `make bus REMIX=machines-coexistence`.
