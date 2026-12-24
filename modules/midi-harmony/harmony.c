/* MIDI HARMONY -- a MIDI track's NOTE read as a degree of the track's scale.
 *
 * HARM (NOTE SETUP encoder F, the setup record's byte +5) is OFF, NOTE or
 * CHORD. Under NOTE and CHORD a step's NOTE is a degree: its white key in C
 * (C is degree 1, D degree 2 ... B degree 7; a sharp reads as the key below)
 * and its octave. The degree plays on the track's scale, so changing KEY moves
 * every note with it: C4 (1:4) plays D4 in D minor, F4 (4:4) plays G4.
 * NOTE keeps NOT2-4 as stock's semitone offsets from that pitch; CHORD counts
 * them in steps of the scale (+2 and +4: the scale's triad on the degree), and
 * an offset of 0 adds no note.
 *
 * Pure functions here; hooks.s has the stock-facing entries and SCALES' and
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

int32_t hm_scale_ui(unsigned t);        /* hooks.s: mask << 4 | tonic, -1 KEY OFF */
int32_t hm_scale_play(unsigned t);

static const u8 white[12] = {0, 0, 1, 1, 2, 3, 3, 4, 4, 5, 5, 6};

/* Degree index of a NOTE value: 7 per octave, 0 = degree 1 of MIDI octave 0. */
int hm_degree(int note)
{
    return 7 * (note / 12) + white[note % 12];
}

/* The pitch of degree index d on scale (mask << 4 | tonic, -1: C major):
 * the scale's notes counted up from the tonic of d's octave. A scale of
 * fewer than seven notes runs on into the next octave. -1 outside 0..127. */
int hm_pitch(int d, int32_t scale)
{
    unsigned mask = MAJOR;
    int tonic = 0, b = 0, r, base;
    if (d < 0)
        return -1;
    if (scale >= 0 && (scale >> 4 & 0xfff)) {
        mask = scale >> 4 & 0xfff;
        tonic = scale & 15;
    }
    r = d % 7;
    base = 12 * (d / 7) + tonic;
    for (;;) {
        if (mask >> b & 1) {
            if (!r)
                break;
            r--;
        }
        if (++b == 12) {
            b = 0;
            base += 12;
        }
    }
    return base + b > 127 ? -1 : base + b;
}

static u8 note_byte(int n)
{
    return n < 0 || n > 127 ? 0xff : (u8)n;
}

/* The trig's four notes (stock's NOTE, NOTE + NOT2 - 64 ...) from the step's
 * lane (NOTE VEL LEN NOT2 NOT3 NOT4) under HARM; 0xff is no note. */
void hm_chord(const u8 *lane, int harm, int32_t scale, u8 *out)
{
    int d = hm_degree(lane[0] & 127);
    int root = hm_pitch(d, scale);
    out[0] = note_byte(root);
    for (int i = 1; i < 4; i++) {
        int off = lane[2 + i] - 64;
        if (root < 0)
            out[i] = 0xff;
        else if (harm == 1)
            out[i] = note_byte(root + off);
        else
            out[i] = off ? note_byte(hm_pitch(d + off, scale)) : 0xff;
    }
}

/* hooks.s hm_seq: track t's trig, its lane, its live record (HARM at +0x25),
 * the four bytes stock built. HARM OFF leaves them. */
void hm_fill(unsigned t, const u8 *lane, const u8 *live, u8 *out)
{
    int harm = live[0x20 + HARM_OFF];
    if (harm == 1 || harm == 2)
        hm_chord(lane, harm, hm_scale_play(t), out);
}

static int ui_harm(void)
{
    unsigned t = UI_TRACK, p = UI_PART;
    int harm;
    if (t > 7 || p > 3)
        return 0;
    harm = *(volatile u8 *)(BANK_RAM + SETUP + p * PART_STRIDE + t * 36 + HARM_OFF);
    return harm == 1 || harm == 2 ? harm : 0;
}

static int ui_note(void)
{
    return *(volatile u8 *)(BANK_RAM + PAGE1 + UI_PART * PART_STRIDE + UI_TRACK * 32) & 127;
}

/* NOTE SETUP F: HARM's three names. */
void hm_harm_fmt(char *buf, int value)
{
    static const char *const names[3] = {"OFF", "NOTE", "CHORD"};
    SPRINTF(buf, names[(unsigned)value < 3 ? value : 0]);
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

/* NOT2-4: under HARM the note it plays above the Part's NOTE (named as
 * stock names it) and the offset, in semitones under NOTE, in scale steps
 * under CHORD. */
void hm_not_fmt(char *buf, int value)
{
    int harm = ui_harm(), off = value - 64, d, n;
    if (!harm || !off || (unsigned)value > 127) {
        NOT_FMT(buf, value);
        return;
    }
    d = hm_degree(ui_note());
    n = harm == 1 ? hm_pitch(d, hm_scale_ui(UI_TRACK)) + off : hm_pitch(d + off, hm_scale_ui(UI_TRACK));
    NOTE_NAME(buf, n < 0 ? 0 : n > 127 ? 127 : n);
    SPRINTF(buf + 5, "%c%d", off < 0 ? '-' : '+', off < 0 ? -off : off);
}
