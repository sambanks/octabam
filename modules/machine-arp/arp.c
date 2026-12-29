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
    PLAYING   = 0x8000182au,    /* eight bytes the tracks' playing banks, eight their Parts */
    NEVER     = 0x40000000u,
    SUB_K     = 4329,           /* 2^32 / 992,250: tempo * SUB_K >> 24 = 1/256 steps a frame */
};
enum { SNAP = 24 };                    /* the clock goes on the step when it is this near, 1/256 steps */

extern const int8_t wcf_chord[32][4];           /* WAVE's chords (modules/wavecf) */
extern const int32_t wcf_amp_hold[128];         /* the DSP's HOLD law, 1/128 steps */
int32_t ar_part_scale(unsigned ctx);           /* hooks.s: SCALES' Part scale, ID << 4 | tonic, < 0 OFF */
uint32_t ar_mask_c(unsigned id);                /* hooks.s: a scale's pitch classes over its tonic, 0 no such ID */
int32_t ar_context(unsigned t);                 /* hooks.s: bank * 4 + Part the audio engine plays, < 0 none */
extern const uint8_t ch_bank[16][16][14];        /* CHORDS FACTORY's slots: how many notes, then the notes, lowest first */

/* The arp's step: 1/64 1/32 1/16 1/8 1/4 1/2 1/1 (a sequencer step is a 1/16). */
static const uint16_t ar_step[AR_SPEEDS] = { 64, 128, 256, 512, 1024, 2048, 4096 };

extern ArSet ar_set[AR_CTX][AR_TRACKS]; /* hooks.s: every Part's settings */
DATA uint8_t ar_any = 0;                /* an arp or a scale of a track's own is on somewhere in the project */
DATA uint8_t ar_live = 0;               /* bit t: track t's arp is on (WAVE plays one note, not its chord) */
DATA __attribute__((aligned(16))) ArRun ar_run[AR_TRACKS] = {{0}};
static DATA __attribute__((aligned(16))) struct {
    uint32_t pos, acc;
    uint16_t stepw;
    uint8_t poll, in;                   /* in: bit t, track t is in the list */
    ArRun *list[AR_TRACKS + 1];         /* the armed tracks, 0 ends it */
    uint32_t ctx[4];                    /* PLAYING, as the list was made */
    uint32_t rnd;
} ck = { 0, 0, 0, 0, 0, {0}, {0}, 0x2545f491u };

/* The pitch classes track t's notes snap to in Part ctx, 0 none. */
static uint32_t scale_of(const ArSet *s, unsigned ctx, unsigned wave) {
    unsigned id, tonic, key = s->key;
    if (key == AR_K_OFF || (key == AR_K_DEF && !wave)) return 0;
    if (key >= AR_K_OWN) id = s->scale, tonic = key - AR_K_OWN;
    else {
        int32_t v = ar_part_scale(ctx);
        if (v < 0) return 0;
        id = (uint32_t)v >> 4, tonic = v & 15;
    }
    uint32_t m = ar_mask_c(id) << tonic;
    return (m | m >> 12) & 0xfff;
}

/* WAVE at a START (hooks.s ar_scale): the scale of track t in the Part the audio engine plays. */
uint32_t ar_track_mask(unsigned t) {
    int32_t ctx = ar_context(t);
    return ctx < 0 ? 0 : scale_of(&ar_set[ctx][t], (unsigned)ctx, 1);
}

/* How far raw semitone n (64 = C) is from its scale: the nearest note, ties downward, as the machines and SCALES do. */
static int16_t snap(unsigned n, unsigned mask) {
    unsigned pc = (n + 8) % 12;
    for (unsigned d = 0; d <= 6; d++) {
        if (mask >> (pc >= d ? pc - d : pc + 12 - d) & 1) return (int16_t)(-256 * (int)d);
        if (mask >> (pc + d >= 12 ? pc + d - 12 : pc + d) & 1) return (int16_t)(256 * d);
    }
    return 0;
}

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
static void note_length(ArRun *r) {
    const ArSet *s = r->set;
    unsigned step = ar_step[s->speed];
    int32_t want = (int32_t)(s->nlen >= AR_NLEN ? step + (step >> 2) : step * s->nlen >> 4) >> 1;
    unsigned lo = 0, hi = 126;
    while (lo < hi) {
        unsigned m = (lo + hi) >> 1;
        if (wcf_amp_hold[m] < want) lo = m + 1;
        else hi = m;
    }
    r->len = (uint16_t)(lo << 8);
    r->step = (uint16_t)step;
    r->lspeed = s->speed;
    r->lnlen = s->nlen;
}

