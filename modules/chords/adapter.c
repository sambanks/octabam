/* CHORDS FACTORY: the firmware side of the engine and its editor: the CHORD row of MIDI NOTE SETUP, the saved chords'
 * editor, the CHORDS trig mode, chords on a step. hooks.s calls in. */
#include "chords.h"
#include "ot_stock.h"

enum {
    FONT5     = 0x400ba84eu,    /* the values */
    MIDI_SEND = 0x40010bc8u,    /* (len, bytes): the MIDI OUT queue (MIDI_TRACKS.md section 4) */
    NOTE_EVT  = 0x4009e9a8u,    /* (track, note, velocity, post): a MIDI track's note on (velocity 0: off), the
                                 * call stock's CHROMATIC note 0x40043664 makes once it has kept the note; post
                                 * 1 also posts the note's event (0x46 / 0x4a) from ONE static record 0x46c77bea */
    SYS_QUEUE = 0x460d17aeu,    /* the queue 0x4009e9a8 posts its note events to (the sys task: live recording) */
    EV_TIME   = 0x46104cf4u,    /* long: the time a note event carries (where live recording puts it) */
    NOW       = 0x46c7a19cu,    /* long: the clock a note-off event's length is counted on */
    UI_PATTERN = 0x100b14d0u,   /* byte: the pattern edited */
    CS1_PATTERNS = 0x1001614eu, /* the battery-backed copy of the current bank's patterns, same offsets */
    TRACK_DONE = 0x4009da20u,   /* (track): its step records again; a MIDI track is 8 + t (0x40051eb2) */
    PAGE_DRAW = 0x4004d948u,    /* (-1): the page's values drawn again (the lock editor's, 0x40050efe) */
    SCREEN    = 0x400bf10au,    /* the main screen's surface (the trig mode's box draws on it) */
    TEXTF     = 0x40013904u,    /* (font, surface, x, y, align, inverse, widest, format, ...): the box's numbers */
    TRIG_MODE = 0x460d16f0u,    /* long: the trig keys' mode, 2 = CHORDS on a MIDI track */
    LEDS      = 0x4007e998u,    /* (0): the trig LEDs drawn again (the pass, then ch_leds) */
    SET_LEVEL = 0x400135b0u,    /* (led, level): 2k red, 2k + 1 green of trig key k (SCALES' kl_chromatic) */
    LED_ON    = 0x400131a0u,    /* (led) */
    MODE_AWAY = 0x400c0aecu,    /* long: the trig mode of the side not shown (audio / MIDI), -1 none (0x40055586) */
    DRAW_MODE = 0x4004581cu,    /* (): the trig mode's label and the trig LEDs drawn again */
    GRID_REC  = 0x460d1736u,    /* long: nonzero in GRID RECORDING (lock-edit, trig-mute) */
    AUDIO_TRACK = 0x80000000u,
    BLIT      = 0x400128a8u,    /* (image, surface, x, y): a picture (the CHROMATIC box's keyboard, 0x4004499c) */
    KBD_PIC   = 0x400beb0eu,    /* the CHROMATIC box's keyboard picture, octave 0: the octave column on its left */
    LIVE_REC  = 0x460d172au,    /* long: nonzero while the live recorder's block runs (0x4004fcd8) */
    REC_CTX   = 0x46c7e956u,    /* long: the recorder's context word stock's CHROMATIC key passes it */
    REC_TRIG  = 0x40042d1cu,    /* (track, ctx) -> the step the recorder placed its trig on, -1 none (0x4004fd00) */
    LOCK_WRITE = 0x40042158u,   /* (track, flat slot, value, step, ctx): the recorder's p-lock (0x4004fd1a) */
    MIDI_OCT  = 0x400beba2u,    /* long: the MIDI tracks' CHROMATIC octave, 0..10 (FUNC + LEFT / RIGHT), shown - 1 */
    MIDI_OCT0 = 4,              /* its power-up value, shown 3: a chord plays as built there */
    AUDIO_OCT0 = 0,             /* a WAVE track's keys' octave where a chord plays as built (stock's 0, SCALE QUANTIZER's 0) */
    OCT_WORD  = 0x460d16fcu,    /* long: stock's CHROMATIC octave of the audio tracks, 0 or 1 (FUNC + LEFT / RIGHT) */  /* byte: the audio track shown (FREE LOOP) */
    AKEY      = 0x4004fb94u,    /* (track, key index 0..24, pressed): stock's CHROMATIC key of an audio track; on a WAVE
                                 * track the pitch is raw TUNE + index - 12 (WAVE CF wc_chrom) */
    CS1_MODE  = 0x100f859cu,    /* 4 bytes of battery RAM (manifest claim): "CHRD" while MIDI's trig mode is CHORDS */
};

/* Ticks of the display loop an edit sounds for (calibrated under the port:
 * INVESTIGATION.md), and the velocity. */
enum { HOLD_TICKS = 60, VELOCITY = 100 };

ChSlot   ch_bank[CH_BANKS][CH_SLOTS];
DATA uint8_t ch_ready;

int32_t ch_scale(unsigned t);           /* hooks.s: SCALES' scale of track t, or -1 */
int ch_harm_key(unsigned t, int pitch);    /* hooks.s: the key that plays pitch on MIDI track t (HARM) */
int ch_harm_sound(unsigned t, int key);    /* hooks.s: the pitch that key plays there, -1 none */
int32_t ch_keyboard(unsigned t, unsigned first, unsigned green);   /* hooks.s: SCALES' sc_keyboard, 0 none drawn */
int32_t ch_ascale(void);                /* hooks.s: the Part's scale, mask << 4 | tonic, or -1 */
int32_t ch_channel(unsigned t);         /* hooks.s: the edited Part's CHAN of MIDI track t (0 off, else ch + 1), -1 */

/* MACHINE ARP's (hooks.s: nothing without it). A track's chord, in the Part the pages edit; the saved chords, a Part's. */
typedef struct { uint8_t shape, voice, flags; } ChTrack;
enum { CT_OFF = 1, CT_STAY = 2 };       /* does not follow the scale; its placed notes stay when the scale changes */
ChTrack *ch_track(unsigned midi, unsigned t);
void ch_track_done(void);               /* written */
void ch_follow_put(unsigned on);        /* the audio track's SCAL */
unsigned ch_src_chord(unsigned t, char *out);   /* a WAVE track on a chord of its SRC page's CHRD: 1, and its name */
void ch_src_track(unsigned t);          /* that CHRD on TRCK: the CHORD row's */
unsigned ch_machine(unsigned t);        /* audio track t is a WAVE, CX OSC or OCTA-303 */
const ChSlot *ch_slots_ui(void);        /* the edited Part's saved chords, 0: the bank's */
ChSlot *ch_slots_edit(void);            /* ... to be written */
const ChSlot *ch_slots_play(unsigned t);        /* ... of the Part audio track t plays */
int ch_track_iv(unsigned t, int32_t p, int8_t *iv);     /* a WAVE track's own chord on pitch p, 0 none */
void ch_ar_key(unsigned t, unsigned slot, unsigned raw, unsigned edge); /* a chord key: the arp plays its notes */

static void ready(void) {
    if (ch_ready) return;
    for (unsigned b = 0; b < CH_BANKS; b++)
        for (unsigned i = 0; i < CH_SLOTS; i++) ch_slot_clear(&ch_bank[b][i]);
    ch_ready = 1;
}

/* The saved chords the pages show, and to write. */
static const ChSlot *slots(void) {
    const ChSlot *s = ch_slots_ui();
    return s ? s : ch_bank[U8(UI_BANK) & 15];
}

static ChSlot *slots_edit(void) {
    ChSlot *s = ch_slots_edit();
    return s ? s : ch_bank[U8(UI_BANK) & 15];
}

/* ---- what sounds: the notes on, their channel, the ticks left ---- */

DATA uint8_t ch_on_n, ch_on_ch, ch_on_held;
DATA uint8_t ch_on_note[CH_VOICES];
DATA uint16_t ch_on_left;
uint8_t ch_msg[4];
/* On a WAVE track (audio mode) the page's chord sounds through WAVE: the
 * track's trig (DRUMMER's audition: 0x40005030, no UI of stock's CHROMATIC
 * key) gates it, ch_wave_chord gives ch_wv's notes (ch_wlive[t] =
 * WV_AUDITION), and the release is stock's (the track's trig event 0x40). */
enum { WV_AUDITION = 0x80,
       TRIG_FIRE = 0x40005030u,     /* (track, 0x1d, 1, -1): the track's trig now (DRUMMER kit.c kw_play) */
       TRIG_EVT  = 0x46c80354u,     /* + 4t: the track's live trig event, 0x40 = let go (0x4004fa46) */
       TRIG_HOLD = 0x460d1ae2u };   /* bit t: stock skips the release (0x4004fa3a) */
DATA uint8_t ch_wlive[8];       /* the slot a chord key plays on WAVE track t + 1, WV_AUDITION the page's chord, 0 none */
DATA uint8_t ch_aud_t;          /* the WAVE track the page's chord sounds on + 1, 0 none */
ChVoicing ch_wv;                /* that chord (written before ch_wlive names it) */

static void send(uint8_t status, uint8_t a, uint8_t b) {
    ch_msg[0] = status;
    ch_msg[1] = a;
    ch_msg[2] = b;
    FN(MIDI_SEND, uint32_t, const uint8_t *)(3, ch_msg);
}

void ch_aud(unsigned t, unsigned slot, unsigned raw);   /* hooks.s: MACHINE ARP plays the slot on track t (raw: its bass), 16 the end */
DATA uint8_t ch_slot = 0;       /* the slot edited, 0..15 */
DATA void (*ch_host)(void) = 0;  /* another window (AMP SETUP, the kits menu) shows our rows: its draw */
DATA uint8_t ch_host_t = 0;     /* the machine track ch_aud plays on + 1, 0 none */

static void silence(void) {
    for (unsigned k = 0; k < ch_on_n; k++) send((uint8_t)(0x80 | ch_on_ch), ch_on_note[k], 0);
    if (ch_aud_t) {
        unsigned t = ch_aud_t - 1u;
        if (!(U8(TRIG_HOLD) >> t & 1u)) U32(TRIG_EVT + 4u * t) = 0x40;
        if (ch_wlive[t] == WV_AUDITION) ch_wlive[t] = 0;
        ch_aud_t = 0;
        if (ch_host_t) ch_aud(ch_host_t - 1u, CH_SLOTS, 0);
        ch_host_t = 0;
    }
    ch_on_n = 0;
    ch_on_held = 0;
    ch_on_left = 0;
}

/* The chord on the UI track's channel: held (until the key is let go) or
 * for HOLD_TICKS. */
static unsigned wave_track(unsigned t);
static unsigned wave_tune(unsigned note);

static void sound(const ChVoicing *v, unsigned held) {
    silence();
    if (!U32(MIDI_MODE)) {                          /* a machine track: through it, as a chord key */
        unsigned t = U8(AUDIO_TRACK) & 7;
        unsigned wave = wave_track(t);
        unsigned machine = ch_machine(t);
        if (!v->n || !(wave || machine)) return;
        if (wave) {
            ch_wv = *v;
            ch_wlive[t] = WV_AUDITION;
        }
        if (machine) {                              /* one voice: the notes one after another */
            ch_aud(t, ch_slot, wave_tune(v->note[0]));
            ch_host_t = (uint8_t)(t + 1);
        }
        FN(TRIG_FIRE, unsigned, unsigned, unsigned, int)(t, 0x1d, 1, -1);
        ch_aud_t = (uint8_t)(t + 1);
        ch_on_held = (uint8_t)held;
        ch_on_left = held ? 0 : HOLD_TICKS;
        return;
    }
    int32_t ch = ch_channel(U8(UI_TRACK) & 7);
    if (ch <= 0 || !v->n) return;
    ch_on_ch = (uint8_t)((ch - 1) & 15);
    for (unsigned k = 0; k < v->n; k++) {
        ch_on_note[k] = v->note[k];
        send((uint8_t)(0x90 | ch_on_ch), v->note[k], VELOCITY);
    }
    ch_on_n = v->n;
    ch_on_held = (uint8_t)held;
    ch_on_left = held ? 0 : HOLD_TICKS;
}

