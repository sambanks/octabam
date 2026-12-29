/* MACHINE ARP: the arpeggiator of a WAVE, CX OSC or OCTA-303 track.
 *
 * A START of the track (a step, a key, a MIDI note) starts the arp; it runs for the track's AMP HOLD, and each of its
 * notes lasts NLEN. ar_frame runs once a frame between the frame builder (the records hold the locks, the scenes and
 * the LFOs) and the packer (which starts the voices): a note of the arp is the START bit the machines already
 * read and an offset on the track's PTCH word. Nothing goes through stock's trig path, so a step's sound locks stay
 * for the whole run and the track's own trigs are never held back. */
#include "ot_stock.h"
#include "arp.h"

enum {
    TEMPO_NOW = 0x8000181cu,    /* long: BPM * 24, the tempo the frame plays at */
    STEPW     = 0x800065b2u,    /* u16: the sequencer's step word */
    PING      = 0x800000e0u,    /* long: the frame's half, 0 or 1 */
    NIBBLE    = 0x46104d0cu,    /* a byte a track: bit 4 a START, bit 5 the clean form, low bits the sample it falls on */
    KILLMASK  = 0x8000184bu,    /* byte: STOP STOP, a bit a track */
    VREC      = 0x80000110u,    /* the DSP voice records, 64 bytes a track, + 0x200 a half: ATK HOLD REL ... << 8 */
    PREC      = 0x80000510u,    /* the PLAYBACK records, 48 bytes a track, + 0x180 a half: six words << 8 */
    AMPCMD    = 0x80004858u,    /* 8 bytes a track: byte 0 the AMP envelope's command (3 a START), +2 the sample */
    STARTS    = 0x10101010u,
    SUB_K     = 4329,           /* 2^32 / 992,250: tempo * SUB_K >> 24 = 1/256 steps a frame */

};

extern const int8_t wcf_chord[32][4];           /* WAVE's chords (modules/wavecf) */
extern const int32_t wcf_amp_hold[128];         /* the DSP's HOLD law, 1/128 steps */
int32_t ar_context(unsigned t);                 /* hooks.s: bank * 4 + Part the audio engine plays, < 0 none */
extern const uint8_t ch_bank[16][16][14];        /* CHORDS FACTORY's slots: how many notes, then the notes, lowest first */

/* The arp's step: 1/64 1/32 1/16 1/8 1/4 1/2 1/1 (a sequencer step is a 1/16). */
static const uint16_t ar_step[AR_SPEEDS] = { 64, 128, 256, 512, 1024, 2048, 4096 };

DATA ArSet ar_set[AR_CTX][AR_TRACKS] = {{{0}}};
DATA uint8_t ar_any = 0;                /* an arp is on somewhere in the project */
DATA uint8_t ar_live = 0;               /* bit t: track t's sound is the arp's (WAVE plays one note, not its chord) */
DATA ArRun ar_run[AR_TRACKS] = {{0}};
enum { SNAP = 24 };                    /* the clock goes on the step when it is this near, 1/256 steps */
static DATA struct { uint32_t pos, acc, running, rnd; uint16_t stepw; } ck = { 0, 0, 0, 0x2545f491u, 0 };

static unsigned rnd(void) {
    ck.rnd = ck.rnd * 1664525u + 1013904223u;
    return ck.rnd >> 16;
}

/* The chord's notes over the step's: each pitch class once (RNGE adds the octaves). */
static void build(ArRun *r, unsigned ctx, unsigned shape) {
    int8_t own[AR_IV];
    const int8_t *c = own;
    unsigned have = 4, n = 0;
    if (shape < 32) c = wcf_chord[shape];
    else {
        const uint8_t *v = ch_bank[ctx >> 2][shape - 32];
        have = v[0] < AR_IV ? v[0] : AR_IV;
        for (unsigned k = 0; k < have; k++) own[k] = (int8_t)(v[1 + k] - v[1]);
    }
    for (unsigned v = 0; v < have; v++) {
        unsigned k = 0;
        while (k < n && r->iv[k] != c[v] && r->iv[k] + 12 != c[v]) k++;
        if (k == n) r->iv[n++] = c[v];
    }
    if (!n) r->iv[n++] = 0;
    r->n = (uint8_t)n;
    r->shape = (uint8_t)shape;
}

/* The HOLD byte whose length is NLEN of the arp's step; the longest runs a quarter past it, so notes join. */
static void note_length(ArRun *r, unsigned step) {
    const ArSet *s = r->set;
    int32_t want = (int32_t)(s->nlen >= AR_NLEN ? step + (step >> 2) : step * s->nlen >> 4) >> 1;
    unsigned lo = 0, hi = 126;
    while (lo < hi) {
        unsigned m = (lo + hi) >> 1;
        if (wcf_amp_hold[m] < want) lo = m + 1;
        else hi = m;
    }
    r->hold = (uint16_t)(lo << 8);
    r->lspeed = s->speed;
    r->lnlen = s->nlen;
}

