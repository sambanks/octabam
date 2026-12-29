/* AMP SETUP on an audio track (FUNC + AMP): a list where stock has its picture, UP / DOWN, as MIDI NOTE SETUP's.
 *
 *   AMP      stock's page
 *   CHORD    a WAVE, CX OSC or OCTA-303 track's chord, and whether the track plays in the Part's scale (CHORDS FACTORY's row)
 *   ARP      its arpeggiator: B LTCH, C MODE, D SPD, E RNGE, F NLEN, ARP SETUP's places on a MIDI track
 *   SCALE    on a FLEX or STATIC track, instead of the two: whether it plays in the scale
 *
 * The settings are the track's in the Part the pages edit (ar_set). */
#include "ot_stock.h"
#include "arp.h"
#include "../chords/chords.h"

enum {
    AUDIO_TRACK = 0x80000000u,  /* byte: the audio track shown */
    MASTER      = 0x80000034u,  /* byte: track 8 is the master */
    AMP_WIN     = 0x400bb97cu,  /* long: AMP SETUP's window, 0 closed */
    AMP_DRAW    = 0x40036794u,  /* (): its draw (ar_amp_draw_hook, hooks.s) */
    LANE        = 0x80000810u,  /* + 72 * track: the live lane, its PLAYBACK bytes first ... */
    LANE_WORDS  = 0x80000a50u,  /* ... + 64 * track: and its words, byte << 8 */
    CS1_PART    = 0x100a4eceu,  /* the battery-backed copy of the UI bank's first Part */
    PB_FLEX     = 0x30,         /* a Part's FLEX PLAYBACK bytes, + 30 * track */
    CHRD        = 2,            /* WAVE's CHRD there (TRCK: the track's chord) */
};
enum { K_AMP, K_CHORD, K_ARP, K_SCALE, K_NONE };

extern const uint8_t ar_layer[], ar_ud_layer[];     /* hooks.s: the ARP row's knobs and their pushes; UP / DOWN */
int32_t ar_ctx_ui(void);                            /* hooks.s, all: STORE's context, SCALES' settings */
int32_t ar_part_scale(unsigned ctx);
uint32_t ar_mask_c(unsigned id);
int wc_fmt_chrd(char *out, unsigned v);
uint8_t *ar_slots_edit(void);
/* CHORDS FACTORY's rows (its adapter.c) */
void ch_host_row(void (*draw)(void), unsigned kind);
void ch_row_name(unsigned kind, char *out);
void ch_row_draw(uint32_t s, unsigned kind);
void ch_cell(uint32_t s, unsigned k, const char *label, const char *v);
void ch_chord_label(char *out);
int ch_sc_detents(unsigned enc, int delta);

DATA uint8_t ar_row = K_AMP;                        /* the row chosen, kept from one opening to the next */
DATA uint8_t ar_shown = K_AMP;                      /* the row whose knobs are ours */
DATA uint8_t ar_pushed = 0;                         /* ar_ud_layer pushed: AMP SETUP open on an audio track */
DATA uint8_t ar_win_t = 0;                          /* the track shown, */
DATA int16_t ar_win_ctx = -1;                       /* its Part and */
DATA uint8_t ar_win_n = 0;                          /* its rows, as drawn */
char ar_text[16];

static const char *const names[] = { "AMP", "CHORD", "ARP", "SCALE" };
static const char *const modes[AR_MODES] = { "OFF", "UP", "DOWN", "CYCL", "RND" };
static const char *const speeds[AR_SPEEDS] = { "1/64", "1/32", "1/16", "1/8", "1/4", "1/2", "1/1" };

static char *put_u(char *p, unsigned v) {
    if (v >= 10) *p++ = (char)('0' + v / 10);
    *p++ = (char)('0' + v % 10);
    *p = 0;
    return p;
}

static int clampi(int v, int lo, int hi) {
    return v < lo ? lo : v > hi ? hi : v;
}

static unsigned track(void) {
    return U8(AUDIO_TRACK) & 7;
}

static ArPart *part_ui(void) {
    int32_t c = ar_ctx_ui();
    return c < 0 || c >= AR_CTX ? 0 : &ar_set[c];
}

/* The UI Part's bytes in memory. */
static uint32_t part_at(void) {
    return U32(BANK_PTR) + PART_OFF + (U8(UI_PART) & 3) * PART_STRIDE;
}

/* ---- CHORDS FACTORY's calls (its hooks.s AR_CALL) ---- */

/* The machine on audio track t of the Part the pages edit, 0 none. */
unsigned ar_machine(unsigned t) {
    return ar_machine_at(ar_ctx_ui(), t & 7);
}

/* A track's shape, voice and flags, 0 without a Part. */
uint8_t *ar_ch_track(unsigned midi, unsigned t) {
    ArPart *p = part_ui();
    return !p ? 0 : midi ? &p->m[t & 7].shape : &p->a[t & 7].shape;
}