/* ---- CHORDS, the trig mode: a key plays its slot's chord through the call
 * stock's CHROMATIC note makes (one per voice), so the arpeggiator and the
 * KEY take it as keys held. Not stock's CHROMATIC note itself: it keeps a
 * held note in one of 16 cells, note % 16, so two voices 16 apart (F#3 and
 * A#4) shared a cell and the first never got its note-off (image 36, D#m7).
 * The notes a key turned on are kept here and turned off on its release,
 * whatever the slot became since. ---- */

DATA uint8_t ch_held_n[CH_SLOTS], ch_held_t[CH_SLOTS];
DATA uint8_t ch_held[CH_SLOTS][CH_VOICES];
DATA uint8_t ch_current[8];     /* the slot each MIDI track last played + 1, 0 none (TURING, later) */
DATA uint32_t ch_held_at[CH_SLOTS];

/* The note events stock's 0x4009e9a8 posts, one record each: {0x46 on /
 * 0x4a off, 8, note, velocity, time, length}. Posted from its one static
 * record, a chord's four were one note four times by the time the sys task
 * read them (live recording kept the last voice only, 4 Nov 2026 under the
 * port); a ring of records keeps each voice. */
enum { EV_RING = 16, EV_B = 12 };
DATA uint8_t ch_ev[EV_RING][EV_B];
DATA uint8_t ch_ev_next;

static void post(unsigned code, unsigned note, unsigned vel, uint32_t length) {
    uint8_t *r = ch_ev[ch_ev_next];
    ch_ev_next = (uint8_t)((ch_ev_next + 1) % EV_RING);
    uint32_t t = U32(EV_TIME);
    r[0] = (uint8_t)code; r[1] = 8; r[2] = (uint8_t)note; r[3] = (uint8_t)vel;
    r[4] = (uint8_t)(t >> 24); r[5] = (uint8_t)(t >> 16); r[6] = (uint8_t)(t >> 8); r[7] = (uint8_t)t;
    r[8] = (uint8_t)(length >> 24); r[9] = (uint8_t)(length >> 16); r[10] = (uint8_t)(length >> 8); r[11] = (uint8_t)length;
    FN(QUEUE_POST, uint32_t, const uint8_t *)(SYS_QUEUE, r);
}

/* ---- CHORDS on a WAVE track (audio mode) ----
 * WAVE CF's machine is a FLEX track signed 'W','V',1 in its Part (wavecf.s
 * wc_sig); CHORDS serves it only when that WAVE CF plays CHORDS' chords (it
 * defines wcf_chords_api: hooks.s ch_wave_ok). There trig mode 2, SLOTS on the
 * other audio tracks, is CHORDS: a key gates the track through stock's
 * CHROMATIC key and WAVE asks ch_wave_chord for the notes at its START (the
 * chord as built at the keys' octave 3, moved 12 a step). A step holds a
 * chord as its CHRD lock 32 + slot (WAVE's SL1..SL16) and its TUNE lock, the
 * bass: the chooser (TRIG + UP) and live recording write both. */

int32_t ch_wave_ok(void);       /* hooks.s: nonzero when WAVE CF in the image plays CHORDS' chords */

static unsigned wave_track(unsigned t) {
    if (!ch_wave_ok()) return 0;
    uint32_t b = U32(BANK_PTR);
    if (b < 0x40000000u || t > 7) return 0;
    uint32_t part = b + PART_OFF + (U8(UI_PART) & 3) * PART_STRIDE;
    if (U8(part + 0x22 + t) != 1) return 0;                 /* FLEX */
    uint32_t sig = part + 0x3c + 30 * t;
    return U8(sig) == 'W' && U8(sig + 1) == 'V' && U8(sig + 2) == 1;
}

/* Where CHORDS answers: 1 in MIDI mode, 2 on a WAVE track in audio mode, 3 on another machine (its arp plays the notes),
 * 0 elsewhere. */
static unsigned here(void) {
    if (U32(MIDI_MODE)) return 1;
    unsigned t = U8(AUDIO_TRACK) & 7;
    return wave_track(t) ? 2 : ch_machine(t) ? 3 : 0;
}

unsigned ch_here(void) {        /* hooks.s CH_HERE */
    return here();
}

static unsigned ui_track(void) {
    return (U32(MIDI_MODE) ? U8(UI_TRACK) : U8(AUDIO_TRACK)) & 7;
}

DATA uint8_t ch_acur[8];        /* the slot each WAVE track last played + 1, 0 none */
DATA uint8_t ch_akey[CH_SLOTS]; /* a chord key held on an audio track: stock's key index + 1, AKEY_OLD another took over */
DATA uint8_t ch_akey_t[CH_SLOTS];
enum { AKEY_OLD = 0xff };

static uint8_t *current(void) {
    return U32(MIDI_MODE) ? ch_current : ch_acur;
}

/* A MIDI note as WAVE's TUNE (raw 64 = C3 = MIDI 48, raw 40..88), by octaves into its range. */
static unsigned wave_tune(unsigned note) {
    int r = (int)note + 16;
    while (r < 40) r += 12;
    while (r > 88) r -= 12;
    return (unsigned)r;
}

int32_t ch_qz_oct(void);        /* hooks.s: SCALE QUANTIZER's octave, 0 without it */

/* The octave CHROMATIC and CHORDS keys play on a WAVE track, as the CHROMATIC
 * keyboard prints it: stock's word (0 / 1), or SCALE QUANTIZER's -4..+4. */
static int audio_octave(void) {
    return U32(OCT_WORD) ? 1 : ch_qz_oct();
}

/* WAVE's START (wavecf.s wc_start, the frame interrupt): the chord of track t,
 * how many notes; 0: WAVE's own chord (CHRD 0..31). CHRD 48, TRCK: the track's chord (MACHINE ARP). While a chord key plays
 * a slot: its notes as built (iv above C3, MIDI 48) at octave 3 (as MIDI's
 * keys show theirs), moved 12 a step of the keys' octave, *p set to it (TUNE plays no part); else CHRD 32..47's slot, its
 * intervals above the bass, p the step's TUNE (the bass). */
enum { CH_TRCK = 48 };
int ch_wave_chord(unsigned t, unsigned chrd, int8_t *iv, int32_t *p) {
    if (!ch_ready || t > 7) return 0;
    if (!ch_wlive[t] && chrd >= CH_TRCK) {
        int n = ch_track_iv(t, *p, iv);
        if (!n) iv[0] = 0;
        return n ? n : 1;
    }
    unsigned live = ch_wlive[t] != 0, s = live ? ch_wlive[t] - 1u : chrd - 32u;
    const ChVoicing *v = &ch_wv;
    if (ch_wlive[t] != WV_AUDITION) {
        if (s >= CH_SLOTS) return 0;
        const ChSlot *b = ch_slots_play(t);
        v = &(b ? b : ch_bank[U8(UI_BANK) & 15])[s].v;
    }
    if (!v->n) {                                            /* an empty slot: the bass alone */
        iv[0] = 0;
        return 1;
    }
    unsigned ref = live ? 48u : v->note[0];
    for (unsigned k = 0; k < v->n; k++) iv[k] = (int8_t)(v->note[k] - ref);
    if (live) *p = ch_wlive[t] == WV_AUDITION ? 0 : 12 * 256 * (audio_octave() - AUDIO_OCT0);   /* the page's chord: as built, as on MIDI */
    return v->n;
}

DATA ChVoicing ch_played = {0, {0}};    /* the chord last played on a track, or the keys held together */

static void audio_key(unsigned key, unsigned edge) {
    if (edge) {
        const ChVoicing *v = &slots()[key].v;
        unsigned t = U8(AUDIO_TRACK) & 7, wave = here() == 2;
        if (ch_akey[key] || !v->n) return;
        unsigned i = 12;                                    /* stock's key for the gate: the pitch is ch_wave_chord's */
        ch_wlive[t] = (uint8_t)(key + 1);
        int bass = (int)v->note[0] + 12 * (audio_octave() - AUDIO_OCT0);
        unsigned raw = wave_tune(bass < 0 ? (unsigned)(bass % 12 + 12) : (unsigned)bass);
        ch_ar_key(t, key, raw, 1);
        FN(AKEY, unsigned, unsigned, unsigned)(t, i, 1);
        /* Live recording: stock's key placed the trig (REC_TRIG at the recorder's context) and a TUNE
         * lock of its own key; the same step gets the chord as played: TUNE its bass (with the keys'
         * octave), CHRD 32 + slot (WAVE's SL), as the chooser places one. */
        if (U32(LIVE_REC) && !U32(FUNC_HELD)) {
            int step = (int)FN(REC_TRIG, unsigned, uint32_t)(t, U32(REC_CTX));
            if (step >= 0) {
                FN(LOCK_WRITE, unsigned, unsigned, unsigned, unsigned, uint32_t)(
                    t, 0, raw, (unsigned)step, U32(REC_CTX));
                if (wave) FN(LOCK_WRITE, unsigned, unsigned, unsigned, unsigned, uint32_t)(t, 2, 32 + key, (unsigned)step, U32(REC_CTX));
            }
        }
        /* Every chord key is the same key to stock, so only the newest one's release may end the note. */
        for (unsigned k = 0; k < CH_SLOTS; k++) if (ch_akey[k] && ch_akey_t[k] == t) ch_akey[k] = AKEY_OLD;
        ch_akey[key] = (uint8_t)(i + 1);
        ch_akey_t[key] = (uint8_t)t;
        ch_acur[t] = (uint8_t)(key + 1);
        ch_played = *v;
        return;
    }
    if (!ch_akey[key]) return;
    if (ch_akey[key] == AKEY_OLD) {
        ch_akey[key] = 0;
        return;
    }
    unsigned t = ch_akey_t[key];
    FN(AKEY, unsigned, unsigned, unsigned)(t, ch_akey[key] - 1u, 0);
    if (ch_wlive[t] == key + 1) ch_wlive[t] = 0;
    ch_ar_key(t, key, 0, 0);
    ch_akey[key] = 0;
}

/* A MIDI track's notes on (as pitches), each posted to the recorder as the key that plays it; those that sound are kept in
 * note[]; -> how many. The lowest first: live recording's NOTE, the rest NOT2-4. */
static unsigned notes_on(unsigned t, const ChVoicing *v, int shift, uint8_t *note) {
    /* the track's VEL, as stock's CHROMATIC note reads it (0x400436ac) */
    unsigned vel = U8(U32(BANK_PTR) + U8(UI_PART) * 0x18b2u + t * 0x20u + 0x8f163u), n = 0;
    for (unsigned k = 0; k < v->n; k++) {
        int x = (int)v->note[k] + shift;
        if (x < 0 || x > 127) continue;
        note[n++] = (uint8_t)x;
        FN(NOTE_EVT, unsigned, unsigned, unsigned, unsigned)(t, (unsigned)x, vel, 0);
        post(0x46, (unsigned)ch_harm_key(t, x), vel, 0);        /* the recorder: the key that plays it */
    }
    return n;
}