/* The offset of place i in the chord's notes over RNGE octaves. */
static int16_t place(ArRun *r, unsigned i) {
    unsigned oct = 0;
    while (i >= r->n) i -= r->n, oct++;
    return (int16_t)((r->iv[i] + 12 * (int)oct) << 8);
}

/* What the next START will play, worked out ahead of it. */
static void ready(ArRun *r, unsigned shape) {
    const ArSet *s = r->set;
    if (!r->wave) {
        r->mask = (uint16_t)scale_of(s, r->ctx, 0);
        r->semi = -1;
    }
    if (!r->arp) return;
    if (!r->n || shape != r->shape || shape >= 32) build(r, r->ctx, shape);
    if (r->lspeed != s->speed || r->lnlen != s->nlen) note_length(r);
    unsigned total = (unsigned)r->n * s->range;
    r->fidx = (uint8_t)(s->mode == AR_DOWN ? total - 1 : s->mode == AR_RND ? rnd() % total : 0);
    r->first = place(r, r->fidx);
}

/* The place after r->idx. */
static unsigned next(ArRun *r) {
    const ArSet *s = r->set;
    unsigned total = (unsigned)r->n * s->range, i = r->idx;
    if (s->mode == AR_RND) return rnd() % total;
    if (s->mode == AR_DOWN) return i == 0 || i >= total ? total - 1 : i - 1;
    if (s->mode == AR_CYCL && total > 1) {
        if (i + 1 >= total) r->down = 1, i = total - 1;
        else if (!i) r->down = 0;
        return r->down ? i - 1 : i + 1;
    }
    return i + 1 >= total ? 0 : i + 1;
}

/* Is track t a machine with its arp or a scale to keep, in the Part the audio engine plays: arm it, or disarm it. */
static void arm(unsigned t) {
    ArRun *r = &ar_run[t];
    unsigned bit = 1u << t, on = 0, arp = 0;
    int32_t ctx = ar_context(t);
    const ArSet *s = 0;
    if (ctx >= 0) {
        s = &ar_set[ctx][t];
        if (s->mode || s->key) {
            uint32_t part = BANK_BLOB + PART_OFF + ((uint32_t)ctx >> 2) * BANK_STRIDE + (ctx & 3) * PART_STRIDE;
            uint32_t sig = part + 0x3c + 30 * t;
            unsigned id = (unsigned)U8(sig) << 8 | U8(sig + 1);
            if (U8(part + 0x22 + t) == 1 && U8(sig + 2) == 1                /* a signed FLEX track: WV TB CX */
                && (id == 0x5756 || id == 0x5442 || id == 0x4358)) {
                r->wave = id == 0x5756;
                arp = s->mode ? bit : 0;
                on = arp || (!r->wave && s->key > AR_K_OFF) ? bit : 0;
            }
        }
    }
    if (on) {
        r->t = (uint8_t)t;
        r->prec = (uint16_t)(48 * t);
        r->vrec = (uint16_t)(64 * t + 2);
        r->set = s;
        r->ctx = (uint16_t)ctx;
        r->arp = arp != 0;
        if (r->wave) r->mask = 0;
        ready(r, r->wave ? (r->n ? r->shape : 0) : s->shape < AR_SHAPES ? s->shape : 0);
    }
    if ((ar_live & bit) == arp && (ck.in & bit) == on) return;
    if (on) {
        r->hold = 0;
        r->ofs = 0;
        r->playing = r->fresh = 0;
        r->due = ck.pos + NEVER;
    }
    ar_live = (uint8_t)((ar_live & ~bit) | arp);
    ck.in = (uint8_t)((ck.in & ~bit) | on);
    ArRun **l = ck.list;
    for (unsigned k = 0; k < AR_TRACKS; k++) if (ck.in >> k & 1) *l++ = &ar_run[k];
    *l = 0;
}

/* The playing Parts changed: every track again. Only where a START is due does it matter at once. */
static void __attribute__((noinline)) rearm(void) {
    for (unsigned k = 0; k < 4; k++) ck.ctx[k] = U32(PLAYING + 4 * k);
    for (unsigned t = 0; t < AR_TRACKS; t++) arm(t);
}

static unsigned moved(void) {
    return ck.ctx[0] != U32(PLAYING) || ck.ctx[1] != U32(PLAYING + 4) || ck.ctx[2] != U32(PLAYING + 8)
        || ck.ctx[3] != U32(PLAYING + 12);
}

