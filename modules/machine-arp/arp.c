/* MACHINE ARP: the chord and the arpeggiator of a WAVE, CX OSC or OCTA-303 track.
 *
 * A START of the track starts the arp, over the track's chord on that note (its SHPE, from the Part scale while the track
 * follows it). Started by a step it runs for the track's AMP HOLD; by a key or a MIDI note, for as long as that is held,
 * and with LTCH until the same key again or STOP. Each of its notes lasts NLEN. ar_frame runs once a frame between the
 * frame builder (the records hold the locks, the scenes and the LFOs) and the packer (which starts the voices): a note of
 * the arp is the START bit the machines already read and an offset on the track's PTCH word. Nothing goes through stock's
 * trig path, so a step's sound locks stay for the whole run and the track's own trigs are never held back. */
#include "ot_stock.h"
#include "arp.h"
#include "../chords/chords.h"

enum {
    TEMPO_NOW = 0x8000181cu,    /* long: BPM * 24, the tempo the frame plays at */
    STEPW     = 0x800065b2u,    /* u16: the sequencer's step word */
    PING      = 0x800000e0u,    /* long: the frame's half, 0 or 1 */
    NIBBLE    = 0x46104d0cu,    /* a byte a track: bit 4 a START, bit 5 the clean form, low bits the sample it falls on */
    KILLMASK  = 0x8000184bu,    /* byte: STOP STOP, a bit a track */
    VREC      = 0x80000110u,    /* the DSP voice records, 64 bytes a track, + 0x200 a half: ATK HOLD REL ... << 8 */
    PREC      = 0x80000510u,    /* the PLAYBACK records, 48 bytes a track, + 0x180 a half: six words << 8 */
    AMPCMD    = 0x80004858u,    /* 8 bytes a track: byte 0 the AMP envelope's command (3 a START), +2 the sample */
    LIVE      = 0x46c7e9f8u,    /* byte: a trig or CHROMATIC key holds the track, a bit a track ... */
    GATE      = 0x46c7fb08u,    /* ... and a MIDI note does */
    STARTS    = 0x10101010u,
    PLAYING   = 0x8000182au,    /* eight bytes the tracks' playing banks, eight their Parts */
    NEVER     = 0x40000000u,
    STEP      = 1 << 19,        /* the clock's sequencer step */
};
enum { SNAP = 24 * (STEP / 256) };      /* the clock goes on the step when it is this near */
enum { GUARD = 4 * (STEP / 256) };      /* an arp's note waits this long (2 ms at 120 BPM): a trig due with it comes first */

extern const int8_t wcf_chord[32][4];           /* WAVE's chords (modules/wavecf) */
extern const int32_t wcf_amp_hold[128];         /* the DSP's HOLD law, 1/128 steps */
int32_t ar_part_scale(unsigned ctx);           /* hooks.s: SCALES' Part scale, ID << 4 | tonic, < 0 OFF */
uint32_t ar_mask_c(unsigned id);                /* hooks.s: a scale's pitch classes over its tonic, 0 no such ID */

/* The arp's step: 1/64 1/32 1/16 1/8 1/4 1/2 1/1 (a sequencer step is a 1/16). */
static const uint32_t ar_step[AR_SPEEDS] = { STEP / 4, STEP / 2, STEP, 2 * STEP, 4 * STEP, 8 * STEP, 16 * STEP };

DATA uint8_t ar_live = 0;               /* bit t: track t's arp is on (WAVE plays one note, not its chord) */
DATA __attribute__((aligned(16))) ArRun ar_run[AR_TRACKS] = {{0}};
extern ArClock ar_ck;                   /* hooks.s */
#define ck ar_ck
extern uint8_t ch_wlive[8];             /* CHORDS FACTORY: the slot + 1 a chord key plays on a WAVE track */
DATA uint8_t ar_aud = 0;                /* the track CHORDS' editor sounds a saved chord on + 1, 0 none */
DATA ArSet ar_aud_set = {0};            /* what it plays meanwhile */
DATA uint8_t ar_raw[AR_TRACKS] = {0};   /* a chord key held on the track: its saved chord's bass, raw */
extern ChVoicing ch_played;             /* CHORDS FACTORY: the chord last played on a track */

