/* MACHINE ARP: what its files and its gate share. */
#ifndef MACHINE_ARP_H
#define MACHINE_ARP_H
#include <stdint.h>

enum { AR_TRACKS = 8, AR_CTX = 64, AR_IV = 4 };
enum { AR_OFF, AR_UP, AR_DOWN, AR_CYCL, AR_RND, AR_MODES };
enum { AR_SPEEDS = 7, AR_RANGE = 4, AR_NLEN = 16, AR_TRAN = 24 };
enum { AR_SAVED = 32, AR_CODES = AR_SAVED + 16 };       /* a chord: 0 OFF, CHORDS' shapes and types, 32 on the Kit's saved ones */
enum { AR_F_OFF = 1, AR_F_STAY = 2, AR_F_LATCH = 4 };   /* does not follow the scale; placed notes stay when it changes; LTCH */

/* A track's settings in one Part. speed: ar_step's index. range: octaves, 1..4, 0 the arp never touched. nlen:
 * sixteenths of the arp's step. tran: semitones, +-AR_TRAN. voice: CHORDS' style | bass << 4. ArMidi's four are CHORDS' to edit. */
typedef struct { uint8_t mode, speed, range, nlen, shape, voice, flags; int8_t tran; } ArSet;
typedef struct { uint8_t shape, voice, flags, spare; } ArMidi;

/* A Part's settings, and a Kit's (KITS keeps the same 324 bytes in its record, all zeros for a Kit from before them).
 * own: slot holds sixteen saved chords of its own (CHORDS' ChSlot form); without, the bank's play. */
enum { AR_SLOT_B = 14 };
typedef struct { ArSet a[AR_TRACKS]; ArMidi m[AR_TRACKS]; uint8_t own, pad[3], slot[16][AR_SLOT_B]; } ArPart;

/* An armed track: a machine whose arp is on. What every frame reads is the first 16 bytes, one cache line (hooks.s
 * ar_hook has the offsets). */
typedef struct ArRun {
    struct ArRun *next;         /* the next armed track, 0 the last */
    uint16_t prec, vrec;        /* the track's records, from PREC and VREC */
    int16_t ofs;                /* semitones << 8 over the track's own pitch, on its PTCH word every frame */
    uint16_t hold;              /* the note's AMP HOLD word; 0 until the track's first START */
    uint32_t due;               /* the next note */

    uint32_t end;               /* the end of the run */
    uint32_t step;              /* the arp's step */
    const ArSet *set;
    int32_t scale;              /* what iv was built on: the scale, mask << 4 | tonic, -1 none ... */
    uint16_t key;               /* ... and chord << 8 | voice ... */
    uint8_t root;               /* ... and the note's pitch class, 255 not built */
    uint8_t t, fresh;           /* the track; its START was the last frame: the rest of its work is still to do */
    uint8_t playing, inf, wave, ran;    /* ran: the sequencer ran at the START */
    uint8_t track_hold, live;           /* the track's AMP HOLD at the START; a key or a MIDI note started it */
    uint8_t n, idx, down;       /* the chord's notes, the place in n * range, CYCL's way down */
    uint8_t lspeed, lnlen;      /* what len was worked out for */
    uint8_t up, cancel;         /* the key was let go (LTCH plays on); ar_key: the same key again */
    int16_t note, next_note;    /* the note a run is on, raw; the one its START brought */
    uint16_t len;               /* the HOLD word NLEN gives */
    int8_t iv[AR_IV];
    uint16_t ctx;               /* the bank and Part it was armed in */
    int16_t base;               /* a chord key: its chord's bass over the track's pitch, as ofs */
    int16_t tofs;               /* TRAN as semitones << 8 from the note, on the scale when the track follows it ... */
    int8_t ltran;               /* ... and the TRAN it was worked out for */
} ArRun;

/* The module's clock and list; the first 16 bytes are one cache line (hooks.s has the offsets). */
typedef struct {
    uint32_t pos;               /* 1/2^19 sequencer steps, compared wrapping */
    uint16_t stepw;             /* the sequencer's step word last seen */
    uint8_t any;                /* ar_any: an arp is on somewhere in the project */
    uint8_t in;                 /* bit t: track t is in the list */
    ArRun *head;
    uint32_t due;               /* the earliest of the list's */

    uint32_t rnd;
    uint32_t ctx[4];            /* PLAYING, as the list was made */
    uint8_t poll;
} ArClock;

extern ArPart ar_set[AR_CTX], ar_sav[AR_CTX];   /* file.c: the working Parts, the saved ones */
extern uint8_t ar_dirty;
void ar_defaults(ArSet *a);             /* file.c: what an arp never touched starts from */
const uint8_t *ar_slots(unsigned ctx);  /* file.c: the sixteen chords a Part plays, its own or the bank's */
int32_t ar_scale_of(unsigned ctx, unsigned flags);      /* arp.c: a track's scale, mask << 4 | tonic, -1 none */
enum { AR_WAVE = 0x5756, AR_303 = 0x5442, AR_CX = 0x4358 };
int32_t ar_context(unsigned t);                         /* hooks.s: bank * 4 + Part the audio engine plays, < 0 none */
unsigned ar_machine_at(int32_t ctx, unsigned t);        /* arp.c: which of the three track t is in a Part, 0 none */
void ar_changed(void);                  /* arp.c: settings were written */
#endif
