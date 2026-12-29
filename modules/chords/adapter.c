/* CHORDS FACTORY: the firmware side of the engine and its editor: MIDI NOTE
 * SETUP's CHORD and VOICES rows on a MIDI track, the page on a WAVE track (or
 * the same two rows in MACHINE ARP's NOTE SETUP, ch_host_row).
 * hooks.s calls in; PAGES opens the page (SRC again on WAVE's page). */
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

/* The whole screen; class 6 gives way to every stock popup. y from the bottom. */
enum { PAGE_W = 128, PAGE_H = 64, PAGE_DX = -1, PAGE_CLASS = 6, CELL_W = 21, BAND = 8 };
/* Centred, a 128-wide window landed one column right, leaving stock's track
 * tab in column 0 (under the port); 130 wide, WCREATE made none. PAGE_DX
 * moves it back. X0: the drawings' left margin. */
enum { X0 = 0 };
/* Ticks of the display loop an edit sounds for (calibrated under the port:
 * INVESTIGATION.md), and the velocity. */
enum { HOLD_TICKS = 60, VELOCITY = 100 };

ChSlot   ch_bank[CH_BANKS][CH_SLOTS];
DATA uint8_t ch_ready;

int32_t ch_scale(unsigned t);           /* hooks.s: SCALES' scale of track t, or -1 */
int ch_harm_key(unsigned t, int pitch);    /* hooks.s: the key that plays pitch on MIDI track t (HARM) */
int ch_harm_sound(unsigned t, int key);    /* hooks.s: the pitch that key plays there, -1 none */
int32_t ch_keyboard(unsigned t, unsigned first, unsigned green);   /* hooks.s: SCALES' sc_keyboard, 0 none drawn */
int32_t ch_channel(unsigned t);         /* hooks.s: the edited Part's CHAN of MIDI track t (0 off, else ch + 1), -1 */

