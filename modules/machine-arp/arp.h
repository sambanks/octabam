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

/* What plays on a track, from a START to the next. Clock times are 1/256 sequencer steps (compared wrapping). */
typedef struct {
    uint32_t due, end;          /* the next note; the end of the run */
    const ArSet *set;
    int16_t ofs;                /* semitones << 8 over the track's own pitch, on its PTCH word every frame */
    uint16_t hold;              /* the note's AMP HOLD word */
    uint8_t playing, inf, wave;
    uint8_t n, idx, down;       /* the chord's notes, the place in n * range, CYCL's way down */
    uint8_t shape, lspeed, lnlen;   /* what iv and hold were built for */
    int8_t iv[AR_IV];
} ArRun;
#endif
