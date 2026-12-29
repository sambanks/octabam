/* MACHINE ARP: what its files and its gate share. */
#ifndef MACHINE_ARP_H
#define MACHINE_ARP_H
#include <stdint.h>

enum { AR_TRACKS = 8, AR_CTX = 64, AR_IV = 4 };
enum { AR_OFF, AR_UP, AR_DOWN, AR_CYCL, AR_RND, AR_MODES };
enum { AR_SPEEDS = 7, AR_RANGE = 4, AR_NLEN = 16, AR_SHAPES = 48 };
enum { AR_K_DEF, AR_K_OFF, AR_K_PART, AR_K_OWN };       /* KEY; AR_K_OWN + 0..11 the track's own tonic, C..B */

/* A track's settings in one Part. shape: WAVE's chord list (0..31), then CHORDS FACTORY's sixteen slots; a WAVE track
 * uses its own CHRD instead. speed: ar_step's index. range: octaves, 1..4. nlen: sixteenths of the arp's step.
 * key: the scale the track's notes snap to; AR_K_DEF is the Part scale on a WAVE track and OFF on the others.
 * scale: a SCALES ID, with a tonic of the track's own. */
typedef struct { uint8_t mode, speed, range, nlen, shape, key, scale, spare; } ArSet;

/* An armed track: a machine whose arp is on, or an OCTA-303 or CX OSC with a scale. What every frame reads is the first
 * 16 bytes, one cache line (hooks.s ar_hook has the offsets). */
typedef struct ArRun {
    struct ArRun *next;         /* the next armed track, 0 the last */
    uint16_t prec, vrec;        /* the track's records, from PREC and VREC; vrec's bit 15: mask is not 0 */
    int16_t ofs;                /* semitones << 8 over the track's own pitch, on its PTCH word every frame */
    uint16_t hold;              /* the note's AMP HOLD word; 0 until the track's first START */
    int16_t semi, move;         /* with a mask: the raw semitone last placed on it, and how far that moved (<< 8) */

    uint32_t due;               /* the next note */
    uint32_t end;               /* the end of the run */
    uint32_t step;              /* the arp's step */
    const ArSet *set;

    int16_t first;              /* the offset a run starts on */
    uint16_t len;               /* the HOLD word NLEN gives */
    uint8_t t, fresh;           /* the track; its START was the last frame: the rest of its work is still to do */
    uint8_t playing, inf, wave, ran;    /* ran: the sequencer ran at the START */
    uint8_t track_hold, fidx;           /* the track's AMP HOLD at the START; first's place */
    uint8_t arp, live;                  /* the arp is on; a key or a MIDI note started it */
    uint8_t n, idx, down, shape;        /* the chord's notes, the place in n * range, CYCL's way down, iv's chord */
    uint8_t lspeed, lnlen;      /* what len was worked out for */
    int8_t iv[AR_IV];
    uint16_t mask;              /* its scale's pitch classes, 0 none or WAVE, which places its own notes */
    uint16_t ctx;               /* the bank and Part it was armed in */
} ArRun;

/* The module's clock and list; the first 16 bytes are one cache line (hooks.s has the offsets). */
typedef struct {
    uint32_t pos;               /* 1/2^19 sequencer steps, compared wrapping */
    uint16_t stepw;             /* the sequencer's step word last seen */
    uint8_t any;                /* ar_any: an arp or a scale of a track's own is on somewhere in the project */
    uint8_t in;                 /* bit t: track t is in the list */
    ArRun *head;
    uint32_t due;               /* the earliest of the list's */

    uint32_t rnd;
    uint32_t ctx[4];            /* PLAYING, as the list was made */
    uint8_t poll;
} ArClock;

void ar_sane(ArSet *a);                 /* file.c: in range; a track never set, all zeros, what its arp starts from */
void ar_audition(unsigned t, unsigned slot);    /* arp.c: CHORDS' slot editor */
void ar_changed(void);                  /* arp.c: settings were written */
#endif
