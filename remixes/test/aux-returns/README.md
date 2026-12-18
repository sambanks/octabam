# Independent mixer returns

This fixture pairs [AUX RETURNS](../../../modules/aux-returns/README.md)
with the two bus engines and SEND. Use a project with DELAY SERVER on
T1 FX2, REVERB SERVER on T5 FX2 and SEND on the other tracks.

Run `python3 tools/verify/verify_aux_returns.py` to compare both linked
mixer hooks with the original engines' wet streams. The gate also checks
the host tracks' dry audio with whole and split blocks.
