/* SCALES' HARM -- a MIDI track's notes follow the track's scale.
 * After an idea by radiohagen (#1019).
 *
 * HARM (NOTE SETUP encoder F, the setup record's byte +5) is OFF or ON.
 * Under ON every note the track plays (NOTE, and NOTE plus each NOT2-4
 * offset, as stock adds them) is a key in C major: its white key is a degree
 * (C is degree 1, D degree 2 ... B degree 7; a sharp reads as the key below)
 * and its octave. The degree plays on the track's scale, so changing KEY
 * moves every note with it: C4 plays D4 in D minor, F4 plays G4. A scale of
 * seven notes plays degree for degree; any other plays its note nearest the
 * key (sharps included), the lower on a tie, in the key's own octave.
 *
 * Pure functions here; harmony_hooks.s has the stock-facing entries and SCALES' and
 * STORE's register calls.
 */
#include <stdint.h>

typedef unsigned char u8;

#define SPRINTF   ((int (*)(char *, const char *, ...))0x40013a08)
#define NOTE_NAME ((void (*)(char *, int))0x4003b9c4)      /* stock NOTE formatter: "C 4" */
#define NOT_FMT   ((void (*)(char *, int))0x4003ba68)      /* stock NOT2-4 formatter */
#define UI_TRACK  (*(volatile u8 *)0x80000000)              /* the MIDI track the pages show */
#define UI_PART   (*(volatile u8 *)0x80000003)
#define BANK_RAM  (*(volatile uint32_t *)0x46c82456)
#define PART_STRIDE 6322
#define PAGE1     0x8f162                                   /* + p * 6322 + t * 32: NOTE VEL LEN NOT2 NOT3 NOT4 */
#define SETUP     0x8f262                                   /* + p * 6322 + t * 36: CHAN BANK PROG - SBNK HARM */
#define HARM_OFF  5
#define MAJOR     0xab5

int32_t hm_scale_ui(unsigned t);        /* harmony_hooks.s: mask << 4 | tonic, -1 KEY OFF */
int32_t hm_scale_play(unsigned t);

static const u8 white[12] = {0, 0, 1, 1, 2, 3, 3, 4, 4, 5, 5, 6};

/* Degree index of a NOTE value: 7 per octave, 0 = degree 1 of MIDI octave 0. */
int hm_degree(int note)
{
    return 7 * (note / 12) + white[note % 12];
}

/* The pitch key `note` (C major's reference) plays on scale (mask << 4 |
 * tonic; -1 or an empty mask: C major). -1 outside 0..127. */
int hm_play(int note, int32_t scale)
{
    unsigned mask = MAJOR;
    int tonic = 0, n = 0, d, r, b, best = 0, dist = 12;
    if (note < 0 || note > 127)
        return -1;
    if (scale >= 0 && (scale >> 4 & 0xfff)) {
        mask = scale >> 4 & 0xfff;
        tonic = scale & 15;
    }
    for (b = 0; b < 12; b++)
        n += mask >> b & 1;
    d = hm_degree(note);
    r = d % 7;
    if (n == 7) {
        for (b = 0;; b++)
            if (mask >> b & 1 && !r--)
                break;
        best = b;
    } else {
        for (b = 0; b < 12; b++) {
            int e = b > note % 12 ? b - note % 12 : note % 12 - b;
            if (mask >> b & 1 && e < dist) {
                dist = e;
                best = b;
            }
        }
    }
    b = 12 * (d / 7) + tonic + best;
    return b > 127 ? -1 : b;
}

static u8 note_byte(int n)
{
    return n < 0 || n > 127 ? 0xff : (u8)n;
}

/* The trig's four notes from the step's lane (NOTE VEL LEN NOT2 NOT3 NOT4)
 * under HARM ON: NOTE and NOTE + NOT - 64 (64: no note), each played on the
 * scale; a note out of range or already played is 0xff, no note. */
void hm_chord(const u8 *lane, int32_t scale, u8 *out)
{
    int root = lane[0] & 127;
    for (int i = 0; i < 4; i++) {
        int off = i ? lane[2 + i] - 64 : 0;
        int n = i && !off ? -1 : hm_play(root + off, scale);
        for (int k = 0; k < i && n >= 0; k++)
            if (out[k] == n)
                n = -1;
        out[i] = note_byte(n);
    }
}

/* harmony_hooks.s hm_seq: track t's trig, its lane, its live record (HARM at +0x25),
 * the four bytes stock built. HARM OFF leaves them. */
void hm_fill(unsigned t, const u8 *lane, const u8 *live, u8 *out)
{
    if (live[0x20 + HARM_OFF] == 1)
        hm_chord(lane, hm_scale_play(t), out);
}

static int track_harm(unsigned t)
{
    unsigned p = UI_PART;
    if (t > 7 || p > 3)
        return 0;
    return *(volatile u8 *)(BANK_RAM + SETUP + p * PART_STRIDE + t * 36 + HARM_OFF) == 1;
}

static int ui_harm(void)
{
    return track_harm(UI_TRACK);
}

/* For CHORDS FACTORY, on the Part the pages edit: the key that plays pitch
 * on MIDI track t (itself under HARM OFF). Under ON, the lowest key that
 * plays it; a pitch off the scale gets the key that plays the scale's
 * nearest note, the lower on a tie. */
int hm_key(unsigned t, int pitch)
{
    int32_t scale;
    int best = pitch, dist = 128;
    if (!track_harm(t) || pitch < 0 || pitch > 127)
        return pitch;
    scale = hm_scale_ui(t);
    for (int k = 0; k < 128 && dist; k++) {
        int n = hm_play(k, scale);
        int e = n < 0 ? 128 : n > pitch ? n - pitch : pitch - n;
        if (e < dist) {
            dist = e;
            best = k;
        }
    }
    return best;
}

/* The pitch key plays on MIDI track t (itself under HARM OFF), -1 none. */
int hm_sound(unsigned t, int key)
{
    return track_harm(t) ? hm_play(key, hm_scale_ui(t)) : key;
}

static int ui_note(void)
{
    return *(volatile u8 *)(BANK_RAM + PAGE1 + UI_PART * PART_STRIDE + UI_TRACK * 32) & 127;
}

/* NOTE SETUP F: HARM OFF or ON. */
void hm_harm_fmt(char *buf, int value)
{
    SPRINTF(buf, value == 1 ? "ON" : "OFF");
}

/* NOTE: under HARM the degree and its octave, "1:4". */
void hm_note_fmt(char *buf, int value)
{
    int d;
    if (!ui_harm() || (unsigned)value > 127) {
        NOTE_NAME(buf, value);
        return;
    }
    d = hm_degree(value);
    SPRINTF(buf, "%d:%d", d % 7 + 1, d / 7 - 1);
}

/* NOT2-4: under HARM the note it plays (named as stock names it) and its
 * offset above the Part's NOTE. */
void hm_not_fmt(char *buf, int value)
{
    int off = value - 64, n;
    if (!ui_harm() || !off || (unsigned)value > 127) {
        NOT_FMT(buf, value);
        return;
    }
    n = hm_play(ui_note() + off, hm_scale_ui(UI_TRACK));
    NOTE_NAME(buf, n < 0 ? (ui_note() + off < 0 ? 0 : 127) : n);
    SPRINTF(buf + 5, "%c%d", off < 0 ? '-' : '+', off < 0 ? -off : off);
}