void ar_set_done(void) {
    ar_dirty = 1;
    ar_changed();
    U32(PROJECT_EDITED) = 1;
}

void ar_follow_put(unsigned on) {
    ArPart *p = part_ui();
    if (!p) return;
    uint8_t *f = &p->a[track()].flags;
    *f = (uint8_t)(on ? *f & ~AR_F_OFF : *f | AR_F_OFF);
    ar_set_done();
}

/* A WAVE track whose SRC page has a chord of its own (an older project's): 1, and the chord's name. */
unsigned ar_src_chord(unsigned t, char *out) {
    if (ar_machine(t) != AR_WAVE) return 0;
    unsigned v = U8(part_at() + PB_FLEX + 30 * t + CHRD);
    if (v >= TRCK) return 0;
    out[wc_fmt_chrd(out, v)] = 0;
    return 1;
}

/* Its CHRD on TRCK, in the Part and where the voice reads it. */
void ar_src_track(unsigned t) {
    if (ar_machine(t) != AR_WAVE) return;
    U8(part_at() + PB_FLEX + 30 * t + CHRD) = TRCK;
    U8(CS1_PART + (U8(UI_PART) & 3) * PART_STRIDE + PB_FLEX + 30 * t + CHRD) = TRCK;
    if (ar_context(t) != ar_ctx_ui()) return;
    U8(LANE + 72 * t + CHRD) = TRCK;
    U16(LANE_WORDS + 64 * t + 2 * CHRD) = TRCK << 8;
}

const uint8_t *ar_slots_ui(void) {
    int32_t c = ar_ctx_ui();
    return c < 0 || c >= AR_CTX ? 0 : ar_slots((unsigned)c);
}

/* ---- SCALES' calls ---- */

/* 1: the audio track shown does not follow the scale. */
unsigned ar_ui_off(void) {
    const ArPart *p = part_ui();
    return p && p->a[track()].flags & AR_F_OFF;
}

/* The CHROMATIC keys' lights on audio track t (scales.s kl_source): the scale's pitch classes << 8 | the pitch class trig
 * key 1 plays << 4 | the tonic; -1 stock's keyboard; -2 the Part scale's, key 1 its tonic. WAVE's keys play up from its
 * TUNE less an octave. A track that does not follow it: the white keys and C, wherever key 1 is. */
int32_t ar_key_lights(unsigned t) {
    const ArPart *p = part_ui();
    if (!p) return -2;
    unsigned id = ar_machine(t), off = p->a[t].flags & AR_F_OFF;
    if (id != AR_WAVE && !off) return -2;
    int32_t v = ar_part_scale((unsigned)ar_ctx_ui());
    unsigned key1 = id == AR_WAVE ? U8(part_at() + PB_FLEX + 30 * t) + 8u : v < 0 ? 0 : (unsigned)v & 15;
    if (off) return (int32_t)(0xab5u << 8 | (key1 % 12) << 4);
    uint32_t m = v < 0 ? 0 : ar_mask_c((unsigned)v >> 4) << (v & 15);
    return m ? (int32_t)(((m | m >> 12) & 0xfff) << 8 | (key1 % 12) << 4 | (v & 15)) : -1;
}

/* ---- the list ---- */

/* Row r of the track shown. */
static unsigned kind_at(unsigned r) {
    unsigned t = track(), type = U8(part_at() + 0x22 + t);
    if (!r) return K_AMP;
    if (!part_ui() || type > 1 || (t == 7 && U8(MASTER))) return K_NONE;
    if (ar_machine(t)) return r == 1 ? K_CHORD : r == 2 ? K_ARP : K_NONE;
    return r == 1 ? K_SCALE : K_NONE;
}

static unsigned row_of(unsigned kind) {
    for (unsigned r = 0, k; (k = kind_at(r)) != K_NONE; r++) if (k == kind) return r;
    return 0;
}

static void draw(void) {
    FN(AMP_DRAW, void)();
}

static void knobs(unsigned kind) {
    if (ar_shown == K_ARP) FN(LPOP, const void *)(ar_layer);
    ar_shown = (uint8_t)kind;
    ch_host_row(draw, kind == K_CHORD ? CH_ROW_CHORD : kind == K_SCALE ? CH_ROW_FOLLOW : CH_ROW_NONE);
    if (kind == K_ARP) FN(LPUSH, const void *)(ar_layer);
}

/* hooks.s: AMP SETUP opened (before its first draw), and closed. */
void ar_amp_opened(void) {
    if (U32(MIDI_MODE) || U32(BANK_PTR) < 0x40000000u) return;
    if (!ar_pushed) FN(LPUSH, const void *)(ar_ud_layer);
    ar_pushed = 1;
    ar_shown = K_AMP;
    knobs(kind_at(row_of(ar_row)));
}

