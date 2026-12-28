This module trims the CPU time of every frame in which a note starts. For each
new trig, the stock firmware walks its list of parameter locks twice, once to
put back the values the last trig locked and once to apply the new trig's
locks. Each walk visits all 32 parameters. The module visits only the locked
ones, and does nothing for a trig with no locks. Locks play and go back to the
Part's values exactly as in stock. Nothing changes in how the unit sounds or
behaves, and it adds no panel controls.
