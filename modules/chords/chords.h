/* CHORDS FACTORY engine: chord types, voicings and voice leading. Pure C,
 * no firmware: adapter.c drives it from the atelier page. A chord is played
 * by one MIDI trig, so it has at most CH_VOICES notes (stock's NOTE, NOT2,
 * NOT3, NOT4). */
#ifndef CHORDS_H
#define CHORDS_H

#include <stdint.h>

enum { CH_VOICES = 4, CH_SLOTS = 16, CH_BANKS = 16, CH_NAME = 8 };
enum { CH_NONE = 0xff };        /* an empty voice in a ChVoicing */

/* The notes of one chord, lowest first; n of them (0 = an empty slot). */
typedef struct {
    uint8_t n;
    uint8_t note[CH_VOICES];
} ChVoicing;

/* The chord types: a name (after the root's: "m7" -> "Dm7") and the pitch
 * classes above the root, at most CH_VOICES (a ninth leaves its fifth out). */
typedef struct {
    char    name[6];
    uint8_t n;
    uint8_t pc[CH_VOICES];
} ChType;

extern const ChType ch_types[];
extern const unsigned ch_ntypes;

/* The chords a scale gives: a shape names the scale's notes by their place over the chord's root (135: root, third,
 * fifth). Without a scale, a shape is one of ch_types. One number for both: 0 none, 1..CH_SHAPES a scale's, then the
 * types; ch_shape_as gives the nearest of the other kind, so a chord stays a chord when the scale goes. */
enum { CH_SHAPES = 9, CH_TYPES = 21, CH_SHAPE_N = 1 + CH_SHAPES + CH_TYPES };
enum { CH_ROOT, CH_CNTR, CH_SPRD, CH_STYLES };      /* root lowest and close; round the root; every other note an octave up */
enum { CH_BASSES = 4 };                             /* OFF, the root 1..3 octaves down as well (four notes: instead) */
extern const char *const ch_shape_names[CH_SHAPES];

/* scale: SCALES' form, mask << 4 | tonic (mask bit d = d semitones above the tonic), -1 none. Whether shapes come from
 * it: five to nine notes. */
unsigned ch_scaled(int32_t scale);
unsigned ch_shape_as(unsigned shape, unsigned scaled);
/* The chord on `note` as intervals over it, lowest first (the root's own is among them): how many, 0 for shape 0.
 * A note off the scale takes the chord of the scale's nearest (ties down) and stays itself. voice: style | bass << 4. */
unsigned ch_shape(int32_t scale, int note, unsigned shape, unsigned voice, int8_t iv[CH_VOICES]);
/* The same as notes, moved by octaves into 0..127. */
void ch_chord(int32_t scale, unsigned note, unsigned shape, unsigned voice, ChVoicing *out);
/* The note's degree in the scale, 0 its tonic, or -1; how many it has; the pitch class of a degree. */
int ch_degree(int32_t scale, unsigned note);
unsigned ch_degrees(int32_t scale);
unsigned ch_degree_pc(int32_t scale, unsigned degree);
/* The scale's note nearest to this one, the lower of two; the note itself without a scale. */
int ch_snap(int32_t scale, int note);
/* What makes v: a shape, a voice and the root note, `like` tried first. 0: nothing here does. */
typedef struct { uint8_t shape, voice, root; } ChMade;
unsigned ch_made(int32_t scale, const ChVoicing *v, ChMade *like);

/* A voicing's root and type when its pitch classes are a known chord
 * (the bass preferred as root); returns 0 when they are not. */
unsigned ch_identify(const ChVoicing *v, unsigned *root, unsigned *type);

/* "Dm7", "F#maj7", or "?" for an unknown chord, "-" for an empty one. */
void ch_name(const ChVoicing *v, char out[CH_NAME]);

/* The keyboard: note toggled in or out of v (kept sorted). Returns 0 when
 * v is full and the note is not in it. */
unsigned ch_toggle(ChVoicing *v, unsigned note);

/* One slot: the chord's notes, which are what plays, and how it was made. The rest is chords.work's form from when a slot
 * was rebuilt from it; now a chord is written with mode CH_MODE_NOTES, spread its style, inv its bass, oct its root's
 * octave, and older slots keep what they hold. An empty slot has v.n == 0. */
enum { CH_MODE_NOTES = 2, CH_MODES };
enum { CH_LEADS = 8, CH_SPREADS = 7, CH_OCT_MAX = 9 };
typedef struct {
    ChVoicing v;
    uint8_t root, type, inv, spread, oct, lead, mode, degree, flags;
} ChSlot;

void ch_slot_clear(ChSlot *s);      /* empty; C major, octave 4 (48, stock's C3) */

/* chords.work's payload: per bank, per slot, n, the four notes, then the
 * nine parameters in ChSlot's order. */
enum { CH_SLOT_B = 1 + CH_VOICES + 9, CH_FILE_B = CH_BANKS * CH_SLOTS * CH_SLOT_B };
void ch_pack(const ChSlot bank[CH_BANKS][CH_SLOTS], uint8_t out[CH_FILE_B]);
/* Back, each slot checked: n 0..4, notes 0..127, ascending, distinct, every
 * parameter in its range; a slot that is not is cleared. */
void ch_unpack(const uint8_t in[CH_FILE_B], ChSlot bank[CH_BANKS][CH_SLOTS]);

/* The rows adapter.c draws and edits, also in the windows of MACHINE ARP and KITS (ch_host_row). */
enum { CH_ROW_NONE, CH_ROW_SCALE, CH_ROW_CHORD, CH_ROW_SLOT, CH_ROW_FOLLOW };

#endif
