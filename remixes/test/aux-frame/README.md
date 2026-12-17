# Frame-scheduled bus effects

Select SEND on T2 FX2 and raise DEL and REV. T1 and T5 can have FILTER
or SEND. See [AUX FRAME](../../../modules/aux-frame/README.md) for the
available controls and the routing of older projects.

The gate `python3 tools/verify/verify_aux_frame.py` compares the stereo
returns with T1 and T5 present and absent. The tempo gate
`python3 tools/verify/verify_tempo.py aux-frame` times the delay at the
mixer output.
