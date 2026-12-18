# Bus controls per Part

This fixture pairs AUX CONTROL
with the two bus engines, AUX RETURNS, AUX FRAME, TEMPO BUS and STORE. Use a
project with DELAY SERVER on T1 FX2, REVERB SERVER on T5 FX2 and SEND on the
other tracks.

Run `python3 tools/verify/verify_aux_control.py aux-control` to edit the
buses in TEMPO, change Parts and reload the written card on both DSP cores.
Under a remix that carries CC MAP, the gate also sends every bus CC and checks
the four DSP pages.