/* A new step, on a frame without a START: the clock goes on the step when it is near it, and one track is looked at
 * again (a machine chosen, a setting turned). */
static void __attribute__((noinline)) stepped(uint16_t w) {
    ck.stepw = w;
    int32_t e = (int32_t)((ck.pos + 128) & ~255u) - (int32_t)ck.pos;
    if (e <= SNAP && e >= -SNAP) ck.pos += (uint32_t)e;
    arm(ck.poll++ & 7);
}

/* The note due on an armed track. */
static void __attribute__((noinline)) event(ArRun *r) {
    uint32_t due = r->due;
    if (r->fresh) {                                     /* its START was a frame ago: what could wait */
        r->fresh = 0;
        r->idx = r->fidx;
        r->down = 0;
        r->playing = 1;
        r->inf = r->track_hold >= 127;
        r->end = due + (r->inf ? 0 : 2 * (uint32_t)wcf_amp_hold[r->track_hold]);
        r->ran = U32(SEQ_TRANSPORT) == 1;
        r->due = due + r->step;
        ready(r, r->shape);
        return;
    }
    r->due = ck.pos + NEVER;
    if (!r->playing) return;
    if ((!r->inf && (int32_t)(ck.pos - r->end) >= 0) || (r->ran && U32(SEQ_TRANSPORT) != 1)
        || U8(KILLMASK) >> r->t & 1) {
        r->playing = 0;                                 /* the last note rings out: its pitch and HOLD stay */
        return;
    }
    r->idx = (uint8_t)next(r);
    r->ofs = place(r, r->idx);
    r->hold = r->len;
    r->due = due + r->step;
    U8(NIBBLE + r->t) = 0x30;                           /* a clean START at the first sample, for the machine */
    U16(AMPCMD + 2 + 8 * r->t) = 0;                     /* and for the DSP's AMP envelope */
    U8(AMPCMD + 8 * r->t) = 3;
}

/* Once a frame, before the packer (hooks.s, 0x4000d0ae), when an arp is on in the project. A START takes what ready
 * left for it; the rest of its work waits for the next frame, away from the sequencer's own at a step. */
void ar_frame(void) {
    uint32_t a = ck.acc + U32(TEMPO_NOW) * SUB_K, starts = (U32(NIBBLE) | U32(NIBBLE + 4)) & STARTS;
    ck.acc = a & 0xffffff;
    ck.pos += a >> 24;
    if (starts) {
        if (moved()) rearm();
    } else if (U16(STEPW) != ck.stepw) {
        stepped(U16(STEPW));
    }
    ArRun **l = ck.list, *r = *l;
    if (!r) return;
    uint32_t half = U32(PING) << 7, prec = PREC + 3 * half, vrec = VREC + 4 * half;
    do {
        uint32_t p = prec + r->prec, v = vrec + r->vrec;
        if (starts && r->arp && U8(NIBBLE + r->t) & 0x10) {
            if (r->wave && U8(p + 4) != r->shape) ready(r, U8(p + 4) < AR_SHAPES ? U8(p + 4) : 0);
            r->track_hold = U8(v);
            r->ofs = r->first;
            r->hold = r->len;
            r->due = ck.pos;
            r->fresh = 1;
        } else if (!starts && (int32_t)(ck.pos - r->due) >= 0) {
            event(r);
            starts = STARTS;                            /* one a frame: another's waits for the next (0.36 ms) */
        }
        if (r->hold) U16(v) = r->hold;
        if (r->hold || r->mask) {
            int32_t w = U16(p) + r->ofs;
            if (r->mask) {
                int n = (w + 128) >> 8;
                if (n != r->semi) r->semi = (int16_t)n, r->move = snap((unsigned)(n + 120), r->mask);
                w += r->move;
            }
            U16(p) = (uint16_t)(w < 0 ? 0 : w > 0x7fff ? 0x7fff : w);
        }
    } while ((r = *++l));
}

/* Settings were written (a load, a Part gesture, the page): is any on, and every track looked at again. */
void ar_changed(void) {
    const ArSet *s = ar_set[0];
    unsigned any = 0;
    for (unsigned k = 0; k < AR_CTX * AR_TRACKS; k++) any |= s[k].mode | s[k].key;
    if (!any) {
        ar_any = 0;
        ar_live = 0;
        ck.in = 0;
        ck.list[0] = 0;
    }
    ck.ctx[0] = ~0u;                    /* no bank: the next START arms them all */
    if (any) ar_any = 1;
}