/* A Part's scale as CHORDS has it, mask << 4 | tonic; -1 OFF, or for a track that does not follow it. */
int32_t ar_scale_of(unsigned ctx, unsigned flags) {
    int32_t v = flags & AR_F_OFF ? -1 : ar_part_scale(ctx);
    uint32_t m = v < 0 ? 0 : ar_mask_c((uint32_t)v >> 4);
    return m ? (int32_t)(m << 4 | (v & 15)) : -1;
}

/* WAVE at a START (hooks.s ar_scale): the pitch classes track t's notes snap to, 0 none. Only a track from before
 * AR_F_STAY moves its placed notes; ar_key moved a key's already. */
uint32_t ar_track_mask(unsigned t) {
    int32_t ctx = ar_context(t);
    unsigned f = ctx < 0 ? AR_F_OFF : ar_set[ctx].a[t].flags;
    if (f & AR_F_OFF || (f & AR_F_STAY && !(U8(GATE) >> t & 1))) return 0;      /* a MIDI note held: it plays on the scale */
    int32_t v = ar_scale_of((unsigned)ctx, 0);
    uint32_t m = v < 0 ? 0 : (uint32_t)(v >> 4) << (v & 15);
    return (m | m >> 12) & 0xfff;
}

/* A track's chord on a note (60 = C) in a Part: how many notes, their intervals over it; 0 OFF. */
static unsigned track_chord(const ArPart *p, unsigned ctx, unsigned t, int note, int8_t iv[AR_IV]) {
    const ArSet *a = &p->a[t];
    if (a->shape >= AR_SAVED) {                         /* a saved chord, on the note as its bass */
        const uint8_t *v = ar_slots(ctx) + AR_SLOT_B * (a->shape - AR_SAVED);
        for (unsigned k = 0; k < v[0]; k++) iv[k] = (int8_t)(v[1 + k] - v[1]);
        return v[0];
    }
    return a->shape ? ch_shape(ar_scale_of(ctx, a->flags), note, a->shape, a->voice, iv) : 0;
}

/* WAVE CF's CHRD on TRCK, at its START (chords' ch_wave_chord): the chord on pitch p (semitones << 8, 0 = C). */
int ar_wave_chord(unsigned t, int32_t p, int8_t *iv) {
    int32_t ctx = ar_context(t);
    return ctx < 0 ? 0 : (int)track_chord(&ar_set[ctx], (unsigned)ctx, t, 60 + ((p + 128) >> 8), iv);
}

/* The saved chords a WAVE track's CHRD plays: its playing Part's. */
const uint8_t *ar_slots_play(unsigned t) {
    int32_t ctx = ar_context(t);
    return ar_slots(ctx < 0 ? 0 : (unsigned)ctx);
}

static unsigned rnd(void) {
    ck.rnd = ck.rnd * 1664525u + 1013904223u;
    return ck.rnd >> 16;
}

/* A saved chord's notes over its bass. */
static void saved(ArRun *r, unsigned slot) {
    const uint8_t *v = ar_slots(r->ctx) + AR_SLOT_B * (slot & 15);
    unsigned n = v[0] < AR_IV ? v[0] : AR_IV;
    for (unsigned k = 0; k < n; k++) r->iv[k] = (int8_t)(v[1 + k] - v[1]);
    if (!n) r->iv[n++] = 0;
    r->n = (uint8_t)n;
    r->key = 0xffff;
}

/* The notes the arp runs over from this pitch word (raw << 8, 64 = C): built again only when the chord, the scale or
 * the note's pitch class is another. chrd: WAVE's CHRD, TRCK the track's own chord. */
enum { TRCK = 48 };
static void build(ArRun *r, unsigned chrd, unsigned pitch) {
    const ArSet *s = r->set;
    if (chrd < TRCK && chrd >= AR_SAVED) {
        saved(r, chrd - AR_SAVED);
        return;
    }
    if (chrd >= TRCK && s->shape >= AR_SAVED) {
        saved(r, s->shape - AR_SAVED);
        return;
    }
    int note = (int)((pitch + 128) >> 8) - 4;           /* 60 = C */
    unsigned pc = (unsigned)(note + 12) % 12u, n = 0;
    int32_t scale = chrd < TRCK ? -1 : ar_scale_of(r->ctx, s->flags);
    uint16_t key = (uint16_t)(chrd << 8 | (chrd < TRCK ? 0 : s->shape << 3 ^ s->voice));
    if (r->n && r->root == pc && r->key == key && r->scale == scale) return;
    r->root = (uint8_t)pc;
    r->key = key;
    r->scale = scale;
    if (chrd >= TRCK) n = track_chord(&ar_set[r->ctx], r->ctx, r->t, note, r->iv);
    else for (unsigned v = 0; v < 4; v++) {             /* each pitch class once: RNGE adds the octaves */
        const int8_t *c = wcf_chord[chrd];
        unsigned k = 0;
        while (k < n && r->iv[k] != c[v] && r->iv[k] + 12 != c[v]) k++;
        if (k == n) r->iv[n++] = c[v];
    }
    if (!n) r->iv[n++] = 0;
    r->n = (uint8_t)n;
}