void ar_amp_closed(void) {
    if (!ar_pushed) return;
    knobs(K_AMP);
    ar_pushed = 0;
    FN(LPOP, const void *)(ar_ud_layer);
}

static void arp_draw(uint32_t s, const ArSet *a) {
    char *p = ar_text;
    if (a->tran) *p = a->tran < 0 ? '-' : '+';
    put_u(p + !!a->tran, (unsigned)(a->tran < 0 ? -a->tran : a->tran));
    ch_cell(s, 0, "TRAN", p);
    ch_cell(s, 1, "LTCH", a->flags & AR_F_LATCH ? "ON" : "OFF");
    ch_cell(s, 2, "MODE", modes[a->mode]);
    ch_cell(s, 3, "SPD", speeds[a->range ? a->speed : 2]);
    put_u(p, a->range ? a->range : 1);
    ch_cell(s, 4, "RNGE", p);
    put_u(p, a->nlen ? a->nlen : 8);
    ch_cell(s, 5, "NLEN", p);
    ch_chord_label(p);
    FN(TEXT, uint32_t, uint32_t, int, int, int, const char *)(FONT, s, 5, 7, -1, p);
}

/* After stock's draw: the list over its picture (x 4..50), and the row's cells over its own. */
void ar_amp_draw(void) {
    if (!ar_pushed || !U32(AMP_WIN)) return;
    uint32_t s = U32(AMP_WIN) + 36;
    unsigned at = row_of(ar_row), n = 0, t = track();
    FN(FILL, uint32_t, int, int, int, int, int)(s, 4, 3, 50, 53, 0);
    for (unsigned k; (k = kind_at(n)) != K_NONE; n++) {
        int y = 48 - 7 * (int)n;
        FN(TEXT, uint32_t, uint32_t, int, int, int, const char *)(FONT, s, 5, y, -1, names[k]);
        if (n == at) FN(FILL, uint32_t, int, int, int, int, int)(s, 4, y - 1, 50, y + 5, -1);
    }
    ar_win_t = (uint8_t)t;
    ar_win_ctx = (int16_t)ar_ctx_ui();
    ar_win_n = (uint8_t)(n + 4 * row_of(K_ARP));
    unsigned kind = kind_at(at);
    if (kind == K_ARP) arp_draw(s, &part_ui()->a[t]);
    else if (kind != K_AMP) ch_row_draw(s, kind == K_CHORD ? CH_ROW_CHORD : CH_ROW_FOLLOW);
    U32(SCRDIRTY) = 1;
}

void ar_page_ud(unsigned key) {
    if (!U32(AMP_WIN)) { ar_amp_closed(); return; }
    unsigned r = row_of(ar_row);
    if (key == 0x33) {
        if (!r) return;
        r--;
    } else if (kind_at(++r) == K_NONE) return;
    ar_row = (uint8_t)kind_at(r);
    knobs(ar_row);
    draw();
}

void ar_page_enc(unsigned index, int delta) {
    if (!U32(AMP_WIN)) { ar_amp_closed(); return; }
    int by = ch_sc_detents(index, delta);
    ArPart *p = part_ui();
    if (!p || !by) return;
    ArSet *a = &p->a[track()];
    ar_defaults(a);
    switch (index) {
    case 0: a->tran = (int8_t)clampi(a->tran + by, -AR_TRAN, AR_TRAN); break;
    case 1: a->flags = (uint8_t)(by > 0 ? a->flags | AR_F_LATCH : a->flags & ~AR_F_LATCH); break;
    case 2: a->mode = (uint8_t)clampi(a->mode + by, 0, AR_MODES - 1); break;
    case 3: a->speed = (uint8_t)clampi(a->speed + by, 0, AR_SPEEDS - 1); break;
    case 4: a->range = (uint8_t)clampi(a->range + by, 1, AR_RANGE); break;
    default: a->nlen = (uint8_t)clampi(a->nlen + by, 1, AR_NLEN); break;
    }
    ar_set_done();
    draw();
}

void ar_page_push(void) {}

/* PAGES' calls: no page of its own; each display tick, the list follows the track. */
unsigned ar_page_shown(void) { return 0; }
void ar_page_open(void) {}
void ar_page_close(void) {}
void ar_page_tick(void) {
    if (!ar_pushed) return;
    if (!U32(AMP_WIN) || U32(MIDI_MODE)) { ar_amp_closed(); return; }
    unsigned n = 0, kind = kind_at(row_of(ar_row));
    while (kind_at(n) != K_NONE) n++;
    if (kind != ar_shown) knobs(kind);
    else if (track() == ar_win_t && ar_ctx_ui() == ar_win_ctx && n + 4 * row_of(K_ARP) == ar_win_n) return;
    draw();
}
