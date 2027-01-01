# Modules

A module is one contribution: an effect, a machine, a sequencer or MIDI feature, a fix, or a service other modules use. Each is `modules/<name>/` with a `manifest.py` and a `README.md`. What each does on the unit is in the [manual](https://sambanks.github.io/octabam/); writing one is [MODULES.md](../docs/contributing/MODULES.md). Rendered from the manifests by `make docs`.

## Effects: the bus

| module | author | what it does |
|---|---|---|
| [**AUX CONTROL**](aux-control/README.md) | [Sam Banks](https://github.com/sambanks) | Edit the bus engines in TEMPO, with scene locks and the crossfader; saved with each bank and Part. |
| [**BUS PARTS**](bus-parts/README.md) | [Sam Banks](https://github.com/sambanks) | A Part from an older bus project, with an engine hosted on T1's or T5's FX2, opens with SEND there at the same levels. |
| [**DELAY SERVER**](busdelay/README.md) | [Sam Banks](https://github.com/sambanks) | Multi-mode delay: CLEAN / pitched GRAIN cloud / REVERSE. |
| [**REVERB SERVER**](busverb/README.md) | [Sam Banks](https://github.com/sambanks) | Eight-line FDN reverb: ROOM/PLATE/BIG, shimmer, gate, mid/side width. |
| [**FX2 LOCK**](fx2-lock/README.md) | [Sam Banks](https://github.com/sambanks) | Locks each track's FX2 effect: the FX2 chooser cannot change it. |
| [**MODE DEFAULTS**](mode-defaults/README.md) | [Sam Banks](https://github.com/sambanks) | Turning a MODE knob resets the knobs around it to that mode's defaults, on FX1 and FX2. |
| [**RIG HOSTS**](rig-hosts/README.md) | [Sam Banks](https://github.com/sambanks) | A new Part starts with SEND on the FX2 of T1 to T7, so each can feed the bus, and the stock DELAY on T8. |
| [**SEND**](send/README.md) | [Sam Banks](https://github.com/sambanks) | Bus client: DEL into the delay, REV into the reverb, from any track. The default effect. |
| [**TEMPO BUS**](tempo-bus/README.md) | [Sam Banks](https://github.com/sambanks) | The TEMPO window lists and edits BusDelay's and BusVerb's knobs (UP/DOWN = row, A or B = value, LEFT/RIGHT = engine, FUNC + LEVEL = 0.1 BPM, FUNC + REC / STOP = copy / paste, again to undo); with a scene held, A or B sets that scene's lock. |
| [**TEMPO SYNC**](tempo-sync/README.md) | [Sam Banks](https://github.com/sambanks) | Syncs the bus delay to the tempo: TIME shows as a tempo division, and the held MIDI note reaches the delay. |

## Effects: on a track

| module | author | what it does |
|---|---|---|
| [**ATOMIZER**](atomizer/README.md) | [MaMarko](https://github.com/braikomarko-hub) | Granular delay after the Red Panda Particle V1: 8 modes, freeze, recycle/post/ping/repeat feedback; FX2. |
| [**BBD**](bbd/README.md) | [JamCones](https://github.com/JamCones) | Clocked BBD delay: compander, clock/3 filters, bucket noise, freeze, governor; FX2. |
| [**CHARACTER**](character/README.md) | [Sam Banks](https://github.com/sambanks) | Channel strip: fold, saturation, tilt, compressor and width. |
| [**CHARACTER TXTR**](character-txtr/README.md) | [Sam Banks](https://github.com/sambanks) | Character plus TXTR (Airwindows Pockey2): fold, texture, saturation, tilt, compressor, width. |
| [**DELAY PINGPONG**](delay-pingpong/README.md) | [arkaneshiro](https://github.com/arkaneshiro) | Stock DELAY with X as a signed knob: 0 and 1 stock OFF and ON, 2..63 the input slides right, -1..-64 a cross blend. |
| [**DEVILISH**](devilish/README.md) | [MaMarko](https://github.com/braikomarko-hub) | The Devil Fish mods (Robin Whittle) for an OCTA303 track: twelve knobs read by the 303 voice; the DSP passes the audio through. |
| [**DISTORX**](distorx/README.md) | [MaMarko](https://github.com/braikomarko-hub) | SD-1 + RAT + Turbo RAT in one insert: MODE picks the pedal (OFF first), a 3 ms fade between them. |
| [**DLPROBE**](dlprobe/README.md) | [Sam Banks](https://github.com/sambanks) | Measurement instrument: the demand loader's per-effect counters, in the track's audio. |
| [**EUCLID**](euclid/README.md) | [repeat98](https://github.com/repeat98) | Euclidean LP/BP/HP/notch/amp sequencer: swing, envelope, gate, random and loop. |
| [**EXTPROBE**](extprobe/README.md) | [Sam Banks](https://github.com/sambanks) | Measurement instrument: the highest window word a reverb on T8's FX2 writes, in the track's audio. |
| [**FET76**](fet76/README.md) | [MaMarko](https://github.com/braikomarko-hub) | Modelled on the UREI 1176LN FET limiter: feedback FET gain cell, 4/8/12/20:1 and ALL BUTTONS, 20-800 us attack, program-dependent release, LN or BLUE. |
| [**FORM PROBE**](formprobe/README.md) | [Bryan T](https://github.com/bryantysinger) | Measurement instrument: runs single DSP instructions from known states and reports the results in the track's audio. |
| [**LOFI2**](lofi2/README.md) | [Bryan T](https://github.com/bryantysinger) | Ring mod or frequency shifter, then sample-rate and bit reduction. |
| [**MINIVERB**](miniverb/README.md) | [repeat98](https://github.com/repeat98) | Modulated diffused FDN reverb; independent FX2 buffers, smoothed controls. |
| [**MODULATION**](modulation/README.md) | [Sam Banks](https://github.com/sambanks) | Modulation pedal: Juno chorus, Dimension, flanger, phaser and comb. |
| [**MU-SHRM**](mushrm/README.md) | [MaMarko](https://github.com/braikomarko-hub) | The Mu-Tron III's photocell on two dirty Sherman-style filters: auto-wah, two resonances, side-chain KEY from any track, GATE. |
| [**PEXT PROBE**](pextprobe/README.md) | [Sam Banks](https://github.com/sambanks) | Measurement instrument: tests P memory above P:0x2000 and code in the shared window, and reports it in the track's audio. |
| [**RESONATOR**](resonator/README.md) | [ilia-murzinov](https://github.com/ilia-murzinov) | Four pitched resonant band-pass filters in the style of the Torso S-4's RING, with decay and a limiter. FX1 only. |
| [**ROLLOFF**](rolloff/README.md) | [Bryan T](https://github.com/bryantysinger) | A highpass and lowpass that never add gain, with a depth in dB each: safe in a sound-on-sound loop. |
| [**SHATTER**](shatter/README.md) | [ilia-murzinov](https://github.com/ilia-murzinov) | Crush insert: fold, clip, crush, chaotic FDBK, stereo peak limiter after MIX. |
| [**SIDECHAIN_COMPRESSOR**](sidechain-compressor/README.md) | [Zac Kyoti](https://github.com/Zac-Kyoti) | Stock COMPRESSOR with a side-chain KEY from any of T1-T8, key gain, a base-width key filter (KBAS high-pass in Hz, KWID low-pass in octaves above it) and a key listen switch on page 2. |
| [**SPECTRUM**](spectrum/README.md) | [Sam Banks](https://github.com/sambanks) | Filter: Moog ladder, SEM state-variable, isolator (Airwindows Capacitor2) and formant bank, with an envelope and an LFO on the cutoff, and stereo width. |
| [**STUTTR**](stuttr/README.md) | [ilia-murzinov](https://github.com/ilia-murzinov) | Chance grain repeater: RATE/CHNC grab, HOLD loop, MODE rate, REV. |
| [**TAPE ECHO**](tapeecho/README.md) | [repeat98](https://github.com/repeat98) | Economy CPU tape echo: two biquads, simple FREE slew, snapped BEAT TIME and page-1 AGE. |
| [**TESTGEN**](testgen/README.md) | [Ignorato](https://github.com/Ignorato) | Measurement source: a sine, sweep, pink or white noise, impulses, a needle pulse train or DC replace the track's audio. |
| [**TRANSIENT**](transient/README.md) | [Ignorato](https://github.com/Ignorato) | Transient shaper: ATCK and SUST reshape onsets and tails, level-independent. |
| [**TREMOLO**](tremolo/README.md) | [Bryan T](https://github.com/bryantysinger) | Tremolo to auto-pan (WID): SINE, TRI, SQR or RND, SKEW, start phase, equal-power; FREE, TRIG, CLK or CTRG sync. |
| [**TUNED COMB**](tuned-comb/README.md) | [Bryan T](https://github.com/bryantysinger) | Stock COMB's page with the pitch held in tune at any LP and FB, on FX1, or FX1 and FX2 (SLOTS). |
| [**VCA160**](vca160/README.md) | [MaMarko](https://github.com/braikomarko-hub) | Modelled on the dbx 160 compressor: true-RMS detector, threshold, ratio to infinity and beyond, side-chain KEY from any track. |
| [**VERBERATION**](verberation/README.md) | [Sam Banks](https://github.com/sambanks) | A plate reverb for rooms to halls, after the reverb stage of Mutable Instruments Clouds (Emilie Gillet; Griesinger topology), with a desk-style gate: time, diffusion, gate, high-pass, low-pass, mix; type, size, predelay, modulation depth and rate, input gain. One FX2 slot per instance. |
| [**VERB HALL**](verberation-hall/README.md) | [Sam Banks](https://github.com/sambanks) | VERBERATION on DARK REV's id, in HALL mode, with no chooser row in octabam-verbs (Remix.hidden): VERB PARTS reads its defaults to move a Part saved with DARK REV onto VERBERATION. |
| [**VERB PLATE**](verberation-plate/README.md) | [Sam Banks](https://github.com/sambanks) | VERBERATION on PLATE REV's id, in PLATE mode, with no chooser row in octabam-verbs (Remix.hidden): VERB PARTS reads its defaults to move a Part saved with PLATE REV onto VERBERATION. |
| [**VERB ROOM**](verberation-room/README.md) | [Sam Banks](https://github.com/sambanks) | VERBERATION on SPRING REV's id, in ROOM mode, with no chooser row in octabam-verbs (Remix.hidden): VERB PARTS reads its defaults to move a Part saved with SPRING REV onto VERBERATION. |
| [**VIBRATO**](vibrato/README.md) | [Bryan T](https://github.com/bryantysinger) | Pitch vibrato on FX1, or FX1 and FX2 (SLOTS) -- sine, triangle, square trill or random; depth in cents. |
| [**VOCODER**](vocoder/README.md) | [Ignorato](https://github.com/Ignorato) | Ten-band vocoder after the Roland VP-330: the track's voice, a built-in carrier at NOTE or input B. FX2 of tracks 2, 4, 6 and 8 only. |
| [**VOID**](void/README.md) | [ilia-murzinov](https://github.com/ilia-murzinov) | Noise texture: blends track or AB/CD input with noise shaped by an LFO or input level, with drive, feedback and stereo width. |

## Machines and the sequencer

| module | author | what it does |
|---|---|---|
| [**ANALOG BD**](analog-bassdrum/README.md) | [repeat98](https://github.com/repeat98) | Analog BD track machine: switchable 808/909 circuit-informed synthesis. |
| [**BAR LED**](bar-led/README.md) | [nathangroth](https://github.com/nathangroth) | The tempo LED flashes green on the pattern's 1 while playing; the other beats stay red. |
| [**BLACKPYRAMIDS_303**](blackpyramids-303/README.md) | [Zac Kyoti](https://github.com/Zac-Kyoti) | BLKPYRAMD: a TB-303 voice (adapted from Open303, recalibrated on the TB-303 circuit) as a track machine, one per DSP core, played by the sequencer, the chromatic keys and MIDI. |
| [**CLYPS**](clyps/README.md) | [Zac Kyoti](https://github.com/Zac-Kyoti) | A clip launcher: load any pattern's sequence for one track (with its sound or alone) while the pattern plays, and put back originals, temp saves, the card's copy or the last load. [PTN]+[BANK] opens it; DIRECT JUMP KYOTI comes with it. |
| [**CX OSC**](cxosc/README.md) | [ilia-murzinov](https://github.com/ilia-murzinov) | Buchla-style complex oscillator as a machine: FM, a wavefolder, waveform morphs and feedback. |
| [**DIRECT JUMP**](direct-jump/README.md) | [timhastie](https://github.com/timhastie) | CHAIN AFTER: DIRECT (its unused value 1) -- a pattern change lands at the next step, the step count continuing (A4/Rytm direct jump). |
| [**DIRECT_JUMP_KYOTI**](direct-jump-kyoti/README.md) | [Zac Kyoti](https://github.com/Zac-Kyoti) | Clock-locked DIRECT JUMP ([PTN]+[YES]): a cued pattern lands on the next step exactly where it would be had it played since PLAY or the last pattern change. |
| [**DRUMMER**](drummer/README.md) | [djib](https://github.com/Djibdjib) | DRUMMER machine: a sliced FLEX drum loop played as a drummer (styles, humanisation, BRK breaks on the crossfader). |
| [**ERASE_EMPTY_TRIGLESS_LOCKS**](erase-empty-trigless-locks/README.md) | [Zac Kyoti](https://github.com/Zac-Kyoti) | Bug fix: a trigless lock whose last parameter lock is erased stops staying lit on the trig row (audio and MIDI tracks). |
| [**FILLER**](filler/README.md) | [MaMarko](https://github.com/braikomarko-hub) | In GRID RECORDING hold PAGE ~1 s: a window of the eight tracks; TRACK 1-8 chooses which play FILL in this pattern (the others carry on, NOT FILL trigs included). Saved per pattern in filler.work. |
| [**GRANULAR**](granular/README.md) | [TWildberger](https://github.com/TWildberger) | Four-grain sample machine (with MACHINES, on any FLEX slot or R1-R8 recorder buffer) and GRAN* FLEX source engine: 24-bit Hann grain clouds, circular/ping-pong scan loops, slice windowing, octave shimmer, reverse grain/scan, and stereo spread. |
| [**LFO PHASE SMOOTH**](lfo-phase-smooth/README.md) | [Sam Banks](https://github.com/sambanks) | PHS and SMT for each LFO of a track, per Part: PHS starts the waveform up to a cycle ahead, SMT glides the LFO's value instead of jumping. LFO pressed again on the LFO page shows them (a PAGES client); saved with the project in lfophs.work (a STORE client). |
| [**LFO WAVES**](lfo-waves/README.md) | [Sam Banks](https://github.com/sambanks) | LFO WAVE gains SIN, SRND (a random that glides) and one-sided up and down versions of TRI, SIN, SAW, SQR and RND on audio and MIDI tracks. |
| [**LOCKS**](locks/README.md) | [bkkbrls-del2](https://github.com/bkkbrls-del2) | Sixteen audio parameter-lock pads with CUE editing, live recording and project/Part storage. |
| [**MACHINE ARP**](machine-arp/README.md) | [Sam Banks](https://github.com/sambanks) | A chord and an arpeggiator for WAVE, CX OSC and OCTA-303 tracks, in AMP SETUP (FUNC + AMP), UP / DOWN: the chord every key and trig plays, built from the Kit's scale while the track follows it, and an arp over 1-4 octaves of it, 1/64 to 1/1, that a held key or a trig runs and LTCH keeps going. The Kit's scale and its sixteen saved chords are in EDIT KIT (KITS). Saved with the project and with a Kit. |
| [**MACHINES**](machines/README.md) | [djib](https://github.com/Djibdjib) | Platform: the machine list and SRC SETUP, held once for every added machine. |
| [**MASTERLESS PICKUP**](masterless-pickup/README.md) | [8thmyth](https://github.com/8thmyth) | 8 independent Pickup machines with arbitrary loop lengths that never change Master Tempo. Toggle live via BRAIN > SETTINGS > MASTERLESS PICKUP > ENABLED. |
| [**MICROTUNING**](microtuning/README.md) | [TWildberger](https://github.com/TWildberger) | Microtonal and psychoacoustic pitch tables for audio tracks (STATIC, FLEX, PICKUP), chosen live in BRAIN > SETTINGS: 12-TET (stock), 5-LIM JI, 7-LIM HARM, PYTHAG, MAQAM RAST, MAQAM BAYT, BOHLEN-PRC (13-step 3:1 tritave) and CARLOS ALP (~78c non-octave), with ROOT C..B. |
| [**MUTE_MODES**](mute-modes/README.md) | [Zac Kyoti](https://github.com/Zac-Kyoti) | PERSONALIZE -> MUTE MODE: OT (stock) / OTFX / OTFX-T / DT-T -- dry cut with FX tails, trig suppression, or a Digitakt-style sequencer mute. |
| [**NEIGHBOR LINK**](neighbour-link/README.md) | [bkkbrls-del2](https://github.com/bkkbrls-del2) | NEIGHBOR SRC SETUP LINK switch: share the preceding track sequencer while retaining independent neighbour parameters. |
| [**OCTA303**](octa303/README.md) | [MaMarko](https://github.com/braikomarko-hub) | A TB-303 voice: the OCTA-303 machine. Accent is an ACC lock, slide a trigless PTCH lock; dEVILish on FX1 or FX2 adds the Devil Fish mods. With OCTA303 SEAM in the remix, the voice after the VCO runs on the DSP. |
| [**OCTA303 SEAM**](octa303-seam/README.md) | [MaMarko](https://github.com/braikomarko-hub) | The hybrid OCTA-303: the voice's filter, FM, VCA, MUFF, DIST and output stage (DRIV) run on the DSP at the track's source, the rest on the ColdFire. |
| [**ONEHANDFILL**](onehandfill/README.md) | [24piccolidemoni](https://github.com/24piccolidemoni) | PAGE alone holds FILL while pressed (as UP + PAGE), in the TRACKS and QUICK MUTE trig modes outside GRID RECORDING; every other PAGE gesture is stock's. |
| [**PAGE LOOP**](page-loop/README.md) | [Hteah](https://github.com/Hteah) | GRID REC: PAGE + trig 1-4 loops that page of the current track, in time; again to stop. |
| [**PATTERN MUTE**](pattern-mute/README.md) | [Sam Banks](https://github.com/sambanks) | Double-press FUNC: mute edits go to a PATTERN layer kept per pattern, beside the GLOBAL layer (Digitakt II PATTERN MUTE / GLOBAL MUTE). Off until BRAIN > SETTINGS > PATTERN MUTE > ENABLED is on. |
| [**PICKUP WINDOW**](pickup-window/README.md) | [8thmyth](https://github.com/8thmyth) | Repurposes Pickup SRC Encoder C as DIV (18-step 1/1..1/128 live loop divider with [FUNC] even snap) and unlocks Encoder D as SHFT (0..127 window scanner). |
| [**PLOCKS P2**](plocks-p2/README.md) | [Sam Banks](https://github.com/sambanks) | Parameter locks on FX1/FX2 page 2 (hold trigs, turn a knob on the SETUP page). |
| [**QUANTIZE_LIVE_REC_TOGGLE**](quantize-live-rec-toggle/README.md) | [Zac Kyoti](https://github.com/Zac-Kyoti) | QUANTIZE LIVE REC from the front panel: hold [REC], tap [PLAY] to see it, tap again while the toast is up to invert it. |
| [**SCALE QUANTIZER**](quantizer/README.md) | [timhastie](https://github.com/timhastie) | PROJECT > CONTROL > SEQUENCER > SCALE: the PTCH knob and CHROMATIC trig keys quantize to a scale (24 scales, OFF = stock); > ROOT: the note the scale is built on (C..B; key 1 of the CHROMATIC keyboard sounds it); > GLIDE: the synth's glide time (OFF, 1..127; the legato switch is the synth track's LEG setting); polyphonic chromatic keys on a synth track whose VOIC is 2..4; on a synth track PTCH is semitones (-64..+63) and the CHROMATIC octave runs -4..+4. |
| [**REC THRESHOLD**](rec-threshold/README.md) | [Chupitnik](https://github.com/Chupitnik) | Recorder TRIG value THR: a REC press arms, and recording starts when the input passes the track's LEV (RECORDING SETUP 2, beside a live IN meter). |
| [**REC_TRIG_MUTE**](rec-trig-mute/README.md) | [Zac Kyoti](https://github.com/Zac-Kyoti) | [TRACK]+[REC] mutes/unmutes the held tracks' recorder trigs; MIDI CC 80; '..' beside a muted track's tab letter. |
| [**RELOAD_FROM_PROJECT**](reload-from-project/README.md) | [Zac Kyoti](https://github.com/Zac-Kyoti) | Reload from the card without stopping the transport: [PTN]+[TRACK n] a track's sequence, [BANK]+[TRACK n] with its machine and effects too, [PTN]+[BANK]+trig a whole pattern (then the OT goes to it). |
| [**RLEN PLEN**](rlen-plen/README.md) | [Sam Banks](https://github.com/sambanks) | Adds PLEN to RLEN: a recording lasts one loop of the track's pattern, so TRIG ONE with QREC PLEN records the next pass and stops. |
| [**SAWWW**](sawww/README.md) | [MaMarko](https://github.com/braikomarko-hub) | SAWWW: a super saw machine, a row of the track's machine list. Seven detuned saws a note (DETN, MIX), CHRD one of 16 chords of up to three notes, a filter that follows the note (FILT, FTYP), SPRD, glide, octave, vibrato and a pitch envelope. The voice runs on the DSP at the track's source; the Octatrack's AMP page and FX follow. |
| [**SEQ**](seq/README.md) | [ilia-murzinov](https://github.com/ilia-murzinov) | TRACK + PAGE opens SEQ: Euclidean rhythms, lock rhythms, and generated melodies and chords, for audio and MIDI tracks. |
| [**SLOW LFO**](slow-lfo/README.md) | [nathangroth](https://github.com/nathangroth) | LFO MULT gains 1/2X, 1/4X and 1/8X on audio and MIDI tracks: LFOs up to eight times slower. |
| [**STEM REC**](stems/README.md) | [yvesrosius](https://github.com/yvesrosius) | Multitrack recording to the card: each track (after its fader), MAIN, CUE and the inputs as separate WAV files, 16 or 24 bits, up to 60 minutes. UP + REC opens STEMS. |
| [**SYNTH MACHINE**](synth/README.md) | [timhastie](https://github.com/timhastie) | A FLEX track whose sample is named SYNTH* plays a two-operator FM voice (STRT/LEN/RTRG/RTIM = ratio/index/feedback/decay); the DSP shapes and effects it as a sample. Its PLAYBACK page reads RATO/INDX/FDBK/DEC with icons and the title FM SYNTH; PTCH is semitones (-64..+63) and RATE is FINE (cents) on a synth track, 0c the moment a track becomes one. A FLEX or STATIC sample track with LEG MONO and GLIDE slides its pitch (2.8). |
| [**TRACK TRIG MODE**](track-trig-mode/README.md) | [Hteah](https://github.com/Hteah) | Each audio track keeps its own CHROMATIC / SLOTS / SLICES trig mode, saved with the project. |
| [**TRACK PATTERNS**](trackpatterns/README.md) | [pgstath](https://github.com/pgstath) | Each track plays its own pattern of the playing bank; changes land at the track's loop end. |
| [**TRIG MUTE**](trig-mute/README.md) | [Hteah](https://github.com/Hteah) | GRID REC: hold a step + FUNC mutes or unmutes its trig (kept with the pattern; the LED blinks). Opened in an image without TRIG MUTE, a muted trig becomes an 8:8 trig and its condition is lost. |
| [**TUNER**](tuner/README.md) | [timhastie](https://github.com/timhastie) | UP + TEMPO: a tuner window for the current audio track -- note, octave, cents, needle, Hz (McLeod NSDF + YIN refine on the ColdFire, in the UI task). |
| [**VARISPEED**](varispeed/README.md) | [Zac Kyoti](https://github.com/Zac-Kyoti) | STATIC/FLEX TSTR VARI: dry, tempo-locked varispeed with QUAN ratios on PTCH (the plain build of VARISPEED_EMUS: nothing emulated, stock DSP). |
| [**WAVE CF**](wavecf/README.md) | [Sam Banks](https://github.com/sambanks) | WAVE: a 4-voice wavetable machine, a row of the track's machine list. PLAYBACK: TUNE FRAM CHRD VOIC SPRD GLID: FRAM morphs eight frames, CHRD one of 32 chords, VOIC 1-4 of its notes, SPRD opens the voicing. SETUP: VIBR VRAT OCT DETN COMP MODE (CHORD or POLY). Notes follow SCALE QUANTIZER's scale. No filter: the Octatrack's own FX and AMP follow. |

## Parts, Kits and scenes

| module | author | what it does |
|---|---|---|
| [**APPLY SCENE**](apply-scene/README.md) | [Skalskis](https://github.com/Skalskis) | SCENE A / B (or both) + YES: the scene's locks (or the crossfader's blend) become the Part's own, and those locks leave the assigned scenes. With SCENES P2, FX1 and FX2 page 2 as well. GRID RECORDING: SCENE pressed with trigs held writes them as step locks. TRACKS: the edited track or ALL for SCENE + YES. SCENE A + SCENE B + trig: the blend saved into that scene. |
| [**EVENTS**](events/README.md) | [radiohagen](https://github.com/radiohagen) | System: transport and MIDI notifications, held-step ownership and copy notifications. |
| [**KITS**](kits/README.md) | [Sam Banks](https://github.com/sambanks), [Em](https://github.com/emuyia) | 255 Kits per project: PART = LOAD KIT, FUNC+PART = SAVE KIT, EDIT KIT with MACHINE ARP (MKI: FUNC+MIDI, then FUNC+BANK); each pattern plays its Kit through the stock Part slots. |
| [**LFO RELOAD**](lfo-reload/README.md) | [Sam Banks](https://github.com/sambanks) | The pattern-change LFO reload (LFO AUTO CHANGE) in about half the instructions; the same writes. |
| [**MIDI SCENES**](midi-scenes/README.md) | [bkkbrls-del](https://github.com/bkkbrls-del) | Scene locks for the MIDI tracks (hold-to-lock, readout, unlock, lock LEDs, XF morph, scene clear / copy / paste), kept per Part in scenes.work and CS1. Port of bkkbrls-del's midisc project. |
| [**MORPH**](morph/README.md) | [MaMarko](https://github.com/braikomarko-hub) | Hold a track key and press UP: the window; YES and from the next step that track's scene morph runs by itself, A -> B -> A over STEPS x x steps, starting on A; the other tracks keep the crossfader. Then the track key held ~1 s turns it on and off. Track + DOWN finishes the cycle on A and parks the track there until the crossfader reaches A. D, E, F: how it comes back (RET, CURV) and whether it loops, plays once or stays on B (END). Settings saved with the project. Inspired by the Korg Electribe's Motion Sequence. |
| [**SCENES P2**](scenes-p2/README.md) | [Sam Banks](https://github.com/sambanks) | Scene locks and the crossfader on FX1/FX2 page 2 (hold a scene, turn a page-2 knob). |
| [**STORE**](store/README.md) | [Sam Banks](https://github.com/sambanks) | Platform: the stock save, load, copy, CS1 and Part sites STORE clients share. |
| [**VERB PARTS**](verb-parts/README.md) | [Sam Banks](https://github.com/sambanks) | A Part saved with PLATE, SPRING or DARK REV opens on VERBERATION, in PLATE, ROOM or HALL mode at the nearest settings. |
| [**STOCK VERB PARTS**](verb-parts-back/README.md) | [Sam Banks](https://github.com/sambanks) | A Part saved with VERBERATION opens on PLATE, SPRING or DARK REV, whichever its mode is nearest to, at the nearest settings. |
| [**XF CURVE**](xfcurve/README.md) | [Bryan T](https://github.com/bryantysinger) | The crossfader's curve, chosen in BRAIN: LINEAR (stock), four S-curves (S SOFT to S HARD), their inverses (INV SOFT to INV HARD), CUT, CUT A, CUT B, SLOW A or SLOW B. Applies to scene locks, XVOL and the playback morph alike. |

## MIDI and USB

| module | author | what it does |
|---|---|---|
| [**AUDIOMIDIOUT**](audiomidiout/README.md) | [24piccolidemoni](https://github.com/24piccolidemoni) | PATTERN SETTINGS > T1..T8 > MIDI OUT (OFF, 1-16, per pattern): the track's trigs as notes on the DIN MIDI OUT and, with USB in the remix, on USB MIDI (MIDI DEST: BOTH, DIN or USB), the note from PTCH (0 = C4, 60), velocity 100, a fixed gate. |
| [**CC FEEDBACK**](cc-feedback/README.md) | [Sam Banks](https://github.com/sambanks) | Every knob value change is transmitted as its CC (page 1: 16-45; page 2: CC MAP's 102-111, 14, 15), so a controller's encoders follow the unit. |
| [**CC MAP**](cc-map/README.md) | [Sam Banks](https://github.com/sambanks) | MIDI CC 102-107 drive the FX2 engine's page-2 slots 6-11; CC 108-111, 14 and 15 the FX1 station's. |
| [**CHORDS FACTORY**](chords/README.md) | [djib](https://github.com/Djibdjib) | Chords built from the scale (a shape, a style, a bass), for MIDI, WAVE, CX OSC and OCTA-303 tracks: one a track, played by its keys, and sixteen saved ones on the trig keys, per Kit with MACHINE ARP (edited in EDIT KIT, CHORD FACTORY), else per bank (MIDI NOTE SETUP). YES fills them from the scale; with FUNC held the trig keys type a chord's notes. CHORDS is also a trig mode (FUNC + DOWN): the trig keys play the saved chords, green, on a MIDI track through stock's CHROMATIC note (the arpeggiator follows); live recording or TRIG + UP (a chooser window) puts a chord on a trig. |
| [**FREE LOOP**](free-loop/README.md) | [djib](https://github.com/Djibdjib) | Loop pedals per track on its channel: CC 90 REC (a FREE track's first free loop sets the tempo, the pattern length and starts the sequencer; then arm / cut the overdub; held: clear a muted or stopped loop), CC 91 PLAY/STOP (play, mute / unmute, held: END), CC 92 UNDO / REDO, CC 93 END (mute / unmute at the loop's start). TRACK + UP: the track's ROLE, SIGN, BARS, BPM range and the pattern's ENTRY mode. CC 83-89 on PROG CH: PLAY/STOP, clear, pattern and bank steps. |
| [**MIDI FOLLOW**](midi-follow/README.md) | [radiohagen](https://github.com/radiohagen) | RFOL follows source notes; press D for FIXED/GRAV/SOURCE register, OCT/OFFS and TRIG/LIVE updates. |
| [**MIDI SCALES**](midi-scales/README.md) | [radiohagen](https://github.com/radiohagen) | Stock MIDI ARP SETUP KEY: OFF plus all 12 keys in seven diatonic modes, stored in the Part. |
| [**SCALES**](scales/README.md) | [djib](https://github.com/Djibdjib), [sambanks](https://github.com/sambanks) | One catalogue of 52 scales in 9 families; a scale per Part (in EDIT KIT, or FUNC + push encoder F) that every track follows -- SCALE QUANTIZER's snaps, the MIDI tracks, CHORDS FACTORY; a MIDI track's own scale on ARP SETUP's KEY (turn: the tonic; push: the chooser, FOLLOW PART puts it back); the CHROMATIC trig keys light the scale; HARM on a MIDI track's NOTE SETUP makes every note it plays follow its scale, read as a degree from its white key (after an idea by radiohagen). |
| [**SCREEN**](screen/README.md) | [Sam Banks](https://github.com/sambanks) | Answers the Elektron screenshot SysEx request on MIDI OUT with the 128x64 screen, windows and popups included. |
| [**USB**](usb/README.md) | [markandrus](https://github.com/markandrus), [Sam Banks](https://github.com/sambanks), [Bryan T](https://github.com/bryantysinger) | USB MIDI in and out, and USB audio to and from a computer, on the Octatrack's own USB port, with its channels set in BRAIN (built on markandrus/octemu; bryantysinger's input path and crossbar; allmyfriendsaresynths's post-fader stems). |
| [**USB MIDI TRACKS**](usb-midi-tracks/README.md) | [siddely](https://github.com/siddely) | Audio-track trigs out over USB MIDI only, on each track's TRIG CHANNEL, when BRAIN's SEND is on: the trig page as CC 16-21 with the crossfader morph in them, note per sample slot, fixed gate. |

## Fixes

| module | author | what it does |
|---|---|---|
| [**ARR ROW CAP**](arr-row-cap/README.md) | [Sam Banks](https://github.com/sambanks) | The arranger stops at 256 rows when you add a row at END OF ARR., instead of writing a 257th row over the next arrangement. |
| [**ATA WRITE GUARD**](ata-write-guard/README.md) | [Sam Banks](https://github.com/sambanks) | Keeps the first PIO card sector and its pointer/count update atomic against interrupts; restores the caller's interrupt mask before returning. |
| [**BATCH_BUGFIXES**](batch-bugfixes/README.md) | [Zac Kyoti](https://github.com/Zac-Kyoti) | Three stock 1.40C bug fixes in one module: MIDI Plays-Free trig, empty-pattern LED, and Part-change carryover. |
| [**BROWSE PATH GUARD**](browse-path-guard/README.md) | [Sam Banks](https://github.com/sambanks) | The sample browser no longer breaks on a file whose path is longer than the card allows: the file shows ERR and the browser keeps working. |
| [**CLOCK FIX**](clock-fix/README.md) | [Sam Banks](https://github.com/sambanks) | Keep playing to an external MIDI clock when the unit is very busy. |
| [**DELAY REST**](delay-rest/README.md) | [Sam Banks](https://github.com/sambanks) | Tracks whose stock DELAY is silent skip the delay's ring transfers: less ColdFire time every frame. |
| [**DELAY RING RECLAIM**](delay-ring-reclaim/README.md) | [TWildberger](https://github.com/TWildberger) | Reclaims tracks 1-7's 9.42 MiB stock ColdFire delay rings, skipping their boot clear and eDMA transfers from frame 0, and frees 8 MiB (+1,366 pages) of sample RAM when paired with STEM REC. Stock DELAY then echoes on track 8 only. |
| [**FRAME GUARD**](frame-guard/README.md) | [Sam Banks](https://github.com/sambanks) | A late frame interrupt waits out the window in which the DSP's frame exchange stalls at START and at a program change. |
| [**FRAME LOOPS**](frame-loops/README.md) | [Sam Banks](https://github.com/sambanks) | Reduce ColdFire work during sample playback and on tracks with no active parameter smoothing. |
| [**LFO REST**](lfo-rest/README.md) | [Sam Banks](https://github.com/sambanks) | Track LFOs at depth 0 skip their waveform and destination write: less ColdFire time every frame. |
| [**LOCK SKIP**](lock-skip/README.md) | [Sam Banks](https://github.com/sambanks) | A trig handles only the parameters it locks: less ColdFire time in every frame a note starts. |
| [**LOFI AMF FIX**](lofi-amf-fix/README.md) | [Bryan T](https://github.com/bryantysinger) | Fixes stock LO-FI's AMF knob. Ported from bryantysinger/octa-bt-pt. |
| [**PART SRAM**](part-sram/README.md) | [Sam Banks](https://github.com/sambanks) | The frame interrupt's 16 per-track recorder calls read the current Part from SRAM, not CS1: less ColdFire time every frame. |
| [**PART SWITCH FIX**](part-switch-fix/README.md) | [Sam Banks](https://github.com/sambanks) | Keep audio trigs playing when a pattern change selects a different Part. |
| [**PICKUP XFADE**](pickup-xfade/README.md) | [TWildberger](https://github.com/TWildberger) | Crossfades the Pickup Machine loop seam (`END -> 0`) and overdub punches so Pickup loops play and overdub without boundary clicks. |
| [**REC CROSS-TRACK FIX**](rec-crosstrack-fix/README.md) | [TWildberger](https://github.com/TWildberger) | Fixes cross-track pool reads, SAVE THIS RECORDING, GRANULAR live-buffer playback, and Audio Editor inspection of an actively recording R1-R8 buffer when another track is selected. |
| [**REC CS1 SKIP**](rec-cs1-skip/README.md) | [Bryan T](https://github.com/bryantysinger) | The recorder's per-frame control-record update without its redundant CS1 writes: less ColdFire time per recording track. |
| [**RECORDER LOOP FIX**](recorder-loop-fix/README.md) | [Sam Banks](https://github.com/sambanks) | Fixes the recorder's loop click: a re-bound sample keeps its place, a take is exactly the arm spacing, and sound-on-sound no longer plays a zero at the seam. |
| [**SAMPLE ADVANCE**](sample-advance/README.md) | [Sam Banks](https://github.com/sambanks) | Advance sample positions in one operation at a 1:1 ratio. |
| [**SCENE REST**](scene-rest/README.md) | [Sam Banks](https://github.com/sambanks) | Parameters no scene locks skip the crossfader's maths: less ColdFire time every frame. |
| [**SLIDE REST**](slide-rest/README.md) | [Sam Banks](https://github.com/sambanks) | Skip redundant parameter calculations on tracks with empty slide records. |
| [**TIMER FIX**](timer-fix/README.md) | [Sam Banks](https://github.com/sambanks) | Keep screens and pop-ups redrawing after a tap tempo with FUNC held. |
| [**USB RESET FIX**](usb-reset-fix/README.md) | [xynta](https://github.com/xynta) | Fixes stock's USB bus reset leaving the last mass-storage transfer slot active, which hung the unit when a computer reset it with a reply unread (a Mac waking from sleep). |

## Settings

| module | author | what it does |
|---|---|---|
| [**BRAIN**](brain/README.md) | [Sam Banks](https://github.com/sambanks) | The settings store: card-wide settings and knob defaults kept on the card and read at each project load, behind the PROJ → BRAIN menu. |
| [**HOOKS**](hooks/README.md) | [Sam Banks](https://github.com/sambanks) | Platform: owns a stock site two selected modules both claim, and calls each one's routine there. |
| [**MEMORY**](memory/README.md) | [Sam Banks](https://github.com/sambanks) | Platform: the DRAM reserve in stock's audio page arena, sized from what the remix's modules claim. |
| [**PAGES**](pages/README.md) | [djib](https://github.com/Djibdjib) | System: the extra pages a page key cycles through (SRC again on a DRUMMER track). |
| [**PERSISTENT BUFFERS**](persistent-buffers/README.md) | [ilia-murzinov](https://github.com/ilia-murzinov) | On project save, dump non-empty recorder buffers to BUFFERS/REC1.wav..REC8.wav (overwrite); on project load, restore them. |

## Utilities

| module | author | what it does |
|---|---|---|
| [**BUFFER SAVER**](buffer-saver/README.md) | [Chupitnik](https://github.com/Chupitnik) | SAVE PROJECT (and SAVE TO NEW) offers to save unsaved recorder takes, each back into its own buffer, so they reload with the project. |
| [**LAZY CHOP TEMPO**](chop-tempo/README.md) | [8thmyth](https://github.com/8thmyth) | After LAZY CHOP's YES and its slice-count popup, a popup with the tempo the chops point to (BPM 115 (58)) until the next key. |
| [**COPY PROJECT**](copy-project/README.md) | [ilia-murzinov](https://github.com/ilia-murzinov) | CHANGE project list > FUNC+BANK > COPY: duplicate the selected project folder on the card. |
| [**LAZY CHOP**](lazy-chop/README.md) | [8thmyth](https://github.com/8thmyth) | Slice a sample by tapping TRIG 1..16 (four pages, 64 slices) while it plays, from the audio editor's slice menu. |
| [**LOCK EDIT**](lock-edit/README.md) | [8thmyth](https://github.com/8thmyth) | [TRIG]+[BANK] in grid recording opens the audio editor on the step's sample, its slice selected and in view. |
| [**REMIX SWITCH**](remix-switch/README.md) | [sanderlegit](https://github.com/sanderlegit) | MAIN MENU > BRAIN lists the raw OS images (.RMX) in /BRAIN/REMIXES/ and boots the one picked without writing the flash; remembers the choice across reboots. |
| [**RND NAME**](rnd-name/README.md) | [ilia-murzinov](https://github.com/ilia-murzinov) | FUNC + CUE in a project-name editor fills in the date and a random name. |
| [**SCOPE**](scope/README.md) | [ilia-murzinov](https://github.com/ilia-murzinov) | Full-screen scope of the track's audio (DOWN + TEMPO): waveform, XY or both, with gain and time on A and B. |
| [**SRC3 KEY**](src3-key/README.md) | [8thmyth](https://github.com/8thmyth) | [MIDI] in the audio editor starts / stops a SRC3 recording on the track's recorder (MKI has no [REC3]). |
| [**ZOOM KEEP**](zoom-keep/README.md) | [8thmyth](https://github.com/8thmyth) | The audio editor keeps its zoom when a slice is auditioned (SLICES trig mode; the slice start scrolls into view), and every page (TRIM, SLICE, EDIT) keeps its own zoom and place in time across tracks. |

## Reference

| module | author | what it does |
|---|---|---|
| [**AUX FRAME**](aux-frame/README.md) | [Sam Banks](https://github.com/sambanks) | Run each bus engine once per frame with independent state and parameters. |
| [**AUX RETURNS**](aux-returns/README.md) | [Sam Banks](https://github.com/sambanks) | Mix delay and reverb into MAIN or the master input independently of track levels. |
| [**BOOT TRACE**](boot-trace/) | [sanderlegit](https://github.com/sanderlegit) | Probe: a MIDI note on MIDI OUT at each boot stage, the DSP upload's record echoes and any stall, for finding where a boot hangs. |
| [**CF CALIB**](cf-calib/README.md) | [Sam Banks](https://github.com/sambanks) | Times ten ColdFire kernels (ALU, branch, cache hit/miss, uncached, SRAM) on the unit, read over USB (measurement only). |
| [**CF CALIB FLEX**](cf-calib-flex/README.md) | [Sam Banks](https://github.com/sambanks) | CF CALIB's kernels timed inside the FLEX renderer's first call each frame, read over USB (measurement only). |
| [**CF STOPWATCH**](cf-stopwatch/README.md) | [Sam Banks](https://github.com/sambanks) | Times five calls of the frame interrupt on the unit, read over USB (measurement only). |
| [**CF METER**](cfmeter/README.md) | [Sam Banks](https://github.com/sambanks) | Probe: frame-interrupt duration and (with CF METER IDLE) idle time, plus core 0's frame spin count, ESAI underrun/overrun frames and frame period, printed as audio on T8's FX2. |
| [**CF METER IDLE**](cfmeter-idle/README.md) | [Sam Banks](https://github.com/sambanks) | Probe: main's idle loop timed, for CF METER's idle-time slot. |
| [**DLCOPY**](dlcopy/README.md) | [Sam Banks](https://github.com/sambanks) | Frame hook on payload B: copies a staged block into the shared window (demand loader). |
| [**DLPUMP**](dlpump/README.md) | [Sam Banks](https://github.com/sambanks) | Host-writes a staged block to a DSP core, a chunk per frame interrupt (demand loader). |
| [**DRUMMER PROBE**](drummer-probe/) | [djib](https://github.com/Djibdjib) | DRUMMER phase 2 probe: trigs added and moved after the step builder, the FLEX start's slice forced (measurement only). |
| [**FRAME RECOVERY**](frame-recovery/README.md) | [Sam Banks](https://github.com/sambanks) | Skip the audio join of a bank the ColdFire did not refill after a missed frame, so it plays a repeated frame instead of a full-scale one. |
| [**KEYBUS**](keybus/README.md) | [Sam Banks](https://github.com/sambanks) | Every track's key level (block peak of \|mono\| and block mean square) each block, in shared words for DSP readers on either core. |
| [**LOAD METER**](load-meter/README.md) | [Sam Banks](https://github.com/sambanks) | The frame interrupt's share of the ColdFire, each DSP core's busy time per frame and each effect call's cost, for BRAIN's OTOP screen. |
| [**REMOTE**](remote/README.md) | [Sam Banks](https://github.com/sambanks) | Project loads, saves, transport, pattern changes and screen redraws as timestamped records a host reads over USB. |
| [**SC KEYBUS BRIDGE**](sc-keybus-bridge/README.md) | [Sam Banks](https://github.com/sambanks) | Shares the dispatcher's per-track site between SIDECHAIN_COMPRESSOR's sctap and KEYBUS's tap. |
| [**SC LOAD METER BRIDGE**](sc-loadmeter-bridge/README.md) | [Sam Banks](https://github.com/sambanks) | Shares the FX2 commit site between SIDECHAIN_COMPRESSOR's moncommit and LOAD METER's otop_e2. |
| [**WAVE LOAD**](waveload/README.md) | [Sam Banks](https://github.com/sambanks) | Probe: K 4-voice wave engines per frame interrupt (CF METER's BURN), for CF METER's duration readout. |
