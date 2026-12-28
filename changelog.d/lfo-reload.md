- **LFO RELOAD** (`modules/lfo-reload`, in `octabam`, `octabam-verbs` and `octabam-bus`): the stock LFO AUTO CHANGE
  reload at each pattern start makes the same writes in about half the instructions. Step 1's frame, the one most
  likely to be skipped, ends 2 to 4 µs sooner. Nothing you set or hear changes.
