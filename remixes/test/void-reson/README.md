# void-reson

Test carrier for VOID, RESONATOR and KEYBUS on one image. PHASER is off the
chooser so its words host placement; VOID still harvests PLATE REV and SPRING REV.

`verify_void_reson_stack.py` (on the VOID module) refuses a build where either
effect is missing from the DSP layout. Personal **cx-vres** stacks add ColdFire
modules on the same FX placement pattern; RESONATOR at priority **17** is required
there and is kept on branch `ilia`, not in this upstream PR (TRANSIENT keeps 17 on
octabam-verbs).