static void notes_off(unsigned t, const uint8_t *note, unsigned n, uint32_t at) {
    uint32_t length = U32(NOW) - at;
    for (unsigned k = 0; k < n; k++) {
        FN(NOTE_EVT, unsigned, unsigned, unsigned, unsigned)(t, note[k], 0, 0);
        post(0x4a, (unsigned)ch_harm_key(t, note[k]), 0, length);
    }
}

void ch_chord_key(unsigned key, unsigned edge) {
    ready();
    key &= 15;
    if (!U32(MIDI_MODE)) {
        audio_key(key, edge);
        return;
    }
    if (edge) {
        const ChVoicing *v = &slots()[key].v;
        unsigned t = U8(UI_TRACK) & 7;
        if (ch_held_n[key] || !v->n) return;
        /* as built at CHROMATIC's default octave, moved by the keys' octave (FUNC + LEFT / RIGHT) */
        unsigned n = notes_on(t, v, 12 * ((int)U32(MIDI_OCT) - MIDI_OCT0), ch_held[key]);
        if (!n) return;
        ch_held_at[key] = U32(NOW);
        ch_held_n[key] = (uint8_t)n;
        ch_held_t[key] = (uint8_t)t;
        ch_current[t] = (uint8_t)(key + 1);
        ch_played = *v;
        return;
    }
    notes_off(ch_held_t[key], ch_held[key], ch_held_n[key], ch_held_at[key]);
    ch_held_n[key] = 0;
}

/* ---- a MIDI track's CHROMATIC key (hooks.s ch_midi_key_hook, stock's 0x40043664) ----
 * With MACHINE ARP the track's chord sounds, on the key's note taken onto the scale when the track follows it. -> 1: done
 * here; 0: stock plays the key (no chord, the note as it is). */
enum { KEYS = 8 };
DATA uint8_t ch_mk_n[KEYS] = {0}, ch_mk_t[KEYS] = {0}, ch_mk_key[KEYS] = {0};
DATA uint8_t ch_mk[KEYS][CH_VOICES] = {{0}};
DATA uint32_t ch_mk_at[KEYS] = {0};
DATA uint8_t ch_down = 0;               /* the single notes held now, in ch_played */
unsigned ch_sc_follows(unsigned t);

static void mk_off(unsigned i) {
    notes_off(ch_mk_t[i], ch_mk[i], ch_mk_n[i], ch_mk_at[i]);
    ch_mk_n[i] = 0;
}

unsigned ch_midi_key(unsigned t, unsigned key, unsigned edge) {
    const ChTrack *a = ch_track(1, t & 7);
    if (!a || !U32(MIDI_MODE)) return 0;
    if (!edge) {
        if (ch_down) ch_down--;
        for (unsigned i = 0; i < KEYS; i++)
            if (ch_mk_n[i] && ch_mk_t[i] == t && ch_mk_key[i] == key) {
                mk_off(i);
                return 1;
            }
        return 0;
    }
    if (key > 127 || edge != 1) return 0;
    int32_t scale = ch_scale(t);
    int note = ch_harm_sound(t, (int)key);              /* under HARM the key's degree already */
    if (note < 0) return 0;
    if (a->flags & CT_STAY && ch_sc_follows(t)) note = ch_snap(scale, note);
    ChVoicing v = {1, {(uint8_t)note}};
    if (a->shape) {
        ch_chord(scale, (unsigned)note, a->shape, a->voice, &v);
        ch_played = v;
        ch_down = 0;
    } else {
        if (!ch_down) ch_played.n = 0;
        ch_down++;
        if (ch_played.n < CH_VOICES) ch_toggle(&ch_played, (unsigned)note);
        if ((unsigned)note == key || ch_harm_key(t, note) == (int)key) return 0;
    }
    unsigned i = 0;
    while (i < KEYS && ch_mk_n[i] && !(ch_mk_t[i] == t && ch_mk_key[i] == key)) i++;
    if (i == KEYS || !v.n) return 1;
    if (ch_mk_n[i]) mk_off(i);
    ch_mk_n[i] = (uint8_t)notes_on(t, &v, 0, ch_mk[i]);
    ch_mk_t[i] = (uint8_t)t;
    ch_mk_key[i] = (uint8_t)key;
    ch_mk_at[i] = U32(NOW);
    return 1;
}

DATA uint32_t ch_ns_on = 0;     /* nonzero while the saved chords' editor holds the knobs and trig keys (ch_layer pushed) */

/* The trig LEDs in CHORDS: a slot that holds a chord green, a key held
 * yellow, an empty slot dark. */
void ch_leds(void) {
    ready();
    const ChSlot *bank = slots();
    for (unsigned k = 0; k < CH_SLOTS; k++) {
        unsigned held = ch_held_n[k] != 0 || ch_akey[k] != 0 || (ch_ns_on && k == ch_slot), full = bank[k].v.n != 0;
        FN(SET_LEVEL, unsigned, unsigned)(2 * k, held ? 15 : 0);
        FN(LED_ON, unsigned)(2 * k);
        FN(SET_LEVEL, unsigned, unsigned)(2 * k + 1, held || full ? 15 : 0);
        FN(LED_ON, unsigned)(2 * k + 1);
    }
}

/* ---- chords.work, through STORE (modules/store/README.md), client 8 ----
 * 'CHRD', version 1, payload length CH_FILE_B, CRC-32; then ch_pack's
 * payload: every bank's sixteen slots. Written at the bank writer and before
 * the project store when it changed; chords.strd is its copy at the project
 * store, copied back at a reload. As TURING's turing.work. */

enum { MAGIC = 0x43485244u, VERSION = 1u };
static const char WORK[] = "%s/chords.work", STRD[] = "%s/chords.strd", BAK[] = "%s/chords.bak";

int32_t  ch_file_path(const char *format, char *out);
int32_t  ch_file_open(const char *path, const char *mode);
int32_t  ch_file_read(void *buffer, uint32_t length);
int32_t  ch_file_write(const void *buffer, uint32_t length);
void     ch_file_close(void);
uint32_t ch_file_crc(const void *buffer, uint32_t length);
void     ch_file_refuse(void);
extern char    ch_path[260], ch_path2[260];
extern uint8_t ch_fbuf[CH_FILE_B], ch_fsaved[CH_FILE_B];       /* hooks.s, in the image: zero at boot */
DATA uint8_t ch_nowrite, ch_backup;
_Static_assert(CH_FILE_B == 3584, "hooks.s reserves 3584 bytes for ch_fbuf and ch_fsaved");

static unsigned same(const void *a, const void *b, uint32_t n) {
    const uint8_t *x = a, *y = b;
    while (n--) if (*x++ != *y++) return 0;
    return 1;
}

static void copy_bytes(void *dst, const void *src, uint32_t n) {
    uint8_t *d = dst;
    const uint8_t *s = src;
    while (n--) *d++ = *s++;
}

static int32_t file_copy(const char *to, const char *from) {
    ch_file_path(to, ch_path);
    ch_file_path(from, ch_path2);
    return (int32_t)FN(F_COPY, const char *, const char *, uint32_t)(ch_path, ch_path2, 0);
}

static void fresh(void) {
    ch_ready = 0;
    ready();
    ch_pack(ch_bank, ch_fsaved);
}

static void save(void) {
    if (ch_nowrite) return;
    ready();
    ch_pack(ch_bank, ch_fbuf);
    if (same(ch_fbuf, ch_fsaved, CH_FILE_B)) return;
    if (ch_backup) {
        ch_backup = 0;
        file_copy(BAK, WORK);
    }
    uint32_t head[4] = {MAGIC, VERSION, CH_FILE_B, ch_file_crc(ch_fbuf, CH_FILE_B)};
    ch_file_path(WORK, ch_path);
    if (ch_file_open(ch_path, "w") < 0) return;
    int32_t ok = ch_file_write(head, sizeof head) == 1 && ch_file_write(ch_fbuf, CH_FILE_B) == 1;
    ch_file_close();
    if (ok) copy_bytes(ch_fsaved, ch_fbuf, CH_FILE_B);
}

static void load(void) {
    uint32_t head[4];
    ch_nowrite = 0;
    ch_backup = 0;
    fresh();
    ch_file_path(WORK, ch_path);
    if (ch_file_open(ch_path, "r") < 0) return;
    unsigned good = ch_file_read(head, sizeof head) == 1 && head[0] == MAGIC && head[1] == VERSION
                 && head[2] == CH_FILE_B && ch_file_read(ch_fbuf, CH_FILE_B) == 1;
    ch_file_close();
    if (!good || ch_file_crc(ch_fbuf, CH_FILE_B) != head[3]) {
        ch_nowrite = 1;
        ch_file_refuse();
        return;
    }
    ch_unpack(ch_fbuf, ch_bank);
    ch_pack(ch_bank, ch_fsaved);
}

void ch_st_loadall_post(void)  { load(); }
void ch_st_loadmask_post(void) { load(); }
void ch_st_newproj(void) {
    ch_nowrite = 0;
    ch_backup = 0;
    fresh();
}
void ch_st_bankw_post(void) { save(); }
void ch_st_pstore_pre(void) { save(); }
void ch_st_pstore_post(void) {
    if (!ch_nowrite) file_copy(STRD, WORK);
}
void ch_st_preload_post(void) {
    if (file_copy(WORK, STRD) >= 0) load();
    else ch_st_newproj();
}
void ch_answer(unsigned answer) {
    if (!answer) return;
    if (answer == 2) ch_backup = 1;
    ch_nowrite = 0;
    ch_fsaved[0] = 0xff;                        /* an n of 255: matches nothing, the next save writes */
}

/* ---- the rows ----
 * The notes a track plays, as a list's rows (UP / DOWN) whose knobs edit as they turn. MIDI NOTE SETUP shows its own here
 * (ch_ns_*); AMP SETUP (MACHINE ARP) and the kits menu (KITS) show theirs through ch_host_row and ch_row_*.
 *
 *   CHORD       the track's: A SHPE, B STYL, C BASS, what a key plays; D SCAL, KIT the Part's scale, OFF (KEY: a MIDI
 *               track with ARP SETUP's KEY of its own); F HARM on a MIDI track
 *   SCALE       on a track without a chord: its SCAL alone (ROW_FOLLOW)
 *   SCALE       the Part's: A KEY, B SCAL (push: the chooser)
 *   CHORD 01    the Part's saved chords: SHPE STYL BASS, D DEGR (ROOT without a scale), E OCT; the trig keys choose and
 *               play one, with FUNC they type its notes; YES fills when all are empty, FUNC + YES keeps the chord played last
 *
 * Without MACHINE ARP there is no CHORD row: NOTE SETUP has the Part's SCALE (with FOLW, HARM) and the bank's sixteen. */
extern const uint8_t ch_layer[];
uint8_t  ch_win_t, ch_win_b;    /* the track and bank shown */
char     ch_text[16];

static void text(uint32_t font, uint32_t s, int x, int y, const char *t) {
    FN(TEXT, uint32_t, uint32_t, int, int, int, const char *)(font, s, x, y, -1, t);
}

static int width(uint32_t font, const char *t) {
    return (int)FN(TWIDTH, uint32_t, int, const char *)(font, -1, t);
}

static void fill(uint32_t s, int x1, int y1, int x2, int y2, int mode) {
    FN(FILL, uint32_t, int, int, int, int, int)(s, x1, y1, x2, y2, mode);
}

static const char *const note_names[12] = {"C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"};
static const char *const degrees[9] = {"I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"};

static char *put_s(char *p, const char *s) {
    while (*s) *p++ = *s++;
    return p;
}

static char *put_u(char *p, unsigned v) {
    char d[4];
    unsigned n = 0;
    do { d[n++] = (char)('0' + v % 10); v /= 10; } while (v);
    while (n) *p++ = d[--n];
    return p;
}

static int clampi(int v, int lo, int hi) {
    return v < lo ? lo : v > hi ? hi : v;
}