static void ready(void) {
    if (ch_ready) return;
    for (unsigned b = 0; b < CH_BANKS; b++)
        for (unsigned i = 0; i < CH_SLOTS; i++) ch_slot_clear(&ch_bank[b][i]);
    ch_ready = 1;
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

void ch_aud(unsigned t, unsigned slot);         /* hooks.s: MACHINE ARP plays the slot on track t, 16 the end of it */
DATA uint8_t ch_slot = 0;       /* the slot edited, 0..15 */
DATA void (*ch_host)(void) = 0;  /* the audio tracks' NOTE SETUP (MACHINE ARP) shows the editor: its draw */
DATA uint8_t ch_host_t = 0;     /* the machine track ch_aud plays on + 1, 0 none */

static void silence(void) {
    for (unsigned k = 0; k < ch_on_n; k++) send((uint8_t)(0x80 | ch_on_ch), ch_on_note[k], 0);
    if (ch_aud_t) {
        unsigned t = ch_aud_t - 1u;
        if (!(U8(TRIG_HOLD) >> t & 1u)) U32(TRIG_EVT + 4u * t) = 0x40;
        if (ch_wlive[t] == WV_AUDITION) ch_wlive[t] = 0;
        ch_aud_t = 0;
        if (ch_host_t) ch_aud(ch_host_t - 1u, CH_SLOTS);
        ch_host_t = 0;
    }
    ch_on_n = 0;
    ch_on_held = 0;
    ch_on_left = 0;
}

/* The chord on the UI track's channel: held (until the key is let go) or
 * for HOLD_TICKS. */
static unsigned wave_track(unsigned t);

static void sound(const ChVoicing *v, unsigned held) {
    silence();
    if (!U32(MIDI_MODE)) {                          /* a WAVE track: through WAVE, as a chord key */
        unsigned t = U8(AUDIO_TRACK) & 7;
        unsigned wave = wave_track(t);
        if (!v->n || !(wave || ch_host)) return;
        if (wave) {
            ch_wv = *v;
            ch_wlive[t] = WV_AUDITION;
        }
        if (ch_host) {                              /* one voice: the notes one after another */
            ch_aud(t, ch_slot);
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

/* Where CHORDS answers: 1 in MIDI mode, 2 on a WAVE track in audio mode, 0 elsewhere. */
static unsigned here(void) {
    if (U32(MIDI_MODE)) return 1;
    return wave_track(U8(AUDIO_TRACK) & 7) ? 2 : 0;
}

unsigned ch_here(void) {        /* hooks.s CH_HERE */
    return here();
}

static unsigned ui_track(void) {
    return (U32(MIDI_MODE) ? U8(UI_TRACK) : U8(AUDIO_TRACK)) & 7;
}

DATA uint8_t ch_acur[8];        /* the slot each WAVE track last played + 1, 0 none */
DATA uint8_t ch_akey[CH_SLOTS]; /* a chord key held on a WAVE track: stock's key index + 1 */
DATA uint8_t ch_akey_t[CH_SLOTS];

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
 * how many notes; 0: WAVE's own chord (CHRD 0..31). While a chord key plays
 * a slot: its notes as built (iv above C3, MIDI 48) at octave 3 (as MIDI's
 * keys show theirs), moved 12 a step of the keys' octave, *p set to it (TUNE plays no part); else CHRD 32..47's slot, its
 * intervals above the bass, p the step's TUNE (the bass). */
int ch_wave_chord(unsigned t, unsigned chrd, int8_t *iv, int32_t *p) {
    if (!ch_ready || t > 7) return 0;
    unsigned live = ch_wlive[t] != 0, s = live ? ch_wlive[t] - 1u : chrd - 32u;
    const ChVoicing *v = &ch_wv;
    if (ch_wlive[t] != WV_AUDITION) {
        if (s >= CH_SLOTS) return 0;
        v = &ch_bank[U8(UI_BANK) & 15][s].v;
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

static void audio_key(unsigned key, unsigned edge) {
    if (edge) {
        const ChVoicing *v = &ch_bank[U8(UI_BANK) & 15][key].v;
        unsigned t = U8(AUDIO_TRACK) & 7;
        if (ch_akey[key] || !v->n) return;
        unsigned i = 12;                                    /* stock's key for the gate: the pitch is ch_wave_chord's */
        ch_wlive[t] = (uint8_t)(key + 1);
        FN(AKEY, unsigned, unsigned, unsigned)(t, i, 1);
        /* Live recording: stock's key placed the trig (REC_TRIG at the recorder's context) and a TUNE
         * lock of its own key; the same step gets the chord as played: TUNE its bass (with the keys'
         * octave), CHRD 32 + slot (WAVE's SL), as the chooser places one. */
        if (U32(LIVE_REC) && !U32(FUNC_HELD)) {
            int step = (int)FN(REC_TRIG, unsigned, uint32_t)(t, U32(REC_CTX));
            if (step >= 0) {
                int bass = (int)v->note[0] + 12 * (audio_octave() - AUDIO_OCT0);
                FN(LOCK_WRITE, unsigned, unsigned, unsigned, unsigned, uint32_t)(
                    t, 0, wave_tune(bass < 0 ? (unsigned)(bass % 12 + 12) : (unsigned)bass), (unsigned)step, U32(REC_CTX));
                FN(LOCK_WRITE, unsigned, unsigned, unsigned, unsigned, uint32_t)(t, 2, 32 + key, (unsigned)step, U32(REC_CTX));
            }
        }
        ch_akey[key] = (uint8_t)(i + 1);
        ch_akey_t[key] = (uint8_t)t;
        ch_acur[t] = (uint8_t)(key + 1);
        return;
    }
    if (!ch_akey[key]) return;
    unsigned t = ch_akey_t[key];
    FN(AKEY, unsigned, unsigned, unsigned)(t, ch_akey[key] - 1u, 0);
    if (ch_wlive[t] == key + 1) ch_wlive[t] = 0;
    ch_akey[key] = 0;
}

void ch_chord_key(unsigned key, unsigned edge) {
    ready();
    key &= 15;
    if (!U32(MIDI_MODE)) {
        audio_key(key, edge);
        return;
    }
    if (edge) {
        const ChVoicing *v = &ch_bank[U8(UI_BANK) & 15][key].v;
        unsigned t = U8(UI_TRACK) & 7;
        if (ch_held_n[key] || !v->n) return;
        /* the track's VEL, as stock's CHROMATIC note reads it (0x400436ac) */
        unsigned vel = U8(U32(BANK_PTR) + U8(UI_PART) * 0x18b2u + t * 0x20u + 0x8f163u);
        /* as built at CHROMATIC's default octave, moved by the keys' octave (FUNC + LEFT / RIGHT) */
        int shift = 12 * ((int)U32(MIDI_OCT) - MIDI_OCT0);
        unsigned n = 0;
        for (unsigned k = 0; k < v->n; k++) {      /* the lowest first: live recording's NOTE, the rest NOT2-4 */
            int note = (int)v->note[k] + shift;
            if (note < 0 || note > 127) continue;
            ch_held[key][n++] = (uint8_t)note;
            FN(NOTE_EVT, unsigned, unsigned, unsigned, unsigned)(t, (unsigned)note, vel, 0);
            post(0x46, (unsigned)ch_harm_key(t, note), vel, 0);     /* the recorder: the key that plays it */
        }
        if (!n) return;
        ch_held_at[key] = U32(NOW);
        ch_held_n[key] = (uint8_t)n;
        ch_held_t[key] = (uint8_t)t;
        ch_current[t] = (uint8_t)(key + 1);
        return;
    }
    uint32_t length = U32(NOW) - ch_held_at[key];
    for (unsigned k = 0; k < ch_held_n[key]; k++) {
        FN(NOTE_EVT, unsigned, unsigned, unsigned, unsigned)(ch_held_t[key], ch_held[key][k], 0, 0);
        post(0x4a, (unsigned)ch_harm_key(ch_held_t[key], ch_held[key][k]), 0, length);
    }
    ch_held_n[key] = 0;
}

/* The trig LEDs in CHORDS: a slot that holds a chord green, a key held
 * yellow, an empty slot dark. */
void ch_leds(void) {
    ready();
    const ChSlot *bank = ch_bank[U8(UI_BANK) & 15];
    for (unsigned k = 0; k < CH_SLOTS; k++) {
        unsigned held = ch_held_n[k] != 0 || ch_akey[k] != 0, full = bank[k].v.n != 0;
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

/* ---- the atelier ---- */

extern const uint8_t ch_layer[];
DATA uint32_t ch_win;
DATA uint8_t  ch_pushed;
DATA uint8_t  ch_func;          /* FUNC as last drawn */
DATA uint8_t  ch_answers;       /* LEAD's answers for the slot edited, 0 when not LEAD */
uint8_t  ch_win_t, ch_win_b;    /* the track and bank the page shows */
uint8_t  ch_win_audio;          /* the page opened on a WAVE track (audio mode) */
int32_t ch_ascale(void);        /* hooks.s: SCALES' Part scale of the audio tracks, mask << 4 | tonic, or -1 */
char     ch_text[16];               /* the band's "CHORDS 16/16" and its NUL: 13 bytes */

static void text(uint32_t font, uint32_t s, int x, int y, const char *t) {
    FN(TEXT, uint32_t, uint32_t, int, int, int, const char *)(font, s, x, y, -1, t);
}

static int width(uint32_t font, const char *t) {
    return (int)FN(TWIDTH, uint32_t, int, const char *)(font, -1, t);
}

static void centred(uint32_t font, uint32_t s, int cx, int y, const char *t) {
    int w = width(font, t), x = cx - w / 2;
    if (x + w > PAGE_W) x = PAGE_W - w;
    if (x < 0) x = 0;
    text(font, s, x, y, t);
}

static void fill(uint32_t s, int x1, int y1, int x2, int y2, int mode) {
    FN(FILL, uint32_t, int, int, int, int, int)(s, x1, y1, x2, y2, mode);
}

static ChSlot *slot(void) {
    return &ch_bank[ch_win_b][ch_slot];
}

static const ChVoicing *before(void) {
    return ch_slot ? &ch_bank[ch_win_b][ch_slot - 1].v : 0;
}

static const char *const note_names[12] = {"C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"};
static const char *const degrees[7] = {"I", "II", "III", "IV", "V", "VI", "VII"};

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

/* As stock's NOTE page and its locks: 60 is C4 (a MIDI track's default
 * NOTE, 60, reads C 4; a step locked to 50 reads D 3 -- under the port,
 * 4 Nov 2026; images 35-40 named 48 C4, an octave high), so OCT n builds
 * on C(n - 1). */
static const char *note_name(unsigned n) {
    char *p = put_s(ch_text, note_names[n % 12]);
    p = n < 12 ? put_s(p, "-1") : put_u(p, n / 12 - 1);
    *p = 0;
    return ch_text;
}

/* The value font has no lower case: the types in four capitals, in
 * ch_types' order (the band's FONT names them as written). */
static const char *const type_cells[] = {
    "MAJ", "MIN", "7", "MAJ7", "MIN7", "HDIM", "DIM", "DIM7", "AUG", "SUS2", "SUS4",
    "7SU4", "6", "MIN6", "ADD9", "MAD9", "MMA7", "9", "MIN9", "MAJ9", "5",
};
static const char *const spread_cells[CH_SPREADS] = {"CLS", "DRP2", "DRP3", "OPEN", "BASS", "10E", "WIDE"};

static const char *const labels[6] = {"ROOT", "TYPE", "INV", "SPRD", "OCT", "LEAD"};
static const char *const func_labels[6] = {"VX1", "VX2", "VX3", "VX4", "BASS", "DEGR"};

static const char *value(const ChSlot *c, unsigned k) {
    char *p = ch_text;
    if (k >= 2 && k <= 4 && c->mode != CH_MODE_BUILT) return "";   /* INV, SPRD, OCT: only a built chord's */
    switch (k) {
    case 0: return note_names[c->root];
    case 1: return c->type < sizeof type_cells / sizeof type_cells[0] ? type_cells[c->type] : "?";
    case 2: p = put_u(p, c->inv); break;
    case 3: return spread_cells[c->spread];
    case 4: p = put_u(p, c->oct - 1u); break;      /* the octave of its C, as note_name */
    case 5:
        if (c->mode == CH_MODE_EDIT) return "EDIT";
        if (!ch_answers) return "--";
        p = put_u(p, c->lead + 1u);
        *p++ = '/';
        p = put_u(p, ch_answers);
        break;
    }
    *p = 0;
    return ch_text;
}

static const char *func_value(const ChSlot *c, unsigned k) {
    if (k < CH_VOICES) return k < c->v.n ? note_name(c->v.note[k]) : "--";
    if (k == 4) return c->flags & CH_BASS_ROOT ? "ROOT" : "FREE";
    return c->degree < 7 ? degrees[c->degree] : "--";
}

/* ---- the editor in MIDI NOTE SETUP ----
 * NOTE SETUP (FUNC + SRC on a MIDI track) is laid out like LFO SETUP: a list
 * on the left, TRACK, CHORD n and VOICES, UP / DOWN choosing the row, and the
 * six knobs editing the row chosen. TRACK is stock's six setup slots, staged
 * and applied by YES or a knob press as stock does; CHORD (ROOT TYPE INV SPRD
 * OCT DEGR) and VOICES (VX1-4 BASS LEAD) edit the slot chosen as they turn,
 * and the trig keys choose and play a slot (FUNC: the keyboard). Under the
 * list, the slot's chord, its notes and the bank's sixteen slots. */
enum {
    NS_WIN   = 0x400bc6c0u,     /* long: its window, 0 closed */
    NS_DRAW  = 0x40036548u,     /* (): stock's draw of it (ch_ns_draw_hook, hooks.s) */
    TEXTC    = 0x40013904u,     /* (font, surface, x, y, align, inverse, widest, format, ...): stock's cell text */
    NS_STAGE = 0x460d5cb4u,     /* 6 longs: the TRACK row's values YES stores (bytes 0..5 of the setup) */
    NS_HARM  = 5,               /* the setup's HARM byte (SCALES) */
};
/* The rows: TRACK, SCALE (with SCALES in the remix), CHORD, VOICES. */
enum { ROW_TRACK, ROW_SCALE, ROW_CHORD, ROW_VOICES };
extern const uint8_t ch_ns_layer[], ch_sc_layer[];
unsigned ch_sc_have(void);
int32_t ch_sc_track(unsigned t);
unsigned ch_sc_follows(unsigned t);
int32_t ch_sc_part(void);
void ch_sc_short(unsigned id, char *out);
void ch_sc_key_turn(unsigned enc, int delta);
void ch_sc_scale_turn(unsigned enc, int delta);
void ch_sc_key_pick(void);
void ch_sc_setup_put(unsigned offset, unsigned value);
int32_t ch_sc_setup_byte(unsigned t, unsigned offset);
DATA uint8_t  ch_ns_row;        /* the row chosen, 0 TRACK (kept from one opening to the next) */
DATA uint8_t  ch_ns_pushed;     /* ch_ns_layer pushed: NOTE SETUP open on a MIDI track */
DATA uint32_t ch_ns_on;         /* nonzero while a chord row holds the knobs and trig keys (ch_layer pushed) */
DATA uint8_t  ch_ed_row = 0;    /* ROW_CHORD or ROW_VOICES: what ch_layer's knobs edit while ch_ns_on */
DATA uint8_t  ch_ns_sc;         /* nonzero while the SCALE row holds the knobs (ch_sc_layer pushed) */

static unsigned ns_open(void) {
    return ch_host || (U32(MIDI_MODE) && U32(NS_WIN));
}

static unsigned ns_rows_n(void) {
    return ch_sc_have() ? 4 : 3;
}

static unsigned ns_kind(unsigned r) {
    if (!r) return ROW_TRACK;
    if (!ch_sc_have()) r++;
    return r;
}

static void page_draw(void);
static void select_slot(unsigned i);

static void ns_scale_off(void) {
    if (!ch_ns_sc) return;
    ch_ns_sc = 0;
    FN(LPOP, const void *)(ch_sc_layer);
}

static void ns_chords_off(void) {
    ns_scale_off();
    if (!ch_ns_on) return;
    ch_ns_on = 0;
    silence();
    FN(LPOP, const void *)(ch_layer);
}

/* The slot editor's knobs and trig keys, for a chord row. */
static void ed_on(unsigned kind) {
    ch_ed_row = (uint8_t)kind;
    if (ch_ns_on || kind == ROW_TRACK) return;
    ready();
    ch_win_audio = !U32(MIDI_MODE);
    ch_win_t = (uint8_t)ui_track();
    ch_win_b = U8(UI_BANK) & 15;
    select_slot(ch_slot < CH_SLOTS ? ch_slot : 0);
    FN(LPUSH, const void *)(ch_layer);
    ch_ns_on = 1;
}

/* The row's layer: a chord row's (knobs, presses, trig keys), the SCALE row's
 * (knobs, presses), none on TRACK. */
static void ns_chords_on(void) {
    unsigned kind = ns_kind(ch_ns_row);
    if (kind == ROW_SCALE) {
        if (ch_ns_on) ns_chords_off();
        if (!ch_ns_sc) {
            FN(LPUSH, const void *)(ch_sc_layer);
            ch_ns_sc = 1;
        }
        return;
    }
    ns_scale_off();
    ed_on(kind);
}

/* hooks.s: NOTE SETUP opened (before its first draw), and closed. */
void ch_ns_opened(void) {
    if (!U32(MIDI_MODE)) return;
    if (ch_ns_row >= ns_rows_n()) ch_ns_row = 0;
    if (!ch_ns_pushed) {
        FN(LPUSH, const void *)(ch_ns_layer);
        ch_ns_pushed = 1;
    }
    ns_chords_on();
}

void ch_ns_closed(void) {
    ns_chords_off();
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
    } else {
        if (row + 1u >= ns_rows_n()) return;
        row++;
    }
    ch_ns_row = (uint8_t)row;
    if (row) ns_chords_on();
    else ns_chords_off();
    FN(NS_DRAW, void)();
}

static const char *const ns_rows[4] = {"TRACK", "SCALE", "", "VOICES"};
static const char *const sc_labels[6] = {"KEY", "SCAL", "HARM", "", "", ""};

/* The cell text as stock's: centred, the small font. */
static void cell_text(uint32_t s, int cx, int y, const char *t) {
    FN(TEXTC, uint32_t, uint32_t, int, int, int, int, const char *, const char *, const char *)
        (FONT, s, cx, y, 1, 0, "XXXX", "%s", t);
}

/* A scale as the cells show it: "C" .. "B" or OFF, and its short name. */
static char *tonic_of(char *p, int32_t sc) {
    return put_s(p, sc < 0 ? "OFF" : note_names[sc & 15]);
}

static char *short_of(char *p, int32_t sc) {
    if (sc < 0) return put_s(p, "--");
    ch_sc_short((unsigned)sc >> 4, p);
    while (*p) p++;
    return p;
}

/* The SCALE row: KEY SCAL HARM in the cells; under the list, the Part scale
 * (the one a KEY of PART plays; FUNC + push F sets it). */
static void ns_scale_draw(uint32_t s) {
    unsigned t = U8(UI_TRACK) & 7, follows = ch_sc_follows(t);
    int32_t sc = ch_sc_track(t), part = ch_sc_part(), harm = ch_sc_setup_byte(t, NS_HARM);
    char *p = put_s(ch_text, "PART: ");
    if (part < 0) p = put_s(p, "OFF");
    else {
        p = tonic_of(p, part);
        *p++ = ' ';
        p = short_of(p, part);
    }
    *p = 0;
    text(FONT, s, 5, 18, ch_text);
    for (unsigned k = 0; k < 6; k++) {
        int x = 53 + 20 * (int)(k % 3), top = k < 3;
        fill(s, x + 1, top ? 29 : 3, x + 18, top ? 53 : 27, 0);
        int y = top ? 48 : 21;
        char *v = ch_text;
        switch (k) {
        case 0: p = follows ? put_s(v, "PART") : tonic_of(v, sc); break;
        case 1: p = short_of(v, sc); break;
        case 2: p = put_s(v, harm > 0 ? "ON" : "OFF"); break;
        default: p = v; break;
        }
        *p = 0;
        cell_text(s, x + 9, y, sc_labels[k]);
        cell_text(s, x + 9, y - 11, v);
    }
}

/* The SCALE row's knobs: A the KEY (ARP SETUP's), B the scale, C HARM. */
static void ns_scale_enc(unsigned index, int delta) {
    switch (index) {
    case 0: ch_sc_key_turn(index, delta); break;
    case 1: ch_sc_scale_turn(index, delta); break;
    case 2: {
        unsigned t = U8(UI_TRACK) & 7;
        int32_t h = ch_sc_setup_byte(t, NS_HARM);
        unsigned v = delta > 0;
        if (h < 0 || (unsigned)(h > 0) == v) return;
        U32(NS_STAGE + 4 * NS_HARM) = v;        /* YES on the TRACK row stores all six */
        ch_sc_setup_put(NS_HARM, v);
        break;
    }
    default: break;
    }
}

/* A slot as a list names it: CHORD 01. */
static char *chord_label(char *p, unsigned n) {
    p = put_s(p, "CHORD ");
    if (n < 9) *p++ = '0';
    return put_u(p, n + 1u);
}

/* Under a list, the slot's chord, its notes and the slots (filled: a chord; the one chosen underlined). one: one line, the
 * notes only of a chord without a name. */
static void slot_draw(uint32_t s, unsigned one) {
    unsigned b = U8(UI_BANK) & 15, n = ch_slot < CH_SLOTS ? ch_slot : 0;
    const ChSlot *c = &ch_bank[b][n];
    char *p = ch_text;
    unsigned r, t;
    if (c->v.n && ch_identify(&c->v, &r, &t) && t < sizeof type_cells / sizeof type_cells[0]) {
        p = put_s(p, note_names[r % 12]);       /* in the cells' capitals: GMIN7 */
        p = put_s(p, type_cells[t]);
    }
    *p = 0;
    if (!one) {
        text(FONT, s, 5, 18, ch_text);
        p = ch_text;
    }
    if (p == ch_text) {
        for (unsigned k = 0; k < c->v.n; k++) {
            if (k) *p++ = ' ';
            p = put_s(p, note_names[c->v.note[k] % 12]);
        }
        *p = 0;
    }
    text(FONT, s, 5, one ? 11 : 10, ch_text);
    for (unsigned i = 0; i < CH_SLOTS; i++) {
        int x = 5 + (int)i * 3, y = 5;
        fill(s, x, y, x + 1, ch_bank[b][i].v.n ? y + 2 : y, 1);
        if (i == n) fill(s, x, y - 2, x + 1, y - 2, 1);
    }
}

/* A chord row's six cells. */
static void slot_cells(uint32_t s, unsigned kind) {
    const ChSlot *c = &ch_bank[U8(UI_BANK) & 15][ch_slot < CH_SLOTS ? ch_slot : 0];
    unsigned voices = kind == ROW_VOICES;
    for (unsigned k = 0; k < 6; k++) {
        int x = 53 + 20 * (int)(k % 3), top = k < 3;
        fill(s, x + 1, top ? 29 : 3, x + 18, top ? 53 : 27, 0);
        unsigned func = voices ? k < 5 : k == 5;
        int y = top ? 48 : 21;
        cell_text(s, x + 9, y, func ? func_labels[k] : labels[k]);
        cell_text(s, x + 9, y - 11, func ? func_value(c, k) : value(c, k));
    }
}

/* After stock's draw (ch_ns_draw_hook): the list, the slot's chord and the
 * slots on the left; on a chord row, its six cells over stock's. Window
 * coordinates, y from the bottom: the left panel x 3..51, the cells 20 wide
 * from x 53, the top row's label at y 48, the bottom row's at 21. */
void ch_ns_draw(void) {
    if (!ns_open()) return;
    ready();
    uint32_t s = U32(NS_WIN) + 36;
    fill(s, 4, 3, 50, 53, 0);
    unsigned rows = ns_rows_n(), kind = ns_kind(ch_ns_row);
    for (unsigned r = 0; r < rows; r++) {
        int y = 48 - 7 * (int)r;
        unsigned k = ns_kind(r);
        char *p = k == ROW_CHORD ? chord_label(ch_text, ch_slot < CH_SLOTS ? ch_slot : 0) : put_s(ch_text, ns_rows[k]);
        *p = 0;
        text(FONT, s, 5, y, ch_text);
        if (r == ch_ns_row) fill(s, 4, y - 1, 50, y + 5, -1);
    }
    if (kind == ROW_SCALE) {
        ns_scale_draw(s);
        U32(SCRDIRTY) = 1;
        return;
    }
    slot_draw(s, 0);
    if (kind != ROW_TRACK) slot_cells(s, kind);
    U32(SCRDIRTY) = 1;
}

/* ---- the editor in the audio tracks' NOTE SETUP (MACHINE ARP's page.c) ----
 * That window has its own list and layer; while a chord row is chosen it takes the slot editor: ch_layer over its own,
 * the slots of the bank, the same cells. ch_host_row(draw, row): 1 the CHORD row, 2 VOICES, 0 neither. draw draws the
 * window again after an edit. */
void ch_host_row(void (*draw)(void), unsigned row) {
    if (!row) {
        ns_chords_off();
        ch_host = 0;
        return;
    }
    ch_host = draw;
    ed_on(row == 2 ? ROW_VOICES : ROW_CHORD);
}

/* The CHORD row's name in the list, 10 bytes. */
void ch_host_label(char *out) {
    *chord_label(out, ch_slot < CH_SLOTS ? ch_slot : 0) = 0;
}

/* The editor's part of a window: the list's name in out, the chord under the list, the row's cells. */
void ch_host_draw(uint32_t s, unsigned row, char *out) {
    ready();
    ch_host_label(out);
    slot_draw(s, 1);
    slot_cells(s, row == 2 ? ROW_VOICES : ROW_CHORD);
}

static void page_draw(void) {
    if (!ch_win) {
        if (ch_ns_on) {
            if (ch_host) ch_host();
            else FN(NS_DRAW, void)();
            FN(LEDS, unsigned)(0);
        }
        return;
    }
    ready();
    uint32_t s = ch_win + 36;
    const ChSlot *c = slot();
    unsigned func = U32(FUNC_HELD) != 0;
    ch_func = (uint8_t)func;
    FN(CLEAR, uint32_t)(s);
    fill(s, 0, 0, PAGE_W - 1, PAGE_H - 1, 0);
    /* The notes, lowest left, on screen rows 2..10. */
    for (unsigned k = 0; k < CH_VOICES; k++)
        centred(FONT5, s, X0 + 16 + 32 * (int)k, 53, k < c->v.n ? note_name(c->v.note[k]) : "");
    /* The sixteen slots: a box each, filled when it holds a chord, the one
     * edited outlined twice; screen rows 15..20. */
    for (unsigned i = 0; i < CH_SLOTS; i++) {
        int x = X0 + (int)i * 8;
        fill(s, x + 1, 43, x + 6, 48, 1);
        if (!ch_bank[ch_win_b][i].v.n) fill(s, x + 2, 44, x + 5, 47, 0);
        if (i == ch_slot) {
            fill(s, x, 42, x + 7, 42, 1);
            fill(s, x, 49, x + 7, 49, 1);
        }
    }
    /* Labels and values: screen rows 30 and 43. */
    for (unsigned k = 0; k < 6; k++) {
        int cx = X0 + (int)k * CELL_W + CELL_W / 2;
        centred(FONT, s, cx, 33, func ? func_labels[k] : labels[k]);
        centred(FONT5, s, cx, 20, func ? func_value(c, k) : value(c, k));
    }
    for (int x = X0 + CELL_W; x < PAGE_W - 4; x += CELL_W)
        for (int y = BAND + 1; y < 36; y += 2) fill(s, x - 1, y, x - 1, y, 1);
    /* The band: CHORDS n/16 and the chord's name, white on black. */
    fill(s, 0, 0, PAGE_W - 1, BAND - 1, 0);
    char *p = put_s(ch_text, "CHORDS ");
    p = put_u(p, ch_slot + 1u);
    p = put_s(p, "/16");
    *p = 0;
    text(FONT, s, X0 + 2, 1, ch_text);
    ch_name(&c->v, ch_text);
    text(FONT, s, PAGE_W - 3 - width(FONT, ch_text), 1, ch_text);
    fill(s, 0, 0, PAGE_W - 1, BAND - 1, -1);
    U32(SCRDIRTY) = 1;
    FN(LEDS, unsigned)(0);      /* the keys again: CHORDS' slots (trig mode 2), or the keyboard while FUNC is held */
}

/* The slot's notes again, the answers counted, and heard. */
static void apply(unsigned heard) {
    ChSlot *c = slot();
    ch_answers = (uint8_t)ch_slot_apply(c, before());
    if (heard) sound(&c->v, 0);
    page_draw();
}

/* A slot chosen: its LEAD answers counted again (the slot before may have
 * changed); its notes kept as they were. */
static void select_slot(unsigned i) {
    ch_slot = (uint8_t)i;
    ChSlot *c = slot();
    ch_answers = 0;
    if (c->v.n && c->mode == CH_MODE_LEAD && before() && before()->n) {
        ChVoicing out[CH_LEAD_MAX];
        ch_answers = (uint8_t)ch_lead(before(), c->root, c->type, c->flags & CH_BASS_ROOT, out, CH_LEAD_MAX);
    }
}

DATA uint8_t ch_opening;         /* ch_page_open's WCREATE: a close it calls back is the window before's */

void ch_win_closed(void) {
    if (ch_opening) return;
    silence();
    ch_win = 0;
    if (ch_pushed) {
        ch_pushed = 0;
        FN(LPOP, const void *)(ch_layer);
    }
}

static void page_close(void) {
    if (ch_win) FN(WDESTROY, uint32_t *)(&ch_win);
    ch_win_closed();
}

unsigned ch_own_page(void);     /* hooks.s: 0 with MACHINE ARP, whose NOTE SETUP has the editor */

/* PAGES' calls. */
unsigned ch_page_shown(void) {
    return ch_win != 0;
}

void ch_page_close(void) {
    page_close();
}

void ch_page_open(void) {
    if (ch_win || !ch_own_page() || here() != 2) return;          /* a WAVE track (audio SRC, after DRUMMER's); a MIDI track's is NOTE SETUP's */
    ready();
    ch_win_audio = !U32(MIDI_MODE);
    ch_win_t = (uint8_t)ui_track();
    ch_win_b = U8(UI_BANK) & 15;
    ch_opening = 1;
    ch_win = FN(WCREATE, int, int, int, int, int, void (*)(void))(PAGE_W, PAGE_H, PAGE_DX, 0, PAGE_CLASS, ch_win_closed);
    ch_opening = 0;
    if (!ch_win) return;
    FN(LPUSH, const void *)(ch_layer);
    ch_pushed = 1;
    select_slot(ch_slot < CH_SLOTS ? ch_slot : 0);
    page_draw();
}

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

/* NOTE SETUP's editor: let go when the window went without its close (the
 * unit left MIDI mode), and the track or bank followed. */
static void ns_tick(void) {
    if (!ch_ns_pushed && !ch_host) return;
    if (!ns_open()) { ch_ns_closed(); return; }
    if (ch_ns_sc) {
        unsigned t = U8(UI_TRACK) & 7;
        if (t != ch_win_t) {
            ch_win_t = (uint8_t)t;
            FN(NS_DRAW, void)();
        }
        return;
    }
    if (!ch_ns_on) return;
    unsigned t = ui_track(), b = U8(UI_BANK) & 15;
    if (t != ch_win_t || b != ch_win_b) {
        silence();
        ch_win_t = (uint8_t)t;
        ch_win_b = (uint8_t)b;
        select_slot(ch_slot);
        page_draw();
    }
}

void ch_page_tick(void) {
    mode_tick();
    up_layer_tick();
    box_tick();
    if (ch_on_left && !--ch_on_left && !ch_on_held) silence();
    /* A chord key still held when the keys leave CHORDS (another trig mode,
     * audio mode): its release goes elsewhere, so its notes end here. */
    if (U32(TRIG_MODE) != 2 || !U32(MIDI_MODE))
        for (unsigned k = 0; k < CH_SLOTS; k++)
            if (ch_held_n[k]) ch_chord_key(k, 0);
    if (U32(TRIG_MODE) != 2 || here() != 2)
        for (unsigned k = 0; k < CH_SLOTS; k++)
            if (ch_akey[k]) audio_key(k, 0);
    ns_tick();
    if (!ch_win) return;
    if (U32(PAGE_SHOWN) != 0 || !here() || ch_win_audio != !U32(MIDI_MODE) || U32(U32(SETUP_WIN) + 8)) {
        page_close();
        return;
    }
    unsigned t = ui_track(), b = U8(UI_BANK) & 15;
    if (t != ch_win_t || b != ch_win_b) {
        silence();
        ch_win_t = (uint8_t)t;
        ch_win_b = (uint8_t)b;
        select_slot(ch_slot);
        page_draw();
    } else if ((U32(FUNC_HELD) != 0) != ch_func) {
        page_draw();
    }
}

/* An encoder turned. A ROOT, B TYPE: the chord; after a slot that holds
 * one, LEAD (the smoothest voicing from it), else built. C INV, D SPREAD,
 * E OCT: built. F VOIX: the next or previous LEAD answer, from any chord when
 * the slot before holds one. With FUNC held:
 * A-D move voice 1-4 by a semitone (EDIT), E the bass free or the root, F
 * the scale's chord on the next degree (SCALES; 3 or 4 notes as the type). */
static int wrap(int v, int delta, int n) {
    v = (v + delta) % n;
    return v < 0 ? v + n : v;
}

static int clampi(int v, int lo, int hi) {
    return v < lo ? lo : v > hi ? hi : v;
}

static void edit(unsigned func, unsigned index, int delta) {
    ChSlot *c = slot();
    unsigned lead_ok = before() && before()->n;
    if (func) {
        if (index < CH_VOICES) {
            if (!c->v.n || !ch_move_voice(&c->v, index, delta)) return;
            c->mode = CH_MODE_EDIT;
            ch_answers = 0;
            sound(&c->v, 0);
            page_draw();
        } else if (index == 4) {
            c->flags ^= CH_BASS_ROOT;
            if (c->v.n) apply(c->mode == CH_MODE_LEAD);
            else page_draw();
        } else if (index == 5) {
            unsigned r, t, d = c->degree < 7 ? (unsigned)wrap(c->degree, delta, 7) : 0;
            unsigned four = ch_types[c->type].n == 4;
            if (!ch_diatonic(ch_win_audio ? ch_ascale() : ch_scale(ch_win_t), d, four, &r, &t)) return;
            c->degree = (uint8_t)d;
            c->root = (uint8_t)r;
            c->type = (uint8_t)t;
            c->lead = 0;
            c->mode = lead_ok ? CH_MODE_LEAD : CH_MODE_BUILT;
            apply(1);
        }
        return;
    }
    switch (index) {
    case 0: c->root = (uint8_t)wrap(c->root, delta, 12); break;
    case 1: c->type = (uint8_t)wrap(c->type, delta, (int)ch_ntypes); break;
    case 2: c->inv = (uint8_t)clampi(c->inv + delta, 0, ch_types[c->type].n - 1); break;
    case 3: c->spread = (uint8_t)clampi(c->spread + delta, 0, CH_SPREADS - 1); break;
    case 4: c->oct = (uint8_t)clampi(c->oct + delta, 1, CH_OCT_MAX - 1); break;
    case 5:
        /* VOIX: whatever made the chord (built, LEAD, edited), the next or
         * previous LEAD answer when the slot before holds one; from built or
         * edited, the smoothest first (an edited chord led as what it is,
         * when ch_identify names it). */
        if (!c->v.n) return;
        if (!lead_ok) {
            FN(NOTIFY, const char *, unsigned)("NO CHORD BEFORE", 0x30);
            return;
        }
        if (c->mode != CH_MODE_LEAD || !ch_answers) {
            unsigned r, t;
            if (c->mode == CH_MODE_EDIT && ch_identify(&c->v, &r, &t)) { c->root = (uint8_t)r; c->type = (uint8_t)t; }
            c->mode = CH_MODE_LEAD;
            c->lead = 0;
        } else {
            c->lead = (uint8_t)clampi(c->lead + delta, 0, ch_answers - 1);
        }
        apply(1);
        return;
    default: return;
    }
    if (index <= 1) {
        c->degree = CH_NONE;
        c->lead = 0;
        c->mode = lead_ok ? CH_MODE_LEAD : CH_MODE_BUILT;
    } else {
        c->mode = CH_MODE_BUILT;
    }
    apply(1);
}

/* An encoder turned: on the page, FUNC chooses the cells; in NOTE SETUP the
 * row does (CHORD: ROOT TYPE INV SPRD OCT DEGR; VOICES: VX1-4 BASS LEAD). */
void ch_page_enc(unsigned index, int delta) {
    if (ch_ns_sc) {
        if (!ns_open()) { ch_ns_closed(); return; }
        ns_scale_enc(index, delta);
        return;
    }
    if (ch_ns_on) {
        if (!ns_open()) { ch_ns_closed(); return; }
        ready();
        if (index < 6) edit(ch_ed_row == ROW_VOICES ? index < 5 : index == 5, index, delta);
        return;
    }
    if (!ch_win) { ch_win_closed(); return; }
    ready();
    edit(U32(FUNC_HELD) != 0, index, delta);
}

/* A trig key: alone, slot k chosen and heard while held; with FUNC held, the
 * key of the slot's octave (trig 1 = C) in or out of the chord (EDIT). */
void ch_key_down(unsigned code) {
    if (ch_ns_on && !ns_open()) { ch_ns_closed(); return; }
    if (!ch_win && !ch_ns_on) { ch_win_closed(); return; }
    unsigned k = code & 15;
    ready();
    if (U32(FUNC_HELD)) {
        ChSlot *c = slot();
        if (!ch_toggle(&c->v, c->oct * 12u + k)) return;
        c->mode = CH_MODE_EDIT;
        ch_answers = 0;
        unsigned r, t;
        if (ch_identify(&c->v, &r, &t)) { c->root = (uint8_t)r; c->type = (uint8_t)t; }
        sound(&c->v, 0);
        page_draw();
        return;
    }
    select_slot(k);
    sound(&slot()->v, 1);
    page_draw();
}

void ch_key_up(unsigned code) {
    if (ch_on_held && (code & 15) == ch_slot) silence();
}

/* An encoder pushed: on the SCALE row, B the track's chooser; else nothing
 * (a push nudges the knob). */
void ch_page_push(unsigned code, unsigned event) {
    (void)event;
    if (ch_ns_sc) {
        if (!ns_open()) { ch_ns_closed(); return; }
        if (code == 0x39) ch_sc_key_pick();
        return;
    }
    if (ch_ns_on) { if (!ns_open()) ch_ns_closed(); return; }
    if (!ch_win) ch_win_closed();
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
        FONT, SCREEN, 0x75, 0x1a, 2, 1, "00/16", "%d/16", filled(ch_bank[U8(UI_BANK) & 15]));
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
    const ChSlot *bank = ch_bank[U8(UI_BANK) & 15];
    unsigned t = ui_track(), cur = current()[t];
    int at = box_step();
    ChVoicing step = {0, {0}};
    if (at >= 0 && !U32(MIDI_MODE)) {
        cur = at < 64 && audio_voicing(t, (unsigned)at, bank, &step) ? audio_chord(t, (unsigned)at, bank) : 0;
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
    if (!ch_win_audio && ch_keyboard(ch_win_t, first, green)) return;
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
    const ChSlot *bank = ch_bank[ch_pk_b];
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
        p = put_s(line, note_name(c->v.note[0]));                                /* the bass, the spread */
        if (c->mode == CH_MODE_BUILT) {
            *p++ = ' ';
            p = put_s(p, spread_cells[c->spread]);
        }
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
    if (!held || ch_pk_win || !here()) return;
    const ChSlot *bank = ch_bank[U8(UI_BANK) & 15];
    ch_pk_n = 0;
    for (unsigned i = 0; i < CH_SLOTS; i++)
        if (bank[i].v.n) ch_pk_rows[ch_pk_n++] = (uint8_t)i;
    if (!ch_pk_n) {
        FN(NOTIFY, const char *, unsigned)("NO CHORD IN THIS BANK", 0x30);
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
    if (!ch_pk_audio) sound(&ch_bank[ch_pk_b][ch_pk_rows[ch_pk_sel]].v, 0);   /* MIDI: heard (a WAVE track: not yet) */
    pk_draw();
}

/* YES: the chord on the steps held when the window opened. */
void ch_pk_yes(void) {
    if (!ch_pk_win) { ch_pk_closed(); return; }
    unsigned i = ch_pk_rows[ch_pk_sel], t = ch_pk_t;
    const ChVoicing *v = &ch_bank[ch_pk_b][i].v;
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
    unsigned want = here() && (U8(TRIG_HELD) | U8(TRIG_HELD + 1)) && !ch_win && !ch_pk_win && !ch_host
                    && !U32(U32(SETUP_WIN) + 8);
    if (want && !ch_up_pushed) {
        FN(LPUSH, const void *)(ch_up_layer);
        ch_up_pushed = 1;
    } else if (!want && ch_up_pushed) {
        FN(LPOP, const void *)(ch_up_layer);
        ch_up_pushed = 0;
    }
}
