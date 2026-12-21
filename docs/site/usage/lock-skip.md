This module trims the CPU time of every frame in which a note starts. For each
new trig, the stock firmware walks its list of parameter locks twice, once to
put back the values the last trig locked and once to apply the new trig's
locks. It does this even when neither trig has any locks. The module notices
a trig with no locks and skips both walks. A trig with locks plays exactly as
stock plays it. Nothing changes in how the unit sounds or behaves, and it adds
no panel controls.