/* As stock's NOTE page and its locks: 60 is C4, so OCT n builds on C(n - 1). */
static const char *note_name(unsigned n) {
    char *p = put_s(ch_text, note_names[n % 12]);
    p = n < 12 ? put_s(p, "-1") : put_u(p, n / 12 - 1);
    *p = 0;
    return ch_text;
}

/* The value font has no lower case: the types in four capitals, in ch_types' order. */
static const char *const type_cells[] = {
    "MAJ", "MIN", "7", "MAJ7", "MIN7", "HDIM", "DIM", "DIM7", "AUG", "SUS2", "SUS4",
    "7SU4", "6", "MIN6", "ADD9", "MAD9", "MMA7", "9", "MIN9", "MAJ9", "5",
};
static const char *const style_cells[CH_STYLES] = {"ROOT", "CNTR", "SPRD"};
static const char *const bass_cells[CH_BASSES] = {"OFF", "-1", "-2", "-3"};

enum {
    NS_WIN   = 0x400bc6c0u,     /* long: MIDI NOTE SETUP's window, 0 closed */
    NS_DRAW  = 0x40036548u,     /* (): stock's draw of it (ch_ns_draw_hook, hooks.s) */
    TEXTC    = 0x40013904u,     /* (font, surface, x, y, align, inverse, widest, format, ...): stock's cell text */
    NS_STAGE = 0x460d5cb4u,     /* 6 longs: the TRACK row's values YES stores (bytes 0..5 of the setup) */
    NS_HARM  = 5,               /* the setup's HARM byte (SCALES) */
};
enum { ROW_TRACK = CH_ROW_NONE, ROW_SCALE = CH_ROW_SCALE, ROW_CHORD = CH_ROW_CHORD, ROW_SLOT = CH_ROW_SLOT,
       ROW_FOLLOW = CH_ROW_FOLLOW, ROWS = ROW_FOLLOW };
extern const uint8_t ch_ns_layer[], ch_sc_layer[];
unsigned ch_sc_have(void);
int32_t ch_sc_track(unsigned t);
int32_t ch_sc_part(void);
int32_t ch_sc_ptonic(void);
void ch_sc_short(unsigned id, char *out);
void ch_sc_key_turn(unsigned enc, int delta);
void ch_sc_scale_turn(unsigned enc, int delta);
int ch_sc_detents(unsigned enc, int delta);
void ch_sc_pick(void);
void ch_sc_follow(unsigned on);
void ch_sc_setup_put(unsigned offset, unsigned value);
int32_t ch_sc_setup_byte(unsigned t, unsigned offset);

DATA uint8_t  ch_ns_row = 0;    /* MIDI NOTE SETUP's row, kept from one opening to the next */
DATA uint8_t  ch_ns_pushed = 0; /* ch_ns_layer pushed: NOTE SETUP open on a MIDI track */
DATA uint8_t  ch_ns_sc = 0;     /* the row whose knobs ch_sc_layer takes, 0 not pushed */
DATA int32_t  ch_seen = -2;     /* the Part's scale as drawn */

static const ChSlot *slot_ui(void) {
    return &slots()[ch_slot < CH_SLOTS ? ch_slot : 0];
}

static ChSlot *slot(void) {
    return &slots_edit()[ch_slot];
}

static unsigned ns_open(void) {
    return ch_host || (U32(MIDI_MODE) && U32(NS_WIN));
}

static void redraw(void) {
    if (ch_host) ch_host();
    else FN(NS_DRAW, void)();
    if (ch_ns_on) FN(LEDS, unsigned)(0);
}

/* The scale the track shown plays in, mask << 4 | tonic, -1 none; and the saved chords' (the Part's). */
static int32_t row_scale(void) {
    unsigned t = ui_track();
    if (U32(MIDI_MODE)) return ch_scale(t);
    const ChTrack *a = ch_track(0, t);
    return a && a->flags & CT_OFF ? -1 : ch_ascale();
}

static int32_t slot_scale(void) {
    return ch_track(1, 0) ? ch_ascale() : row_scale();
}

/* NOTE SETUP's rows, in order. */
static unsigned ns_kind(unsigned r) {
    for (unsigned k = 0; k < ROWS; k++) {
        unsigned chord = ch_track(1, 0) != 0;
        if ((k == ROW_SCALE && (chord || !ch_sc_have())) || (k == ROW_CHORD && !chord) || (k == ROW_SLOT && chord)) continue;
        if (!r--) return k;
    }
    return ROWS;
}

static void ns_layers_off(void) {
    if (ch_ns_sc) FN(LPOP, const void *)(ch_sc_layer);
    ch_ns_sc = 0;
    if (!ch_ns_on) return;
    ch_ns_on = 0;
    silence();
    FN(LPOP, const void *)(ch_layer);
    FN(LEDS, unsigned)(0);
}

/* The row's layer: SLOT's takes the knobs, their presses, the trig keys and YES; PART SCALE's and CHORD's the knobs. */
static void ns_layers_on(unsigned kind) {
    if (kind == ROW_SLOT ? ch_ns_on != 0 : kind == ch_ns_sc && !ch_ns_on) return;
    ns_layers_off();
    if (kind == ROW_TRACK) return;
    ready();
    ch_win_t = (uint8_t)ui_track();
    ch_win_b = U8(UI_BANK) & 15;
    if (kind == ROW_SLOT) {
        if (ch_slot >= CH_SLOTS) ch_slot = 0;
        FN(LPUSH, const void *)(ch_layer);
        ch_ns_on = 1;
        FN(LEDS, unsigned)(0);
    } else {
        FN(LPUSH, const void *)(ch_sc_layer);
        ch_ns_sc = (uint8_t)kind;
    }
}

/* hooks.s: NOTE SETUP opened (before its first draw), and closed. */
void ch_ns_opened(void) {
    if (!U32(MIDI_MODE)) return;
    if (ns_kind(ch_ns_row) == ROWS) ch_ns_row = 0;
    if (!ch_ns_pushed) {
        FN(LPUSH, const void *)(ch_ns_layer);
        ch_ns_pushed = 1;
    }
    ns_layers_on(ns_kind(ch_ns_row));
}

void ch_ns_closed(void) {
    ns_layers_off();
    if (ch_ns_pushed) {
        ch_ns_pushed = 0;
        FN(LPOP, const void *)(ch_ns_layer);
    }
}

/* UP / DOWN: the row. */
void ch_ns_ud(unsigned key) {
    if (!ns_open()) { ch_ns_closed(); return; }
    unsigned row = ch_ns_row;
    if (key == 0x33) {
        if (!row) return;
        row--;
    } else if (ns_kind(++row) == ROWS) return;
    ch_ns_row = (uint8_t)row;
    ns_layers_on(ns_kind(row));
    FN(NS_DRAW, void)();
}

/* ---- drawing ---- */

/* The cell text as stock's: centred, the small font. */
static void cell_text(uint32_t s, int cx, int y, const char *t) {
    FN(TEXTC, uint32_t, uint32_t, int, int, int, int, const char *, const char *, const char *)
        (FONT, s, cx, y, 1, 0, "XXXX", "%s", t);
}

/* Cell k of six, its label and value: 20 wide from x 53, the top row's label at y 48, the bottom row's at 21. */
void ch_cell(uint32_t s, unsigned k, const char *label, const char *v) {
    int x = 53 + 20 * (int)(k % 3), y = k < 3 ? 48 : 21;
    fill(s, x + 1, y - 19, x + 18, y + 5, 0);
    cell_text(s, x + 9, y, label);
    cell_text(s, x + 9, y - 11, v);
}

enum { MKII_FLAG = 0x46c8d18cu };    /* long: 1 on an MKII (PANEL.md section 4c) */

/* Under a list: an octave of keys from C, a mark on each the chord plays. */
static void keyboard(uint32_t s, int y, const ChVoicing *v) {
    static const uint8_t white[7] = {0, 2, 4, 5, 7, 9, 11}, black[5] = {1, 3, 6, 8, 10}, at[5] = {0, 1, 3, 4, 5};
    uint32_t on = 0;
    for (unsigned k = 0; k < v->n; k++) on |= 1u << v->note[k] % 12u;
    fill(s, 5, y, 47, y + 11, 1);
    for (unsigned i = 0; i < 7; i++) {
        int x = 6 + 6 * (int)i;
        fill(s, x, y + 1, x + 4, y + 10, 0);
        if (on >> white[i] & 1) fill(s, x + 1, y + 2, x + 3, y + 3, 1);
    }
    for (unsigned i = 0; i < 5; i++) {
        int x = 10 + 6 * at[i];
        fill(s, x, y + 5, x + 2, y + 10, 1);
        if (on >> black[i] & 1) fill(s, x + 1, y + 6, x + 1, y + 8, 0);
    }
    if (U32(MKII_FLAG)) fill(s, 5, y, 47, y + 11, -1);      /* a set pixel is lit there: white keys lit, black keys dark */
}

/* The sixteen saved chords, a box each: filled when it holds one, the one chosen underlined. */
static void boxes(uint32_t s, int x, int y) {
    const ChSlot *b = slots();
    for (unsigned i = 0; i < CH_SLOTS; i++, x += 3) {
        fill(s, x, y, x + 1, b[i].v.n ? y + 3 : y, 1);
        if (i == ch_slot) fill(s, x, y - 2, x + 1, y - 2, 1);
    }
}

/* A shape as the scale lists it: 135 in one, MAJ without; SL1..SL16 a slot. */
enum { SHAPE_SLOT = 32 };

static const char *shape_name(unsigned shape, unsigned scaled) {
    if (!shape) return "OFF";
    if (shape >= SHAPE_SLOT) {
        *put_u(put_s(ch_text, "SL"), shape - SHAPE_SLOT + 1u) = 0;
        return ch_text;
    }
    (void)scaled;
    return shape <= CH_SHAPES ? ch_shape_names[shape - 1] : type_cells[shape - 1 - CH_SHAPES];
}

/* The Part's scale; without MACHINE ARP the track's FOLW and HARM beside it. */
static void scale_draw(uint32_t s) {
    unsigned midi = U32(MIDI_MODE) != 0 && !ch_track(1, 0), t = ui_track();
    int32_t part = ch_sc_part();
    char *p = ch_text;
    ch_cell(s, 0, "KEY", note_names[ch_sc_ptonic() % 12]);
    if (part < 0) p = put_s(p, "OFF");
    else {
        ch_sc_short((unsigned)part >> 4, p);
        while (*p) p++;
    }
    *p = 0;
    ch_cell(s, 1, "SCAL", ch_text);
    ch_cell(s, 2, midi ? "FOLW" : "", !midi ? "" : ch_sc_follows(t) ? "ON" : ch_sc_track(t) >= 0 ? "KEY" : "OFF");
    ch_cell(s, 3, "", "");
    ch_cell(s, 4, "", "");
    ch_cell(s, 5, midi ? "HARM" : "", !midi ? "" : ch_sc_setup_byte(t, NS_HARM) > 0 ? "ON" : "OFF");
}

/* The cell of a track's SCAL: whether it plays in the Part's scale. */
static void follow_cell(uint32_t s, const ChTrack *a) {
    unsigned midi = U32(MIDI_MODE) != 0, t = ui_track();
    unsigned follows = midi ? ch_sc_follows(t) : !(a->flags & CT_OFF);
    int32_t own = midi && !follows ? ch_sc_track(t) : -1;
    ch_cell(s, 3, "SCAL", follows ? "KIT" : own >= 0 ? "KEY" : "OFF");
    if (own < 0) return;
    char *p = put_s(put_s(ch_text, "KEY: "), note_names[(own & 15) % 12]);      /* ARP SETUP's KEY */
    *p++ = ' ';
    ch_sc_short((unsigned)own >> 4, p);
    text(FONT, s, 5, 19, ch_text);
}