/* The HOLD byte whose length is NLEN of the arp's step; the longest runs a quarter past it, so notes join. */
static void note_length(ArRun *r) {
    const ArSet *s = r->set;
    uint32_t step = ar_step[s->speed];
    int32_t want = (int32_t)(s->nlen >= AR_NLEN ? step + (step >> 2) : (step >> 4) * s->nlen) >> 12;     /* 1/128 steps */
    unsigned lo = 0, hi = 126;
    while (lo < hi) {
        unsigned m = (lo + hi) >> 1;
        if (wcf_amp_hold[m] < want) lo = m + 1;
        else hi = m;
    }
    r->len = (uint16_t)(lo << 8);
    r->step = step;
    r->lspeed = s->speed;
    r->lnlen = s->nlen;
}

/* TRAN over a note (raw, 64 = C): onto the scale's nearest where the track follows it. */
static void transpose(ArRun *r, int raw) {
    int d = r->ltran = r->set->tran;
    if (d) d = ch_snap(ar_scale_of(r->ctx, r->set->flags), raw - 4 + d) - (raw - 4);
    r->tofs = (int16_t)(d << 8);
}

/* The offset of place i in the chord's notes over RNGE octaves. */
static int16_t place(ArRun *r, unsigned i) {
    unsigned oct = 0;
    while (i >= r->n) i -= r->n, oct++;
    int o = ((r->iv[i] + 12 * (int)oct) << 8) + r->base + r->tofs;
    return (int16_t)(o > 0x7fff ? 0x7fff : o < -0x7fff ? -0x7fff : o);
}