/* One note: its offset, its length, when the next is due. */
static void note(ArRun *r, unsigned first) {
    const ArSet *s = r->set;
    unsigned total = (unsigned)r->n * s->range, i = r->idx, step = ar_step[s->speed];
    if (s->mode == AR_RND) {
        i = rnd() % total;
    } else if (first) {
        r->down = 0;
        i = s->mode == AR_DOWN ? total - 1 : 0;
    } else if (s->mode == AR_DOWN) {
        i = i == 0 || i >= total ? total - 1 : i - 1;
    } else if (s->mode == AR_CYCL && total > 1) {
        if (i + 1 >= total) r->down = 1, i = total - 1;
        else if (!i) r->down = 0;
        i = r->down ? i - 1 : i + 1;
    } else {
        i = i + 1 >= total ? 0 : i + 1;
    }
    r->idx = (uint8_t)i;
    unsigned oct = 0;
    while (i >= r->n) i -= r->n, oct++;
    r->ofs = (int16_t)((r->iv[i] + 12 * (int)oct) << 8);
    if (r->lspeed != s->speed || r->lnlen != s->nlen) note_length(r, step);
    r->due += step;
}

/* A START of track t this frame: the arp starts over on it, or lets the track be. */
static void start(unsigned t, uint32_t vrec, uint32_t prec) {
    ArRun *r = &ar_run[t];
    ar_live &= (uint8_t)~(1u << t);
    int32_t ctx = ar_context(t);
    if (ctx < 0) return;
    const ArSet *s = &ar_set[ctx][t];
    if (!s->mode) return;
    uint32_t part = BANK_BLOB + PART_OFF + ((uint32_t)ctx >> 2) * BANK_STRIDE + (ctx & 3) * PART_STRIDE;
    if (U8(part + 0x22 + t) != 1) return;               /* the machines are signed FLEX tracks */
    uint32_t sig = part + 0x3c + 30 * t;
    unsigned id = U8(sig) << 8 | U8(sig + 1);
    if (U8(sig + 2) != 1 || (id != 0x5756 && id != 0x5442 && id != 0x4358)) return;     /* WV TB CX */
    r->set = s;
    r->wave = id == 0x5756;
    unsigned shape = r->wave ? U8(prec + 4) : s->shape;
    if (shape >= AR_SHAPES) shape = 0;
    if (!r->n || shape != r->shape || shape >= 32) build(r, (unsigned)ctx, shape);
    unsigned h = U8(vrec + 2);
    r->inf = h >= 127;
    r->due = ck.pos;
    r->end = ck.pos + (h >= 127 ? 0 : 2 * (uint32_t)wcf_amp_hold[h]);
    r->playing = 1;
    note(r, 1);
    ar_live |= (uint8_t)(1u << t);
}

/* A frame with a START on some track, or with an arp's sound on one. */
static void __attribute__((noinline)) tracks(unsigned starts, unsigned kill) {
    uint32_t ping = U32(PING), vrec = VREC + (ping << 9), prec = PREC + ping * 0x180;
    unsigned live = ar_live;
    for (unsigned t = 0; t < AR_TRACKS; t++, vrec += 64, prec += 48) {
        if (starts && U8(NIBBLE + t) & 0x10) {
            start(t, vrec, prec);
            live = ar_live;
            if (!(live >> t & 1)) continue;
        } else {
            if (!(live >> t & 1)) continue;
            ArRun *r = &ar_run[t];
            if (r->playing && ((int32_t)(ck.pos - r->due) >= 0 || kill >> t & 1)) {
                if (kill >> t & 1 || !r->set->mode || (!r->inf && (int32_t)(ck.pos - r->end) >= 0)) {
                    r->playing = 0;                     /* the last note rings out: its pitch and HOLD stay */
                } else {
                    note(r, 0);
                    U8(NIBBLE + t) = 0x30;              /* a clean START at the first sample, for the machine */
                    U16(AMPCMD + 2 + 8 * t) = 0;        /* and for the DSP's AMP envelope */
                    U8(AMPCMD + 8 * t) = 3;
                }
            }
        }
        const ArRun *r = &ar_run[t];
        int32_t p = U16(prec) + r->ofs;
        U16(prec) = (uint16_t)(p < 0 ? 0 : p > 0x7fff ? 0x7fff : p);
        U16(vrec + 2) = r->hold;
    }
}

/* Once a frame, before the packer (hooks.s, 0x4000d0ae), when an arp is on in the project. */
void ar_frame(void) {
    uint32_t a = ck.acc + (U32(TEMPO_NOW) * SUB_K >> 8);
    ck.pos += a >> 16;
    ck.acc = a & 0xffff;
    uint16_t w = U16(STEPW);
    if (w != ck.stepw) {
        ck.stepw = w;
        int32_t e = (int32_t)((ck.pos + 128) & ~255u) - (int32_t)ck.pos;
        if (e <= SNAP && e >= -SNAP) ck.pos += (uint32_t)e;
    }
    uint32_t run = U32(SEQ_TRANSPORT), kill = U8(KILLMASK);
    if (run != ck.running) {
        if (run != 1) kill = 0xff;                      /* STOP */
        ck.running = run;
    }
    uint32_t starts = (U32(NIBBLE) | U32(NIBBLE + 4)) & STARTS;
    if (starts || ar_live) tracks(starts, kill);
}