/* The chord a key plays on this track, on the scale's tonic. */
static void track_chord(const ChTrack *a, int32_t scale, ChVoicing *v) {
    unsigned root = 48u + (scale < 0 ? 0 : (unsigned)scale & 15);
    if (a->shape >= SHAPE_SLOT) *v = slots()[(a->shape - SHAPE_SLOT) & 15].v;
    else ch_chord(scale, root, a->shape, a->voice, v);
}

static void chord_draw(uint32_t s) {
    unsigned midi = U32(MIDI_MODE) != 0, t = ui_track(), src;
    const ChTrack *a = ch_track(midi, t);
    if (!a) return;
    int32_t scale = row_scale();
    unsigned scaled = ch_scaled(scale), shape = a->shape < SHAPE_SLOT ? ch_shape_as(a->shape, scaled) : a->shape;
    char *p = put_s(ch_text, "SRC: ");
    src = !midi && ch_src_chord(t, p);
    unsigned plain = src || !shape || shape >= SHAPE_SLOT;
    if (src) text(FONT, s, 5, 7, ch_text);
    else if (shape) {
        ChVoicing v;
        track_chord(a, scale, &v);
        if (v.n) keyboard(s, 3, &v);
    }
    ch_cell(s, 0, "SHPE", src ? "--" : shape_name(shape, scaled));
    ch_cell(s, 1, "STYL", plain ? "--" : style_cells[(a->voice & 15) % CH_STYLES]);
    ch_cell(s, 2, "BASS", plain ? "--" : bass_cells[a->voice >> 4 & 3]);
    follow_cell(s, a);
    ch_cell(s, 4, "", "");
    ch_cell(s, 5, midi ? "HARM" : "", !midi ? "" : ch_sc_setup_byte(t, NS_HARM) > 0 ? "ON" : "OFF");
}

/* What the arp of the machine track shown goes over: its chord. */
void ch_chord_label(char *out) {
    char name[12], *p = put_s(out, "PLAYS ");
    const ChTrack *a = ch_track(0, ui_track());
    if (!a) return;
    unsigned scaled = ch_scaled(row_scale()), src = ch_src_chord(ui_track(), name);
    unsigned shape = a->shape < SHAPE_SLOT ? ch_shape_as(a->shape, scaled) : a->shape;
    *put_s(p, src ? name : shape ? shape_name(shape, scaled) : "NOTE") = 0;
}

static void follow_draw(uint32_t s) {
    const ChTrack *a = ch_track(0, ui_track());
    if (!a) return;
    for (unsigned k = 0; k < 6; k++) if (k != 3) ch_cell(s, k, "", "");
    follow_cell(s, a);
}

static unsigned bank_empty(void) {
    unsigned n = 0;
    for (unsigned i = 0; i < CH_SLOTS; i++) n |= slots()[i].v.n;
    return !n;
}

/* How the slot's chord is made in this scale; 0: empty, or its notes alone (USER). */
static unsigned slot_made(const ChSlot *c, int32_t scale, ChMade *m) {
    m->shape = 0;
    m->voice = (uint8_t)(c->spread % CH_STYLES | (c->inv & 3) << 4);
    m->root = (uint8_t)(c->oct * 12 + c->root);
    return ch_made(scale, &c->v, m);
}

static void slot_cells(uint32_t s) {
    const ChSlot *c = slot_ui();
    int32_t scale = slot_scale();
    unsigned scaled = ch_scaled(scale);
    ChMade m;
    unsigned made = slot_made(c, scale, &m);
    ch_cell(s, 0, "SHPE", made ? shape_name(m.shape, scaled) : c->v.n ? "USER" : "--");
    ch_cell(s, 1, "STYL", made ? style_cells[m.voice & 15] : "--");
    ch_cell(s, 2, "BASS", made ? bass_cells[m.voice >> 4] : "--");
    int d = made && scaled ? ch_degree(scale, m.root) : -1;
    ch_cell(s, 3, scaled ? "DEGR" : "ROOT", !made ? "--" : !scaled ? note_names[m.root % 12] : d < 0 ? "--" : degrees[d]);
    *put_u(ch_text, m.root < 12 ? 0 : m.root / 12u - 1) = 0;
    ch_cell(s, 4, "OCT", made ? ch_text : "--");
    ch_cell(s, 5, "", "");
}

static void slot_draw(uint32_t s) {
    const ChSlot *c = slot_ui();
    slot_cells(s);
    boxes(s, 5, 18);
    if (c->v.n) keyboard(s, 3, &c->v);
    else if (bank_empty()) text(FONT, s, 5, 7, "YES: FILL");
}

/* A row's name in a list, 11 bytes, and its cells with what goes under the list. */
void ch_row_name(unsigned kind, char *out) {
    char *p = put_s(out, kind == ROW_TRACK ? "TRACK" : kind == ROW_SCALE || kind == ROW_FOLLOW ? "SCALE"
                         : kind == ROW_CHORD ? "CHORD" : "CHORD ");
    if (kind == ROW_SLOT) {
        if (ch_slot < 9) *p++ = '0';
        p = put_u(p, ch_slot + 1u);
    }
    *p = 0;
}

void ch_row_draw(uint32_t s, unsigned kind) {
    ready();
    ch_seen = ch_sc_part();
    if (kind == ROW_SCALE) scale_draw(s);
    else if (kind == ROW_FOLLOW) follow_draw(s);
    else if (kind == ROW_CHORD) chord_draw(s);
    else if (kind == ROW_SLOT) slot_draw(s);
}

/* After stock's draw (ch_ns_draw_hook): the list on the left (x 3..51), and the row's cells over stock's. Window
 * coordinates, y from the bottom. */
void ch_ns_draw(void) {
    if (!ns_open() || ch_host) return;
    uint32_t s = U32(NS_WIN) + 36;
    fill(s, 4, 3, 50, 53, 0);
    for (unsigned r = 0, k; (k = ns_kind(r)) != ROWS; r++) {
        int y = 48 - 7 * (int)r;
        ch_row_name(k, ch_text);
        text(FONT, s, 5, y, ch_text);
        if (r == ch_ns_row) fill(s, 4, y - 1, 50, y + 5, -1);
    }
    ch_row_draw(s, ns_kind(ch_ns_row));
    U32(SCRDIRTY) = 1;
}

/* ---- editing ---- */

static void harm_enc(int delta) {
    int32_t h = ch_sc_setup_byte(ui_track(), NS_HARM);
    unsigned v = delta > 0;
    if (h < 0 || (unsigned)(h > 0) == v) return;
    U32(NS_STAGE + 4 * NS_HARM) = v;            /* YES on the TRACK row stores all six */
    ch_sc_setup_put(NS_HARM, v);
}

/* The track's SCAL: right the Part's scale, left none (a MIDI track's own KEY too). */
static void follow_enc(unsigned index, int delta) {
    int by = ch_sc_detents(index, delta);
    if (!by) return;
    if (U32(MIDI_MODE)) ch_sc_follow(by > 0);
    else ch_follow_put(by > 0);
    redraw();
}


static void scale_enc(unsigned index, int delta) {
    unsigned midi = U32(MIDI_MODE) && !ch_track(1, 0);
    if (index == 0) ch_sc_key_turn(index, delta);
    else if (index == 1) ch_sc_scale_turn(index, delta);
    else if (midi && index == 2) follow_enc(index, delta);
    else if (midi && index == 5) harm_enc(delta);
    else return;
    redraw();
}

/* SHPE turned: OFF, the scale's shapes (without a scale the types). A saved chord (an older project's) is past the last. */
static unsigned shape_turn(unsigned shape, unsigned scaled, int by) {
    unsigned n = scaled ? CH_SHAPES : CH_TYPES, base = scaled ? 0 : CH_SHAPES;
    int at = shape >= SHAPE_SLOT ? (int)(n + 1) : shape ? (int)(ch_shape_as(shape, scaled) - base) : 0;
    unsigned x = (unsigned)clampi(at + by, 0, (int)n);
    return x ? base + x : 0;
}

static unsigned voice_turn(unsigned voice, unsigned index, int by) {
    unsigned style = (voice & 15) % CH_STYLES, bass = voice >> 4 & 3;
    if (index == 1) style = (unsigned)clampi((int)style + by, 0, CH_STYLES - 1);
    else bass = (unsigned)clampi((int)bass + by, 0, CH_BASSES - 1);
    return style | bass << 4;
}

static void chord_enc(unsigned index, int delta) {
    unsigned midi = U32(MIDI_MODE) != 0, t = ui_track();
    ChTrack *a = ch_track(midi, t);
    if (index == 3) follow_enc(index, delta);
    if (index == 5 && midi) {
        harm_enc(delta);
        redraw();
    }
    if (!a || index > 2) return;
    int by = ch_sc_detents(index, delta);
    unsigned src = !midi && ch_src_chord(t, ch_text);
    if (!by || (index && (src || !a->shape || a->shape >= SHAPE_SLOT))) return;
    if (!index) {
        a->shape = (uint8_t)shape_turn(src ? 0 : a->shape, ch_scaled(row_scale()), by);
        if (src) ch_src_track(t);
    } else a->voice = (uint8_t)voice_turn(a->voice, index, by);
    ch_track_done();
    redraw();
}

/* The slot takes notes; what chords.work keeps beside them says how they were made. */
static void slot_put(ChSlot *c, const ChVoicing *v, const ChMade *m) {
    unsigned r, t;
    ch_slot_clear(c);
    c->v = *v;
    c->mode = CH_MODE_NOTES;
    if (ch_identify(v, &r, &t)) {
        c->root = (uint8_t)r;
        c->type = (uint8_t)t;
    }
    if (!m || m->root > 12 * CH_OCT_MAX + 11) {
        if (v->n) c->oct = (uint8_t)(v->note[0] / 12 > CH_OCT_MAX ? CH_OCT_MAX : v->note[0] / 12);
        return;
    }
    c->root = m->root % 12;
    c->oct = m->root / 12;
    c->spread = m->voice & 15;
    c->inv = m->voice >> 4;
}

static void slot_enc(unsigned index, int delta) {
    ChSlot *c = slot();
    int32_t scale = slot_scale();
    unsigned scaled = ch_scaled(scale);
    ChMade m;
    int by = ch_sc_detents(index, delta);
    if (!by || index > 4) return;
    if (!slot_made(c, scale, &m)) {
        if (index) return;                              /* empty or USER: SHPE makes it one of the scale's */
        unsigned low = c->v.n ? c->v.note[0] : 48;
        m.voice = 0;
        m.shape = 0;
        m.root = (uint8_t)(!scaled ? low : ch_degree(scale, low) >= 0 ? low : low - low % 12u + ch_degree_pc(scale, 0));
        if (by < 0) by = c->v.n ? -1 : 0;
        if (!by) return;
    }
    if (index == 0) {
        m.shape = (uint8_t)shape_turn(m.shape, scaled, by);
        if (!m.shape) {                                 /* OFF: the slot is empty again */
            ch_slot_clear(c);
            silence();
            redraw();
            return;
        }
    } else if (index <= 2) m.voice = (uint8_t)voice_turn(m.voice, index, by);
    else if (index == 3) {
        unsigned oct = m.root / 12u, pc;
        if (scaled) {
            int d = ch_degree(scale, m.root);
            pc = ch_degree_pc(scale, (unsigned)clampi(d + by, 0, (int)ch_degrees(scale) - 1));
        } else pc = (unsigned)clampi(m.root % 12 + by, 0, 11);
        m.root = (uint8_t)(12 * oct + pc);
    } else m.root = (uint8_t)(12 * clampi(m.root / 12 + by, 1, CH_OCT_MAX) + m.root % 12);
    ChVoicing v;
    ch_chord(scale, m.root, m.shape, m.voice, &v);
    slot_put(c, &v, &m);
    sound(&c->v, 0);
    redraw();
}

