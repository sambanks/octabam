- **Sample playback** (`modules/cxosc`, `modules/octa303`, `modules/wavecf`,
  `modules/recorder-loop-fix`) uses less ColdFire time. The synths spend
  less time passing sample tracks to the next renderer. Recorder playback
  checks for a missing final sample only when a fetch finds no block.
