Each LFO of each audio and MIDI track gets two more values, kept per Part.
PHS starts the waveform up to a cycle ahead, so two LFOs at one rate can
move apart. SMT makes the value glide instead of jumping, which softens a
square, a random or a ramp's reset.

## Operation

1. On a track, press LFO to show the LFO page, then press LFO again. The
   six knobs become PHS1-3 (A-C) over SMT1-3 (D-F).

   ![LFO pressed again: PHS1-3 over SMT1-3.](../../img/lfo-phase-smooth/page.png)
2. Turn A-C for PHS, 0 to 127: how far into the cycle the waveform starts,
   in 128ths. 32 is a quarter, 64 half.
3. Turn D-F for SMT, OFF or 1 to 127: how long the value takes to glide to
   where the waveform is. At 64 it covers two thirds of a jump in 93 ms,
   and the time doubles every 8 more.
4. Press LFO again, or any other page key, to go back.

The page edits the track and Part the other pages edit. Values are saved
with the project. SAVE PART, RELOAD PART, CLEAR PART and a Part copy and
paste take them with the rest of the Part, and an undo puts them back.

## Notes

- SMT is a time, not a tempo division, and is the same on audio and MIDI
  tracks. A MIDI track's LFO moves in steps of a 96th of a quarter note, so
  at 120 BPM SMT up to 31 does nothing there.
- The page closes while a trig or a scene is held: stock's locks then take
  the knobs.
- Not yet followed: SAVE and RELOAD CUR BANK, and a power cut before
  saving, leave PHS and SMT as they were. They take no step or scene locks.
- A Kit does not carry PHS and SMT: LOAD KIT gives the Part the values it
  was last saved with.