/* A row's knob (its movement as stock's handlers get it), and an encoder's push: B on PART SCALE, the chooser. */
void ch_row_enc(unsigned kind, unsigned index, int delta) {
    ready();
    if (kind == ROW_SCALE) scale_enc(index, delta);
    else if (kind == ROW_FOLLOW && index == 3) follow_enc(index, delta);
    else if (kind == ROW_CHORD) chord_enc(index, delta);
    else if (kind == ROW_SLOT) slot_enc(index, delta);
}

void ch_row_push(unsigned kind, unsigned code) {
    if (kind == ROW_SCALE && code == 0x39) ch_sc_pick();
}

/* ch_layer and ch_sc_layer. */
void ch_page_enc(unsigned index, int delta) {
    if (!ns_open()) { ch_ns_closed(); return; }
    ch_row_enc(ch_ns_on ? ROW_SLOT : ch_ns_sc, index, delta);
}

void ch_page_push(unsigned code) {
    if (!ns_open()) { ch_ns_closed(); return; }
    ch_row_push(ch_ns_on ? ROW_SLOT : ch_ns_sc, code);
}

/* YES on the SLOT row: an empty bank takes the scale's chords, a triad on each degree and the first again an octave up,
 * then their sevenths. FUNC + YES: the chord played last. */
void ch_key_yes(void) {
    if (!ns_open()) { ch_ns_closed(); return; }
    if (!ch_ns_on || !bank_empty()) return;
    int32_t scale = slot_scale();
    if (!ch_scaled(scale)) scale = 0xab5 << 4;                  /* without one, C major's */
    unsigned n = ch_degrees(scale) < 7 ? ch_degrees(scale) : 7;
    for (unsigned i = 0; i < CH_SLOTS; i++) {
        unsigned d = i & 7, pc = ch_degree_pc(scale, d), low = 48u + ((unsigned)scale & 15);
        if (d > n) continue;
        ChMade m = {(uint8_t)(i < 8 ? 1 : 2), 0, (uint8_t)(d == n ? low + 12 : low + (pc + 12u - low % 12u) % 12u)};
        ChVoicing v;
        ch_chord(scale, m.root, m.shape, 0, &v);
        slot_put(&slots_edit()[i], &v, &m);
    }
    redraw();
}

void ch_key_keep(void) {
    if (!ns_open()) { ch_ns_closed(); return; }
    if (!ch_ns_on) return;
    if (!ch_played.n) {
        FN(NOTIFY, const char *, unsigned)("PLAY A CHORD FIRST", 0x30);
        return;
    }
    slot_put(slot(), &ch_played, 0);
    sound(&slot_ui()->v, 0);
    redraw();
}

/* A trig key on the SLOT row: alone, slot k chosen and heard while held; with FUNC held, the key of the slot's octave
 * (trig 1 = C) in or out of the chord. */
void ch_key_down(unsigned code) {
    if (!ns_open()) { ch_ns_closed(); return; }
    if (!ch_ns_on) return;
    unsigned k = code & 15;
    ready();
    if (U32(FUNC_HELD)) {
        ChVoicing v = slot_ui()->v;
        unsigned oct = slot_ui()->oct;
        if (!ch_toggle(&v, oct * 12u + k)) return;
        slot_put(slot(), &v, 0);
        slot()->oct = (uint8_t)oct;                 /* the keyboard stays where it is */
        sound(&v, 0);
    } else {
        ch_slot = (uint8_t)k;
        sound(&slot_ui()->v, 1);
    }
    redraw();
}

void ch_key_up(unsigned code) {
    if (ch_on_held && (code & 15) == ch_slot) silence();
}

/* ---- the rows in another window (MACHINE ARP's AMP SETUP, the kits menu) ----
 * That window has its own list and layer; ours goes over it for the row's knobs, and for a saved chord the trig keys and
 * YES too. draw draws the window again; kind CH_ROW_NONE: none of ours. */
void ch_host_row(void (*draw)(void), unsigned kind) {
    ch_host = kind == ROW_TRACK ? 0 : draw;
    ns_layers_on(kind);
}

/* ---- the kits menu (KITS' SAVE KIT, titled EDIT KIT with MACHINE ARP) ----
 * The list as it was, wider: beside it the key and scale of the Kit being played, the one a row's YES saves; RIGHT, CHORD FACTORY, the Kit's sixteen saved chords; LEFT goes back. The keys the list has stay its own:
 * ours are RIGHT, LEFT and the knobs, which it leaves unused, and the trig keys, UP / DOWN and YES in CHORD FACTORY. */
enum {
    M_LABELS = 0x460e5e2cu,     /* the stock list: -> its rows' names, */
    M_WIN    = 0x460e5e30u,     /* its window, 0 closed, */
    M_TOP    = 0x460e5e38u,     /* the first row shown, */
    M_AT     = 0x460e5e40u,     /* the cursor, */
    M_ROWS   = 0x460e5e44u,     /* the rows shown and */
    M_COUNT  = 0x460e5e48u,     /* how many there are */
    M_DRAW   = 0x4006d784u,     /* (): its draw (KITS' kits_ldraw) */
    DOTS_V   = 0x40011b94u,     /* (surface, x, y1, y2, mode): NOTE SETUP's lines (0x40036548) ... */
    DOTS_H   = 0x40011a58u,     /* ... (surface, x1, y, x2) ... */
    DOTS_C   = 0x40012004u,     /* ... (surface, x, y1, x, y2, mode) */
    KIT_X    = 53,              /* the cells' left edge, the list's right one */
};
enum { KM_CLOSED, KM_LIST, KM_CHORDS };
extern const uint8_t ch_km_layer[], ch_km2_layer[];
DATA uint8_t  ch_km = 0;        /* what EDIT KIT shows, 0 closed */
DATA uint8_t  ch_km_pushed = 0;
DATA uint8_t  ch_km_opening = 0;    /* the window being made closes the one before */

static void km_list(uint32_t s) {
    unsigned top = U32(M_TOP), n = U32(M_COUNT), rows = U32(M_ROWS);
    for (unsigned r = 0; r < rows && top + r < n; r++) {
        int y = 48 - 7 * (int)r;
        text(FONT, s, 5, y, (const char *)(uintptr_t)U32(U32(M_LABELS) + 4 * (top + r)));
        if (top + r == U32(M_AT)) fill(s, 4, y - 1, KIT_X - 3, y + 5, -1);
    }
    if (top) text(FONT, s, KIT_X - 7, 19, (const char *)ARROW_UP);
    if (top + rows < n) text(FONT, s, KIT_X - 7, 13, (const char *)ARROW_DOWN);
    text(FONT, s, 5, 5, "CHORD FACT >");
}

static void km_chords(uint32_t s) {
    const ChSlot *c = &slots()[ch_slot];
    char *p = ch_text;
    if (ch_slot < 9) *p++ = '0';
    p = put_u(p, ch_slot + 1u);
    *p++ = ' ';
    unsigned r, t;
    if (c->v.n && ch_identify(&c->v, &r, &t)) p = put_s(put_s(p, note_names[r % 12]), type_cells[t]);
    else p = put_s(p, c->v.n ? "USER" : "--");
    *p = 0;
    text(FONT, s, 5, 48, ch_text);
    fill(s, 4, 47, KIT_X - 3, 53, -1);
    boxes(s, 4, 40);
    if (c->v.n) keyboard(s, 20, &c->v);
    else if (bank_empty()) text(FONT, s, 5, 25, "YES: FILL");
    text(FONT, s, 5, 5, "< KIT");
}

/* KITS' draw of EDIT KIT (kits.s kits_ldraw). */
void ch_km_draw(void) {
    if (!U32(M_WIN)) return;
    uint32_t s = U32(M_WIN) + 36;
    int right = (int)U32(s) - 5;
    ready();
    fill(s, 3, 3, right, 0x35, 0);
    if (ch_km == KM_CHORDS) km_chords(s);
    else km_list(s);
    fill(s, KIT_X - 1, 3, right, 0x35, 0);              /* a long name ends at the line */
    FN(DOTS_V, uint32_t, int, int, int, int)(s, KIT_X - 1, 2, 0x36, 1);
    if (ch_km == KM_CHORDS) slot_cells(s);
    else scale_draw(s);
    ch_seen = ch_sc_part();
    FN(DOTS_H, uint32_t, int, int, int)(s, KIT_X - 1, 0x1c, (int)U32(s) - 4);
    FN(DOTS_C, uint32_t, int, int, int, int, int)(s, KIT_X + 19, 2, KIT_X + 19, 0x36, 1);
    FN(DOTS_C, uint32_t, int, int, int, int, int)(s, KIT_X + 39, 2, KIT_X + 39, 0x36, 1);
    U32(SCRDIRTY) = 1;
}

static void km_draw(void) {
    FN(M_DRAW, void)();
}

/* RIGHT and LEFT. */
void ch_km_right(void) {
    if (ch_km != KM_LIST) return;
    ch_km = KM_CHORDS;
    if (ch_slot >= CH_SLOTS) ch_slot = 0;
    ch_host_row(km_draw, ROW_SLOT);
    FN(LPUSH, const void *)(ch_km2_layer);
    FN(WTITLE, uint32_t, const char *, int)(U32(M_WIN), "CHORD FACTORY", 0);
    km_draw();
}

void ch_km_left(void) {
    if (ch_km != KM_CHORDS) return;
    ch_km = KM_LIST;
    FN(LPOP, const void *)(ch_km2_layer);
    ch_host_row(km_draw, ROW_SCALE);
    FN(WTITLE, uint32_t, const char *, int)(U32(M_WIN), "EDIT KIT", 0);
    km_draw();
}

/* UP and DOWN in CHORD FACTORY: the chord before or after, heard. */
void ch_km_ud(unsigned key) {
    if (ch_km != KM_CHORDS || (key == 0x33 ? !ch_slot : ch_slot + 1 >= CH_SLOTS)) return;
    ch_slot = (uint8_t)(key == 0x33 ? ch_slot - 1 : ch_slot + 1);
    sound(&slot_ui()->v, 0);
    redraw();
}

/* KITS' calls: before EDIT KIT opens, once it is open, and as the list closes. */
void ch_km_open(void) {
    ch_km = KM_LIST;
    ch_km_opening = 1;
}

void ch_km_opened(void) {
    ch_km_opening = 0;
    if (!U32(M_WIN)) {
        ch_km = KM_CLOSED;
        return;
    }
    FN(LPUSH, const void *)(ch_km_layer);
    ch_km_pushed = 1;
    ch_host_row(km_draw, ROW_SCALE);
}

void ch_km_closed(void) {
    unsigned was = ch_km;
    if (ch_km_opening) return;
    ch_km = KM_CLOSED;
    if (!ch_km_pushed) return;
    ch_km_pushed = 0;
    if (was == KM_CHORDS) FN(LPOP, const void *)(ch_km2_layer);
    ch_host_row(0, ROW_TRACK);
    FN(LPOP, const void *)(ch_km_layer);
}

/* PAGES' calls: no page of its own, the display tick. */
unsigned ch_page_shown(void) { return 0; }
void ch_page_close(void) {}
void ch_page_open(void) {}

static void up_layer_tick(void);

/* The trig mode over a power cycle. Stock keeps it in DRAM, so a power-up
 * comes back in TRACKS; MIDI mode itself is in battery RAM. CS1_MODE holds
 * "CHRD" while MIDI's trig mode is CHORDS (shown, or kept aside in MODE_AWAY
 * while the audio tracks are shown) and zeros otherwise. The first tick puts
 * CHORDS back where stock left TRACKS / none; later ticks follow the mode. */
