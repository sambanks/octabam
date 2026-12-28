- **LOCK SKIP** (new, in every remix): a trig with no parameter locks skips stock's
  lock restore and apply loops, so a frame where notes start spends less ColdFire
  time. PLOCKS P2 skips its own apply loop when the trig has no page-2 locks.
- **LFO REST** (new, in every remix): an LFO at depth 0 with nothing to retrigger it
  skips its waveform, so every frame spends less ColdFire time with idle LFOs.
