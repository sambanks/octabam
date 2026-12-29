/* MACHINE ARP: what its files and its gate share. */
#ifndef MACHINE_ARP_H
#define MACHINE_ARP_H
#include <stdint.h>

enum { AR_TRACKS = 8, AR_CTX = 64, AR_IV = 4 };
enum { AR_OFF, AR_UP, AR_DOWN, AR_CYCL, AR_RND, AR_MODES };
enum { AR_SPEEDS = 7, AR_RANGE = 4, AR_NLEN = 16, AR_SHAPES = 48 };

/* A track's settings in one Part. shape: WAVE's chord list (0..31), then CHORDS FACTORY's sixteen slots; a WAVE track
 * uses its own CHRD instead. speed: ar_step's index. range: octaves, 1..4. nlen: sixteenths of the arp's step. */
typedef struct { uint8_t mode, speed, range, nlen, shape; } ArSet;

/* An armed track: a machine whose arp is on. What every frame reads comes first, in one 16-byte cache line. Clock
 * times are 1/256 sequencer steps, compared wrapping. */
typedef struct {
    uint32_t due;               /* the next note */
    uint16_t prec, vrec;        /* the track's records, from PREC and VREC */
    int16_t ofs;                /* semitones << 8 over the track's own pitch, on its PTCH word every frame */
    uint16_t hold;              /* the note's AMP HOLD word; 0 until the track's first START */
    uint8_t t, fresh;           /* the track; its START was the last frame: the rest of its work is still to do */
    uint16_t step;              /* the arp's step */

    uint32_t end;               /* the end of the run */
    const ArSet *set;
    int16_t first;              /* the offset a run starts on */
    uint16_t len;               /* the HOLD word NLEN gives */
    uint8_t playing, inf, wave, ran;    /* ran: the sequencer ran at the START */
    uint8_t track_hold, fidx;           /* the track's AMP HOLD at the START; first's place */
    uint8_t n, idx, down, shape;        /* the chord's notes, the place in n * range, CYCL's way down, iv's chord */
    int8_t iv[AR_IV];
    uint8_t lspeed, lnlen;      /* what len was worked out for */
    uint16_t ctx;               /* the bank and Part it was armed in */
} ArRun;
#endif