enum { CHRD = 0x43485244u };
DATA uint8_t ch_mode_back;

static void mode_tick(void) {
    unsigned midi = U32(MIDI_MODE) != 0;
    if (!ch_mode_back) {
        ch_mode_back = 1;
        if (U32(CS1_MODE) != CHRD) return;
        if (midi && U32(TRIG_MODE) == 0) {
            U32(TRIG_MODE) = 2;
            FN(DRAW_MODE, void)();
        } else if (!midi && (int32_t)U32(MODE_AWAY) < 0) {
            U32(MODE_AWAY) = 2;
        }
        return;
    }
    uint32_t want = (midi ? U32(TRIG_MODE) : U32(MODE_AWAY)) == 2 ? CHRD : 0;
    if (U32(CS1_MODE) != want) U32(CS1_MODE) = want;
}

static void box_tick(void);

/* The rows shown: let go when the window went without its close (the unit left MIDI mode), drawn again when the track, the
 * bank or the scale changed. */
static void ns_tick(void) {
    if (!ch_ns_pushed && !ch_host) return;
    if (!ns_open()) { ch_ns_closed(); return; }
    unsigned t = ui_track(), b = U8(UI_BANK) & 15;
    if (t == ch_win_t && b == ch_win_b && ch_sc_part() == ch_seen) return;
    silence();
    ch_win_t = (uint8_t)t;
    ch_win_b = (uint8_t)b;
    redraw();
    ch_seen = ch_sc_part();
}

void ch_page_tick(void) {
    mode_tick();
    up_layer_tick();
    box_tick();
    if (ch_on_left && !--ch_on_left && !ch_on_held) silence();
    /* A key still held when the keys leave CHORDS or CHROMATIC (another trig mode, audio mode): its release goes
     * elsewhere, so its notes end here. */
    unsigned mode = U32(TRIG_MODE), midi = U32(MIDI_MODE) != 0;
    if (mode != 2 || !midi)
        for (unsigned k = 0; k < CH_SLOTS; k++)
            if (ch_held_n[k]) ch_chord_key(k, 0);
    if (mode != 2 || here() < 2)
        for (unsigned k = 0; k < CH_SLOTS; k++)
            if (ch_akey[k]) audio_key(k, 0);
    if (mode == 2 || !midi) {
        ch_down = 0;
        for (unsigned k = 0; k < KEYS; k++)
            if (ch_mk_n[k]) mk_off(k);
    }
    ns_tick();
}

/* ---- a step's chord: NOTE, NOT2-4 as step locks ----
 * A MIDI track's step locks (pattern + 0x48d0 + t * 0x8b0, + 0x30 + step *
 * 32): NOTE at +0, NOT2-4 at +3..+5, each 64 + its interval above NOTE (64:
 * no voice), 0xff when the step does not lock it. */

static volatile uint8_t *step_locks(uint32_t base, unsigned t, unsigned step) {
    return (volatile uint8_t *)(uintptr_t)(base + U8(UI_PATTERN) * 0x8ed8u + 0x48d0u + t * 0x8b0u + 0x30u
                                           + step * 32u);
}

/* The four lock bytes a voicing writes on MIDI track t: NOTE, then NOT2-4
 * as 64 + each note's interval above it (64: no voice). Under MIDI
 * HARMONY's HARM ON the track plays keys, so each note is written as the key
 * that plays it. */
static void chord_locks(unsigned t, const ChVoicing *v, uint8_t out[CH_VOICES]) {
    int root = ch_harm_key(t, v->note[0]);
    out[0] = (uint8_t)root;
    for (unsigned k = 1; k < CH_VOICES; k++) {
        int x = k < v->n ? 64 + ch_harm_key(t, v->note[k]) - root : 64;
        out[k] = (uint8_t)(x > 127 ? 127 : x < 0 ? 0 : x);
    }
}

/* The slot whose chord the step holds + 1, 0 none. */
static unsigned step_chord(unsigned t, unsigned step, const ChSlot *bank) {
    volatile uint8_t *l = step_locks(U32(BANK_PTR), t, step);
    uint8_t want[CH_VOICES];
    for (unsigned i = 0; i < CH_SLOTS; i++) {
        const ChVoicing *v = &bank[i].v;
        if (!v->n) continue;
        chord_locks(t, v, want);
        unsigned k = 1;
        if (l[0] != want[0]) continue;
        while (k < CH_VOICES && l[2 + k] == want[k]) k++;
        if (k == CH_VOICES) return i + 1;
    }
    return 0;
}

/* The step's chord as the notes it plays, lowest first: NOTE and the
 * NOT2-4 it locks off 64 (under HARM ON, the pitches those keys play). Returns how many; under two (a note alone, no NOTE lock, no
 * step), no chord. */
static unsigned step_voicing(unsigned t, unsigned step, ChVoicing *v) {
    volatile uint8_t *l = step_locks(U32(BANK_PTR), t, step);
    v->n = 0;
    if (l[0] > 127) return 0;
    int root = ch_harm_sound(t, l[0]);
    if (root < 0) return 0;
    v->note[v->n++] = (uint8_t)root;
    for (unsigned k = 1; k < CH_VOICES; k++) {
        unsigned x = l[2 + k], key = l[0] + x - 64u;
        if (x == 64 || x > 127 || key > 127) continue;
        int sounded = ch_harm_sound(t, (int)key);
        unsigned note = (unsigned)sounded, i = 0;
        while (i < v->n && v->note[i] != note) i++;
        if (sounded < 0 || i < v->n) continue;      /* HARM can play two keys on one note: it sounds once */
        i = v->n++;
        while (i && v->note[i - 1] > note) {
            v->note[i] = v->note[i - 1];
            i--;
        }
        v->note[i] = (uint8_t)note;
    }
    if (v->n < 2) v->n = 0;
    return v->n;
}

/* A WAVE track's step locks (pattern + t * 0x91a, + 0x59 + step * 32 + the
 * PLAYBACK slot: TUNE 0, CHRD 2), 0xff unlocked. A chord: CHRD 32 + slot,
 * TUNE its bass (wave_tune). */
static volatile uint8_t *audio_locks(uint32_t base, unsigned t, unsigned step) {
    return (volatile uint8_t *)(uintptr_t)(base + U8(UI_PATTERN) * 0x8ed8u + t * 0x91au + 0x59u + step * 32u);
}

static unsigned audio_chord(unsigned t, unsigned step, const ChSlot *bank) {
    unsigned c = audio_locks(U32(BANK_PTR), t, step)[2] - 32u;
    return c < CH_SLOTS && bank[c].v.n ? c + 1 : 0;
}

/* The step's chord as notes: the slot's, moved to the TUNE lock's bass. */
static unsigned audio_voicing(unsigned t, unsigned step, const ChSlot *bank, ChVoicing *v) {
    unsigned s = audio_chord(t, step, bank);
    v->n = 0;
    if (!s) return 0;
    *v = bank[s - 1].v;
    unsigned tune = audio_locks(U32(BANK_PTR), t, step)[0];
    if (tune <= 127) {
        int d = (int)tune - 16 - (int)v->note[0];
        for (unsigned k = 0; k < v->n; k++) v->note[k] = (uint8_t)(v->note[k] + d);
    }
    return v->n;
}

static void audio_lock(unsigned t, unsigned step, unsigned slot, const ChVoicing *v) {
    volatile uint8_t *ram = audio_locks(U32(BANK_PTR), t, step), *cs1 = audio_locks(CS1_PATTERNS, t, step);
    ram[0] = cs1[0] = (uint8_t)wave_tune(v->note[0]);
    ram[2] = cs1[2] = (uint8_t)(32 + slot);
}

/* ---- CHORDS' box on the main screen (the trig mode's: SLOTS' in audio) ----
 * Its header, where SLOTS shows its page (1-16): the slots holding a chord,
 * n/16. Its picture, under it (x 61..117, y 7..24 from the bottom): the
 * chord shown -- its name and bass, under them its spread (built), VOIX n
 * (LEAD) or EDIT -- and the sixteen slots, a box each, filled when it holds
 * a chord, the chord shown's taller. The chord shown: in GRID RECORDING with
 * trig keys held, the first held step's (no chord on it: none, the slots
 * alone; a chord no slot holds: its name and bass, no slot taller); else the
 * chord the UI track played last. */

static unsigned filled(const ChSlot *bank) {
    unsigned n = 0;
    for (unsigned k = 0; k < CH_SLOTS; k++) n += bank[k].v.n != 0;
    return n;
}

void ch_box_header(void) {
    ready();
    FN(TEXTF, uint32_t, uint32_t, int, int, int, int, const char *, const char *, unsigned)(
        FONT, SCREEN, 0x75, 0x1a, 2, 1, "00/16", "%d/16", filled(slots()));
}

/* The step the box shows: in GRID RECORDING, the first trig key held's
 * step; else -1 (the chord last played). */
static int box_step(void) {
    unsigned held = U8(TRIG_HELD) << 8 | U8(TRIG_HELD + 1), first = 0;
    if (!U32(GRID_REC) || !held) return -1;
    while (!(held >> first & 1)) first++;
    return (int)(U32(STEP_PAGE) + first);
}

void ch_box_picture(void) {
    ready();
    const ChSlot *bank = slots();
    unsigned t = ui_track(), cur = current()[t];
    int at = box_step();
    ChVoicing step = {0, {0}};
    if (at >= 0 && !U32(MIDI_MODE)) {
        cur = at < 64 && here() == 2 && audio_voicing(t, (unsigned)at, bank, &step) ? audio_chord(t, (unsigned)at, bank) : 0;
    } else if (at >= 0) {
        cur = at < 64 && step_voicing(t, (unsigned)at, &step) ? step_chord(t, (unsigned)at, bank) : 0;
    } else if (cur && bank[cur - 1].v.n) {
        step = bank[cur - 1].v;
    }
    (void)cur;
    /* CHROMATIC's octave column (its keyboard picture, the keys cleared) with the keys' octave as
     * CHROMATIC prints it (MIDI: the word - 1); right of it the chord's name */
    FN(BLIT, uint32_t, uint32_t, int, int)(KBD_PIC, SCREEN, 0x3c, 8);
    fill(SCREEN, 78, 7, 117, 24, 0);
    FN(TEXTF, uint32_t, uint32_t, int, int, int, int, const char *, const char *, int)(
        FONT, SCREEN, 0x44, 9, 1, 0, "-0", "%d", U32(MIDI_MODE) ? (int)U32(MIDI_OCT) - 1 : audio_octave());
    if (step.n) {
        char nm[CH_NAME];
        ch_name(&step, nm);
        text(FONT, SCREEN, 81, 13, nm);
    }
}

/* Each display tick: stock draws the box again on its own events, not when
 * a step is held in GRID RECORDING; so when the step shown changes (held,
 * another, let go), the box drawn again (DRAW_MODE: the trig mode's label,
 * box and LEDs). */
DATA int16_t ch_box_at = -1;

static void box_tick(void) {
    int at = here() && U32(TRIG_MODE) == 2 ? box_step() : -1;
    if (at == ch_box_at) return;
    ch_box_at = (int16_t)at;
    FN(DRAW_MODE, void)();
}

/* With the page open and FUNC held the trig keys type notes (ch_key_down:
 * key k = the slot's octave's C + k), so the LED pass shows them as a
 * keyboard (hooks.s ch_kbd_pass), the chord's notes green: SCALES draws it
 * (sc_keyboard: the track's scale in the CHROMATIC keys' colours, tonic
 * yellow, scale red). Without SCALES in the remix, or on KEY OFF, CHORDS
 * draws the same colours for C major (stock's CHROMATIC keyboard). */