/* The place a run starts on. */
static void first(ArRun *r) {
    const ArSet *s = r->set;
    unsigned total = (unsigned)r->n * s->range;
    r->idx = (uint8_t)(s->mode == AR_DOWN ? total - 1 : s->mode == AR_RND ? rnd() % total : 0);
    r->ofs = place(r, r->idx);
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

/* Is track t a machine with its arp on, in the Part the audio engine plays: arm it, or disarm it. */
static void arm(unsigned t) {
    ArRun *r = &ar_run[t];
    unsigned bit = 1u << t, on = 0;
    int32_t ctx = ar_context(t);
    const ArSet *s = 0;
    if (ctx >= 0) {
        s = ar_aud == t + 1 ? &ar_aud_set : &ar_set[ctx].a[t];
        if (s->mode) {
            unsigned id = ar_machine_at(ctx, t);
            if (id) {
                r->wave = id == AR_WAVE;
                on = bit;
            }
        }
    }
    if (on) {
        r->t = (uint8_t)t;
        r->prec = (uint16_t)(48 * t);
        r->vrec = (uint16_t)(64 * t + 2);
        if (r->set != s || r->ctx != ctx) r->n = 0;
        r->set = s;
        r->ctx = (uint16_t)ctx;
        if (r->lspeed != s->speed || r->lnlen != s->nlen) note_length(r);
    }
    if ((ar_live & bit) == on) return;
    if (on) {
        r->hold = 0;
        r->ofs = 0;
        r->playing = r->fresh = 0;
        r->due = ck.pos + NEVER;
    }
    ar_live = ck.in = (uint8_t)((ar_live & ~bit) | on);
    ArRun *l = 0;
    for (unsigned k = AR_TRACKS; k--;) if (ck.in >> k & 1) ar_run[k].next = l, l = &ar_run[k];
    ck.head = l;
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
    int32_t e = (int32_t)((ck.pos + STEP / 2) & ~(STEP - 1u)) - (int32_t)ck.pos;
    if (e <= SNAP && e >= -SNAP) ck.pos += (uint32_t)e;
    arm(ck.poll++ & 7);
}

/* The run's end: the last note rings out, its pitch and HOLD stay. */
static unsigned over(ArRun *r) {
    unsigned held = (U8(LIVE) | U8(GATE)) >> r->t & 1;
    if (U8(KILLMASK) >> r->t & 1 || r->cancel || !r->set->mode || (r->set == &ar_aud_set && !ar_aud)) return 1;
    if (r->live) {
        if (!held) r->up = 1;
        return (r->up && !(r->set->flags & AR_F_LATCH)) || (r->ran && r->up && U32(SEQ_TRANSPORT) != 1);
    }
    return (!r->inf && (int32_t)(ck.pos - r->end) >= 0) || (r->ran && U32(SEQ_TRANSPORT) != 1);
}

/* The note due on an armed track. */
static void __attribute__((noinline)) event(ArRun *r) {
    uint32_t due = r->due;
    if (r->fresh) {                                     /* its START was a frame ago: what could wait */
        unsigned was = r->playing && r->live && r->up && r->set->flags & AR_F_LATCH;
        r->fresh = 0;
        r->down = 0;
        r->inf = r->track_hold >= 127;
        r->end = due + (r->inf ? 0 : (uint32_t)wcf_amp_hold[r->track_hold] << 12);
        r->ran = U32(SEQ_TRANSPORT) == 1;
        r->live = (U8(LIVE) | U8(GATE)) >> r->t & 1;
        r->up = r->cancel = 0;
        r->due = due + r->step + GUARD;
        /* a latched run and the same trig key or MIDI note again: this note ends it */
        r->playing = !(was && r->live && r->next_note == r->note);
        r->note = r->next_note;
        if (!r->playing) r->due = ck.pos + NEVER;
        return;
    }
    r->due = ck.pos + NEVER;
    if (!r->playing) return;
    if (over(r)) {
        r->playing = 0;
        return;
    }
    if (U32(SEQ_TRANSPORT) == 1) r->ran = 1;
    if (r->lspeed != r->set->speed || r->lnlen != r->set->nlen) note_length(r);
    if (r->ltran != r->set->tran) {                     /* TRAN turned: the chord on the note it is now */
        transpose(r, r->note);
        if (r->key != 0xffff) build(r, r->key >> 8, (unsigned)((r->note << 8) + r->tofs));
    }
    r->idx = (uint8_t)next(r);
    r->ofs = place(r, r->idx);
    r->hold = r->len;
    r->due = due + r->step;
    U8(NIBBLE + r->t) = 0x30;                           /* a clean START at the first sample, for the machine */
    U16(AMPCMD + 2 + 8 * r->t) = 0;                     /* and for the DSP's AMP envelope */
    U8(AMPCMD + 8 * r->t) = 3;
}

/* A frame with something to do (hooks.s ar_hook does the others): a START, a new step, or a note due. A START
 * builds its chord when it is another; the rest of its work waits for the next frame, away from the sequencer's own. */
void ar_busy(uint32_t starts) {
    if (starts) {
        if (moved()) rearm();
    } else if (U16(STEPW) != ck.stepw) {
        stepped(U16(STEPW));
    }
    uint32_t half = U32(PING) << 7, prec = PREC + 3 * half, vrec = VREC + 4 * half, soon = ck.pos + NEVER;
    for (ArRun *r = ck.head; r; r = r->next) {
        uint32_t p = prec + r->prec, v = vrec + r->vrec;
        if (starts && U8(NIBBLE + r->t) & 0x10) {
            r->next_note = (int16_t)((U16(p) + 128) >> 8);
            transpose(r, r->next_note);
            unsigned live = r->set == &ar_aud_set ? ar_aud_set.shape - AR_SAVED + 1u : ch_wlive[r->t];
            r->base = 0;
            if (live && live <= 16) {                   /* a chord key: its notes as they were saved */
                saved(r, live - 1);
                r->base = (int16_t)((ar_raw[r->t] << 8) - U16(p));
            } else build(r, r->wave && U8(p + 4) < TRCK ? U8(p + 4) : TRCK, (unsigned)(U16(p) + r->tofs));
            first(r);
            r->track_hold = U8(v);
            r->hold = r->len;
            r->due = ck.pos;
            r->fresh = 1;
        } else if (!starts && (int32_t)(ck.pos - r->due) >= 0) {
            event(r);
            starts = STARTS;                            /* one a frame: another's waits for the next (0.36 ms) */
        }
        int32_t w = U16(p) + r->ofs;
        U16(p) = (uint16_t)(w < 0 ? 0 : w > 0x7fff ? 0x7fff : w);
        if (r->hold) U16(v) = r->hold;
        if ((int32_t)(r->due - soon) < 0) soon = r->due;
    }
    ck.due = soon;
}

/* Settings were written (a load, a Part gesture, the page): is any on, and every track looked at again. */
void ar_changed(void) {
    unsigned any = ar_aud;
    for (unsigned c = 0; c < AR_CTX; c++)
        for (unsigned t = 0; t < AR_TRACKS; t++) any |= ar_set[c].a[t].mode;
    if (!any) {
        ck.any = 0;
        ar_live = 0;
        ck.in = 0;
        ck.head = 0;
    }
    ck.ctx[0] = ~0u;                    /* no bank: the next START arms them all */
    if (any) ck.any = 1;
}

/* The machine on audio track t of a Part in memory: 'WV', 'TB' or 'CX', 0 none. */
unsigned ar_machine_at(int32_t ctx, unsigned t) {
    if (ctx < 0) return 0;
    uint32_t part = BANK_BLOB + PART_OFF + ((uint32_t)ctx >> 2) * BANK_STRIDE + (ctx & 3) * PART_STRIDE;
    uint32_t sig = part + 0x3c + 30 * t;
    unsigned id = (unsigned)U8(sig) << 8 | U8(sig + 1);
    return U8(part + 0x22 + t) == 1 && U8(sig + 2) == 1 && (id == AR_WAVE || id == AR_303 || id == AR_CX) ? id : 0;
}

/* CHORDS sounds a saved chord on track t, just before it fires the track's trig; slot 16 ends it. CX OSC and OCTA-303 play
 * its notes one after another; WAVE plays the chord itself. raw: its bass. */
void ar_audition(unsigned t, unsigned slot, unsigned raw) {
    if (slot < 16) {
        ArSet a = { (uint8_t)(ar_machine_at(ar_context(t), t) == AR_WAVE ? AR_OFF : AR_UP), 2, 1, 8, (uint8_t)(AR_SAVED + slot),
                    0, AR_F_OFF, 0 };
        ar_aud_set = a;
        ar_raw[t] = (uint8_t)raw;
        ar_aud = (uint8_t)(t + 1);
    } else ar_aud = 0;
    ar_changed();
}

/* A chord key of the CHORDS trig mode on audio track t. The track's arp plays the saved chord (ch_wlive names it); CX OSC and
 * OCTA-303 with their arp off play its notes one after another while the key is held. */
void ar_chord_key(unsigned t, unsigned slot, unsigned raw, unsigned edge) {
    int32_t ctx = ar_context(t);
    ar_raw[t] = (uint8_t)raw;
    if (!edge) {
        if (ar_aud == t + 1) ar_audition(t, 16, 0);
    } else if (ctx >= 0 && !ar_set[ctx].a[t].mode && ar_machine_at(ctx, t) != AR_WAVE) ar_audition(t, slot, raw);
}

/* A CHROMATIC key pressed on audio track t (hooks.s ar_key_hook): the pitch it plays, raw; -1 the key ends a latched run
 * and plays nothing. A WAVE track that follows the scale takes the key on it (the others' keys are on it already). */
int ar_key(unsigned t, int raw) {
    int32_t ctx = ar_context(t);
    if (ctx < 0 || t >= AR_TRACKS) return raw;
    ArPart *p = &ar_set[ctx];
    const ArSet *a = &p->a[t];
    unsigned id = ar_machine_at(ctx, t);
    if (!id || ch_wlive[t]) return raw;
    if (id == AR_WAVE && a->flags & AR_F_STAY) raw = ch_snap(ar_scale_of((unsigned)ctx, a->flags), raw + 56) - 56;
    int note = raw - 16;                                /* 64 = C3, MIDI's 48 */
    int8_t iv[AR_IV];
    unsigned n = track_chord(p, (unsigned)ctx, t, note, iv);
    if (!n) iv[n++] = 0;
    ch_played.n = 0;
    for (unsigned k = 0; k < n; k++) if (note + iv[k] >= 0 && note + iv[k] < 128) ch_toggle(&ch_played, (unsigned)(note + iv[k]));
    ArRun *r = &ar_run[t];
    if (ar_live >> t & 1 && a->flags & AR_F_LATCH && r->playing && r->live && r->up && r->note == raw) {
        r->cancel = 1;
        return -1;
    }
    return raw;
}