void ch_kbd_leds(void) {
    ready();
    const ChSlot *c = slot();
    unsigned first = c->oct * 12u, green = 0;
    for (unsigned k = 0; k < CH_SLOTS; k++)
        for (unsigned v = 0; v < c->v.n; v++)
            if (c->v.note[v] == first + k) green |= 1u << k;
    if (!ch_track(1, 0) && U32(MIDI_MODE) && ch_keyboard(ch_win_t, first, green)) return;
    for (unsigned k = 0; k < CH_SLOTS; k++) {
        unsigned deg = (first + k) % 12u, in = green >> k & 1;
        unsigned red = !in && (0xab5u >> deg & 1), grn = in || (red && deg == 0);
        FN(SET_LEVEL, unsigned, unsigned)(2 * k, red ? 15 : 0);
        FN(LED_ON, unsigned)(2 * k);
        FN(SET_LEVEL, unsigned, unsigned)(2 * k + 1, grn ? 15 : 0);
        FN(LED_ON, unsigned)(2 * k + 1);
    }
}

/* ---- TRIG + UP in GRID RECORDING: the chord chooser ----
 * While trig keys are held on a MIDI track, a layer of ours takes UP (its
 * press only: everything else goes on to stock's). UP opens a window of MAIN
 * MENU's size, drawn as SCALES' chooser (SYSTEM > PERSONALIZE's recipe): the
 * band, CHORDS at the right with an icon, a rule, five rows -- the bank's
 * slots that hold a chord, their number and name, the bass and a built
 * chord's spread at the right -- and the scroll arrows. UP / DOWN move the cursor and sound the
 * chord (HOLD_TICKS); YES copies it on the steps held when the window opened
 * and closes it; NO closes it. The chord already on the first held step is
 * marked with a ticked box, and the cursor starts there.
 *
 * A chord on a step: NOTE its bass, NOT2-4 64 + the other voices' intervals
 * (64, none, for a voice it lacks); VEL and LEN stay. Written as stock's lock
 * editor writes a lock (0x40050e60): the bank's RAM and its battery-backed
 * copy, the edited flags, 0x40027e00; then the track's records again. */

enum {
    TEXTFIT   = 0x40012f88u,    /* (font, width, text) -> the characters that fit */
    ICON      = 0x400128a8u,    /* (icon, surface, x, y) */
};
/* SCALES' chooser: MAIN MENU's 118 x 64 at x -1, STEMS's class 5; five rows
 * 7 apart, the first's bar at 34; the bar from 3 to 107; the mark at 77. */
enum { PK_W = 118, PK_H = 64, PK_DX = -1, PK_CLASS = 5, PK_ROWS = 5, PK_PITCH = 7, PK_ROW0 = 34,
       PK_BAR1 = 3, PK_BAR2 = 107, PK_MARK = 77, PK_RIGHT = 102 };

extern const uint8_t ch_up_layer[], ch_pk_layer[], ch_pk_icon[];
DATA uint8_t  ch_up_pushed;     /* ch_up_layer pushed: trigs held */
DATA uint32_t ch_pk_win;
DATA uint8_t  ch_pk_pushed;
DATA uint8_t  ch_pick;          /* the slot last placed + 1, 0 none */
uint8_t  ch_pk_audio, ch_pk_rows[CH_SLOTS], ch_pk_n, ch_pk_sel, ch_pk_top, ch_pk_mark, ch_pk_t, ch_pk_b;
uint16_t ch_pk_held;
uint32_t ch_pk_page;
char ch_band[24];

static void lock_step(unsigned t, unsigned step, const ChVoicing *v) {
    volatile uint8_t *ram = step_locks(U32(BANK_PTR), t, step), *cs1 = step_locks(CS1_PATTERNS, t, step);
    uint8_t b[CH_VOICES];
    chord_locks(t, v, b);
    ram[0] = cs1[0] = b[0];
    for (unsigned k = 1; k < CH_VOICES; k++) ram[2 + k] = cs1[2 + k] = b[k];
}

static void pk_scroll(void) {
    if (ch_pk_sel < ch_pk_top) ch_pk_top = ch_pk_sel;
    else if (ch_pk_sel >= ch_pk_top + PK_ROWS) ch_pk_top = (uint8_t)(ch_pk_sel - (PK_ROWS - 1));
}

static void pk_draw(void) {
    if (!ch_pk_win) return;
    uint32_t s = ch_pk_win + 36;
    const ChSlot *bank = slots();
    /* The band: the steps the chord goes on. */
    unsigned n = 0;
    for (unsigned k = 0; k < 16; k++) n += ch_pk_held >> k & 1;
    char *p = put_s(ch_band, "CHORD ON ");
    p = put_u(p, n);
    p = put_s(p, n == 1 ? " STEP" : " STEPS");
    *p = 0;
    FN(WTITLE, uint32_t, const char *, int)(ch_pk_win, ch_band, 0);
    FN(WINSIDE, uint32_t)(s);
    int w = (int)U32(s), top = (int)U32(s + 4) - 20;
    text(FONT, s, w - 6 - width(FONT, "CHORDS"), top + 2, "CHORDS");
    FN(ICON, const void *, uint32_t, int, int)(ch_pk_icon, s, 6, top);
    FN(RULE, uint32_t, int, int, int, int)(s, 4, top - 1, w - 6, 1);
    if (ch_pk_top > 0) text(FONT, s, w - 8, PK_ROW0 + 1, (const char *)ARROW_UP);
    if (ch_pk_top + PK_ROWS < ch_pk_n)
        text(FONT, s, w - 8, PK_ROW0 + 1 - (PK_ROWS - 1) * PK_PITCH, (const char *)ARROW_DOWN);
    for (unsigned r = 0; r < PK_ROWS && ch_pk_top + r < ch_pk_n; r++) {
        unsigned row = ch_pk_top + r, i = ch_pk_rows[row];
        int y = PK_ROW0 - (int)r * PK_PITCH;
        const ChSlot *c = &bank[i];
        char name[CH_NAME], line[24];
        ch_name(&c->v, name);
        p = put_u(line, i + 1);
        *p++ = ' ';
        p = put_s(p, name);
        *p = 0;
        text(FONT, s, 4, y + 1, line);
        if (ch_pk_mark == i + 1) text(FONT, s, PK_MARK - 9, y + 1, "\x16");     /* PERSONALIZE's ticked box */
        p = put_s(line, note_name(c->v.note[0]));                                /* the bass */
        *p = 0;
        text(FONT, s, PK_RIGHT - width(FONT, line), y + 1, line);
        if (row == ch_pk_sel) fill(s, PK_BAR1, y, PK_BAR2, y + 6, -1);
    }
    U32(SCRDIRTY) = 1;
}

void ch_pk_closed(void) {
    silence();
    ch_pk_win = 0;
    if (ch_pk_pushed) {
        ch_pk_pushed = 0;
        FN(LPOP, const void *)(ch_pk_layer);
    }
}

void ch_pk_close(void) {
    if (ch_pk_win) FN(WDESTROY, uint32_t *)(&ch_pk_win);
    ch_pk_closed();
}

/* UP with trigs held: the chooser on the bank's chords. */
void ch_trig_up(void) {
    ready();
    unsigned held = U8(TRIG_HELD) << 8 | U8(TRIG_HELD + 1);
    if (!held || ch_pk_win || !here() || here() > 2) return;
    const ChSlot *bank = slots();
    ch_pk_n = 0;
    for (unsigned i = 0; i < CH_SLOTS; i++)
        if (bank[i].v.n) ch_pk_rows[ch_pk_n++] = (uint8_t)i;
    if (!ch_pk_n) {
        FN(NOTIFY, const char *, unsigned)("NO SAVED CHORDS", 0x30);
        return;
    }
    ch_pk_t = (uint8_t)ui_track();
    ch_pk_b = U8(UI_BANK) & 15;
    ch_pk_audio = !U32(MIDI_MODE);
    ch_pk_held = (uint16_t)held;
    ch_pk_page = U32(STEP_PAGE);
    unsigned first = 0;
    while (!(held >> first & 1)) first++;
    unsigned at = ch_pk_page + first;
    ch_pk_mark = (uint8_t)(at >= 64 ? 0 : ch_pk_audio ? audio_chord(ch_pk_t, at, bank) : step_chord(ch_pk_t, at, bank));
    unsigned want = ch_pk_mark ? ch_pk_mark : ch_pick;
    ch_pk_sel = 0;
    for (unsigned r = 0; r < ch_pk_n; r++)
        if (ch_pk_rows[r] + 1u == want) ch_pk_sel = (uint8_t)r;
    ch_pk_top = 0;
    pk_scroll();
    ch_pk_win = FN(WCREATE, int, int, int, int, int, void (*)(void))(PK_W, PK_H, PK_DX, 0, PK_CLASS, ch_pk_closed);
    if (!ch_pk_win) return;
    FN(LPUSH, const void *)(ch_pk_layer);
    ch_pk_pushed = 1;
    pk_draw();
}

/* UP and DOWN in the chooser (with their repeats): one row, the chord heard. */
void ch_pk_ud(unsigned key) {
    if (!ch_pk_win) { ch_pk_closed(); return; }
    if (key == 0x33) {
        if (!ch_pk_sel) return;
        ch_pk_sel--;
    } else {
        if (ch_pk_sel + 1u >= ch_pk_n) return;
        ch_pk_sel++;
    }
    pk_scroll();
    if (!ch_pk_audio) sound(&slots()[ch_pk_rows[ch_pk_sel]].v, 0);   /* MIDI: heard (a WAVE track: not yet) */
    pk_draw();
}

/* YES: the chord on the steps held when the window opened. */
void ch_pk_yes(void) {
    if (!ch_pk_win) { ch_pk_closed(); return; }
    unsigned i = ch_pk_rows[ch_pk_sel], t = ch_pk_t;
    const ChVoicing *v = &slots()[i].v;
    for (unsigned k = 0; k < 16; k++)
        if (ch_pk_held >> k & 1 && ch_pk_page + k < 64) {
            if (ch_pk_audio) audio_lock(t, ch_pk_page + k, i, v);
            else lock_step(t, ch_pk_page + k, v);
        }
    U32(U32(BANK_PTR) + 0x9b332u) = 1;
    U32(PROJECT_EDITED) = 1;
    FN(LOCKS_DONE, void)();
    FN(TRACK_DONE, unsigned)(ch_pk_audio ? t : 8 + t);
    ch_pick = (uint8_t)(i + 1);
    (ch_pk_audio ? ch_acur : ch_current)[t] = (uint8_t)(i + 1);
    ch_pk_close();
    FN(PAGE_DRAW, int)(-1);
}

/* Each display tick (ch_page_tick): ch_up_layer pushed while trig keys are
 * held on a MIDI track with no window of ours, popped when they are let go;
 * the chooser closed when the unit leaves MIDI mode or the bank changes. */
static void up_layer_tick(void) {
    if (ch_pk_win && (!here() || ch_pk_audio != !U32(MIDI_MODE) || ch_pk_b != (U8(UI_BANK) & 15))) ch_pk_close();
    unsigned h = here(), want = h && h < 3 && (U8(TRIG_HELD) | U8(TRIG_HELD + 1)) && !ch_pk_win && !ch_host
                    && !U32(U32(SETUP_WIN) + 8);
    if (want && !ch_up_pushed) {
        FN(LPUSH, const void *)(ch_up_layer);
        ch_up_pushed = 1;
    } else if (!want && ch_up_pushed) {
        FN(LPOP, const void *)(ch_up_layer);
        ch_up_pushed = 0;
    }
}
