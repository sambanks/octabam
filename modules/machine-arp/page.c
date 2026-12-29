/* NOTE SETUP on a machine track (SRC again on WAVE, CX OSC and OCTA-303, through PAGES): MIDI NOTE SETUP's list and
 * knobs, and ARP under them. UP / DOWN choose the row, the six knobs edit it as they turn.
 *
 *   TRACK    A CHAN, the track's MIDI channel (PROJECT > MIDI > CHANNELS' TRIG CH)
 *   SCALE    A KEY, B SCAL (push: the chooser)
 *   CHORD n  CHORDS FACTORY's slot editor (ch_host_row), shared with the MIDI tracks
 *   VOICES   its voices
 *   ARP      A CHRD, C MODE, D SPD, E RNGE, F NLEN: ARP SETUP's places
 *
 * The scale and the arp are the track's in the Part the pages edit (ar_set). */
#include "ot_stock.h"
#include "arp.h"

enum {
    AUDIO_TRACK = 0x80000000u,  /* byte: the audio track shown */
    TRIG_CH     = 0x8000003fu,  /* + t: audio track t's MIDI channel, 0..15, -1 off; CHANNELS writes it ... */
    TRIG_CH_CS1 = 0x100b149fu,  /* ... and its battery-backed copy (0x400679d4) */
    CH_MASKS    = 0x40001854u,  /* (): which tracks each MIDI channel plays, from TRIG_CH */
    TEXTC       = 0x40013904u,  /* (font, surface, x, y, align, inverse, widest, format, ...): stock's cell text */
    DOTS_V      = 0x40011b94u,  /* (surface, x, y1, y2, mode): NOTE SETUP's lines (0x40036548) ... */
    DOTS_H      = 0x40011a58u,  /* ... (surface, x1, y, x2) ... */
    DOTS_C      = 0x40012004u,  /* ... (surface, x, y1, x, y2, mode) */
};
/* Stock NOTE SETUP's window (0x400bc6bc): its size, and its class, which stays under the scale chooser. */
enum { PAGE_W = 0x73, PAGE_H = 0x40, PAGE_CLASS = 1 };
enum { R_TRACK, R_SCALE, R_CHORD, R_VOICES, R_ARP, R_N };
enum { K_NONE, K_WAVE, K_CX, K_303 };

extern ArSet ar_set[AR_CTX][AR_TRACKS];
extern uint8_t ar_dirty;
extern const uint8_t ar_layer[];                    /* hooks.s: UP / DOWN, the knobs and their pushes */
int32_t ar_ctx_ui(void);                            /* hooks.s, all: STORE's context, SCALES' settings */
int32_t ar_part_scale(unsigned ctx);
uint32_t ar_mask_c(unsigned id);
void ar_short(unsigned id, char *out);
int ar_detents(unsigned enc, int delta);
unsigned ar_scale_step(unsigned id, int by);
void ar_scale_pick(unsigned id);
void ch_host_row(void (*draw)(void), unsigned row);
void ch_host_label(char *out);
void ch_host_draw(uint32_t s, unsigned row, char *out);
int wc_fmt_chrd(char *out, unsigned v);

DATA uint32_t ar_win = 0;
DATA uint8_t ar_pushed = 0, ar_opening = 0;
DATA uint8_t ar_row = 0;                            /* the row chosen, kept from one opening to the next */
DATA uint8_t ar_win_t = 0, ar_win_chan = 0;         /* the track shown; its channel as drawn */
DATA int16_t ar_win_ctx = -1;
char ar_text[16];

static const char *const rows[R_N] = { "TRACK", "SCALE", "", "VOICES", "ARP" };
static const char *const kinds[] = { "", "WAVE", "CX OSC", "OCTA-303" };
static const char *const notes[12] = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" };
static const char *const modes[AR_MODES] = { "OFF", "UP", "DOWN", "CYCL", "RND" };
static const char *const speeds[AR_SPEEDS] = { "1/64", "1/32", "1/16", "1/8", "1/4", "1/2", "1/1" };
static const char *const labels[R_N][6] = {
    { "CHAN", "", "", "", "", "" }, { "KEY", "SCAL", "", "", "", "" }, { 0 }, { 0 },
    { "CHRD", "", "MODE", "SPD", "RNGE", "NLEN" },
};

static char *put_s(char *p, const char *s) {
    while (*s) *p++ = *s++;
    return p;
}

static char *put_u(char *p, unsigned v) {
    if (v >= 10) *p++ = (char)('0' + v / 10);
    *p++ = (char)('0' + v % 10);
    return p;
}

static int clampi(int v, int lo, int hi) {
    return v < lo ? lo : v > hi ? hi : v;
}

static void fill(uint32_t s, int x1, int y1, int x2, int y2, int mode) {
    FN(FILL, uint32_t, int, int, int, int, int)(s, x1, y1, x2, y2, mode);
}

static void text(uint32_t s, int x, int y, const char *t) {
    FN(TEXT, uint32_t, uint32_t, int, int, int, const char *)(FONT, s, x, y, -1, t);
}

static void cell(uint32_t s, int x, int y, const char *t) {
    FN(TEXTC, uint32_t, uint32_t, int, int, int, int, const char *, const char *, const char *)
        (FONT, s, x, y, 1, 0, "XXXX", "%s", t);
}

static unsigned track(void) {
    return U8(AUDIO_TRACK) & 7;
}

/* The machine on track t of the Part the pages edit: a FLEX track with one of the three signatures. */
static unsigned kind_of(unsigned t) {
    uint32_t b = U32(BANK_PTR);
    if (b < 0x40000000u || U32(MIDI_MODE)) return K_NONE;
    uint32_t part = b + PART_OFF + (U8(UI_PART) & 3) * PART_STRIDE, sig = part + 0x3c + 30 * t;
    if (U8(part + 0x22 + t) != 1 || U8(sig + 2) != 1) return K_NONE;
    unsigned id = (unsigned)U8(sig) << 8 | U8(sig + 1);
    return id == 0x5756 ? K_WAVE : id == 0x4358 ? K_CX : id == 0x5442 ? K_303 : K_NONE;
}

static ArSet *set_ui(unsigned t) {
    int32_t c = ar_ctx_ui();
    return c < 0 || c >= AR_CTX ? 0 : &ar_set[c][t];
}

/* The scale of a track, ID << 4 | tonic, < 0 OFF; and whether it is the Part's. */
static int32_t scale_ui(const ArSet *a, unsigned kind, unsigned *follows) {
    unsigned key = a->key;
    *follows = key == AR_K_PART || (key == AR_K_DEF && kind == K_WAVE);
    if (*follows) return ar_part_scale((unsigned)ar_ctx_ui());
    return key < AR_K_OWN ? -1 : (int32_t)((unsigned)a->scale << 4 | (key - AR_K_OWN));
}

/* CHORDS' DEGR on a machine track (chords/hooks.s ch_ascale): its scale, the pitch classes over the tonic << 4 | the
 * tonic, or -1. */
int32_t ar_page_scale(void) {
    unsigned t = track(), follows;
    const ArSet *a = set_ui(t);
    if (!a) return -1;
    int32_t v = scale_ui(a, kind_of(t), &follows);
    uint32_t m = v < 0 ? 0 : ar_mask_c((unsigned)v >> 4);
    return m ? (int32_t)(m << 4 | (v & 15)) : -1;
}

/* The CHROMATIC keys' lights on audio track t (scales.s kl_source): the scale's pitch classes << 8 | the pitch class trig
 * key 1 plays << 4 | the tonic; -1 stock's keyboard; -2 the Part scale's, as on a track without a KEY. WAVE's keys play
 * up from its TUNE less an octave; the others' from the Part scale's tonic, C while that is OFF. */
int32_t ar_key_lights(unsigned t) {
    unsigned kind = kind_of(t), follows;
    const ArSet *a = set_ui(t);
    if (!a || !kind || (a->key == AR_K_DEF && kind != K_WAVE)) return -2;
    int32_t v = scale_ui(a, kind, &follows);
    uint32_t m = v < 0 ? 0 : ar_mask_c((unsigned)v >> 4) << (v & 15);
    if (!m) return -1;
    unsigned key1;
    if (kind == K_WAVE) key1 = U8(U32(BANK_PTR) + PART_OFF + (U8(UI_PART) & 3) * PART_STRIDE + 0x30 + 30 * t) + 8u;
    else {
        int32_t part = ar_part_scale((unsigned)ar_ctx_ui());
        key1 = part < 0 ? 0 : (unsigned)part & 15;
    }
    return (int32_t)(((m | m >> 12) & 0xfff) << 8 | (key1 % 12) << 4 | (v & 15));
}

static void put_scale(char *p, int32_t v) {
    if (v < 0) put_s(p, "--")[0] = 0;
    else ar_short((unsigned)v >> 4, p);
}

static void page_draw(void) {
    if (!ar_win) return;
    uint32_t s = ar_win + 36;
    unsigned t = track(), kind = kind_of(t), follows = 0;
    const ArSet *a = set_ui(t);
    if (!a || !kind) return;
    ar_win_t = (uint8_t)t;
    ar_win_ctx = (int16_t)ar_ctx_ui();
    ar_win_chan = U8(TRIG_CH + t);
    /* NOTE SETUP's frame: the list, a line, two rows of three cells */
    fill(s, 3, 3, 0x6e, 0x35, 0);
    FN(DOTS_V, uint32_t, int, int, int, int)(s, 0x34, 2, 0x36, 1);
    FN(DOTS_H, uint32_t, int, int, int)(s, 0x34, 0x1c, (int)U32(s) - 4);
    FN(DOTS_C, uint32_t, int, int, int, int, int)(s, 0x48, 2, 0x48, 0x36, 1);
    FN(DOTS_C, uint32_t, int, int, int, int, int)(s, 0x5c, 2, 0x5c, 0x36, 1);
    unsigned row = ar_row;
    if (row == R_CHORD || row == R_VOICES) ch_host_draw(s, row - R_CHORD + 1, ar_text);
    else ch_host_label(ar_text);
    for (unsigned r = 0; r < R_N; r++) {
        int y = 48 - 7 * (int)r;
        text(s, 5, y, r == R_CHORD ? ar_text : rows[r]);
        if (r == row) fill(s, 4, y - 1, 50, y + 5, -1);
    }
    char v[12], *p = ar_text;
    if (row == R_TRACK) p = put_s(p, kinds[kind]);
    else if (row == R_SCALE) {
        int32_t part = ar_part_scale((unsigned)ar_ctx_ui());
        p = put_s(p, "PART: ");
        if (part < 0) p = put_s(p, "OFF");
        else {
            p = put_s(p, notes[part & 15]);
            *p++ = ' ';
            put_scale(p, part);
            while (*p) p++;
        }
    } else if (row == R_ARP && kind == K_WAVE) p = put_s(p, "CHORD: SRC");
    *p = 0;
    if (row != R_CHORD && row != R_VOICES) {
        text(s, 5, 11, ar_text);
        for (unsigned k = 0; k < 6; k++) {
            int x = 62 + 20 * (int)(k % 3), y = k < 3 ? 48 : 21;
            p = v;
            if (row == R_TRACK && k == 0) {
                if (ar_win_chan > 15) p = put_s(p, "OFF");
                else p = put_u(p, ar_win_chan + 1u);
            } else if (row == R_SCALE && k < 2) {
                int32_t sc = scale_ui(a, kind, &follows);
                if (k == 1) {
                    put_scale(p, sc);
                    while (*p) p++;
                } else p = put_s(p, follows ? "PART" : sc < 0 ? "OFF" : notes[sc & 15]);
            } else if (row == R_ARP) switch (k) {
                case 0:
                    if (kind == K_WAVE) p = put_s(p, "--");
                    else p += wc_fmt_chrd(p, a->shape);
                    break;
                case 2: p = put_s(p, modes[a->mode]); break;
                case 3: p = put_s(p, speeds[a->range ? a->speed : 2]); break;
                case 4: p = put_u(p, a->range ? a->range : 1); break;
                case 5: p = put_u(p, a->nlen ? a->nlen : 8); break;
                default: break;
            }
            *p = 0;
            cell(s, x, y, labels[row][k]);
            cell(s, x, y - 11, v);
        }
    }
    U32(SCRDIRTY) = 1;
}

/* A setting written: on the next START, and in arp.work with the bank. */
static void set_put(ArSet *a, ArSet v) {
    ar_sane(&v);
    *a = v;
    ar_dirty = 1;
    ar_changed();
    U32(PROJECT_EDITED) = 1;
    page_draw();
}

static void scale_enc(ArSet *a, unsigned kind, unsigned index, int by) {
    unsigned follows, id = 0;
    int32_t v = scale_ui(a, kind, &follows);
    int tonic = v < 0 ? -1 : (int)(v & 15);
    if (v >= 0) id = (unsigned)v >> 4;
    ArSet n = *a;
    if (index == 0) {                                   /* OFF, C .. B, the scale kept */
        tonic = clampi(tonic + by, -1, 11);
        if (!id) id = a->scale ? a->scale : 1;
    } else {                                            /* the next scale, the tonic kept (C from OFF) */
        id = ar_scale_step(id, by);
        if (tonic < 0) tonic = 0;
    }
    n.key = (uint8_t)(tonic < 0 ? AR_K_OFF : AR_K_OWN + tonic);
    n.scale = (uint8_t)id;
    set_put(a, n);
}

/* The chooser's answer: a scale of the track's own (the tonic kept), 0 the Part's. */
void ar_scale_picked(unsigned id) {
    unsigned t = track(), follows, kind = kind_of(t);
    ArSet *a = set_ui(t);
    if (!a || !kind) return;
    int32_t v = scale_ui(a, kind, &follows);
    ArSet n = *a;
    if (id) {
        n.key = (uint8_t)(AR_K_OWN + (v < 0 ? 0 : v & 15));
        n.scale = (uint8_t)id;
    } else n.key = AR_K_PART;
    set_put(a, n);
}

static void arp_enc(ArSet *a, unsigned kind, unsigned index, int by) {
    ArSet n = *a;
    ar_sane(&n);
    switch (index) {
    case 0:
        if (kind == K_WAVE) return;                     /* its CHRD, on the SRC page */
        n.shape = (uint8_t)clampi(n.shape + by, 0, AR_SHAPES - 1);
        break;
    case 2: n.mode = (uint8_t)clampi(n.mode + by, 0, AR_MODES - 1); break;
    case 3: n.speed = (uint8_t)clampi(n.speed + by, 0, AR_SPEEDS - 1); break;
    case 4: n.range = (uint8_t)clampi(n.range + by, 1, AR_RANGE); break;
    case 5: n.nlen = (uint8_t)clampi(n.nlen + by, 1, AR_NLEN); break;
    default: return;
    }
    set_put(a, n);
}

static void track_enc(unsigned t, unsigned index, int by) {
    if (index) return;
    int c = clampi((int8_t)U8(TRIG_CH + t) + by, -1, 15);
    U8(TRIG_CH + t) = (uint8_t)c;
    U8(TRIG_CH_CS1 + t) = (uint8_t)c;
    FN(CH_MASKS, void)();
    U32(PROJECT_EDITED) = 1;
    page_draw();
}

void ar_page_enc(unsigned index, int delta) {
    if (!ar_win) return;
    unsigned t = track(), kind = kind_of(t);
    ArSet *a = set_ui(t);
    int by = ar_detents(index, delta);
    if (!a || !kind || !by) return;
    if (ar_row == R_TRACK) track_enc(t, index, by);
    else if (ar_row == R_SCALE && index < 2) scale_enc(a, kind, index, by);
    else if (ar_row == R_ARP) arp_enc(a, kind, index, by);
}

/* An encoder pushed: B on the SCALE row, the chooser. */
void ar_page_push(unsigned code) {
    unsigned t = track(), follows, kind = kind_of(t);
    const ArSet *a = set_ui(t);
    if (!ar_win || ar_row != R_SCALE || code != 0x39 || !a || !kind) return;
    int32_t v = scale_ui(a, kind, &follows);
    ar_scale_pick(follows || v < 0 ? 0 : (unsigned)v >> 4);
}

static void row_on(void) {
    ch_host_row(page_draw, ar_row == R_CHORD ? 1 : ar_row == R_VOICES ? 2 : 0);
}

void ar_page_ud(unsigned key) {
    if (!ar_win) return;
    unsigned r = ar_row;
    if (key == 0x33) {
        if (!r) return;
        r--;
    } else {
        if (r + 1 >= R_N) return;
        r++;
    }
    ar_row = (uint8_t)r;
    row_on();
    page_draw();
}

/* PAGES' calls. */
void ar_win_closed(void) {
    if (ar_opening) return;                             /* the window before's */
    ar_win = 0;
    if (!ar_pushed) return;
    ch_host_row(0, 0);
    ar_pushed = 0;
    FN(LPOP, const void *)(ar_layer);
}

unsigned ar_page_shown(void) {
    return ar_win != 0;
}

void ar_page_close(void) {
    if (ar_win) FN(WDESTROY, uint32_t *)(&ar_win);
    ar_win_closed();
}

void ar_page_open(void) {
    if (ar_win || !kind_of(track()) || !set_ui(track())) return;
    ar_opening = 1;
    ar_win = FN(WCREATE, int, int, int, int, int, void (*)(void))(PAGE_W, PAGE_H, 0, 0, PAGE_CLASS, ar_win_closed);
    ar_opening = 0;
    if (!ar_win) return;
    FN(LPUSH, const void *)(ar_layer);
    ar_pushed = 1;
    FN(WTITLE, uint32_t, const char *, int)(ar_win, "NOTE SETUP", 0);
    row_on();
    page_draw();
}

void ar_page_tick(void) {
    if (!ar_win) return;
    unsigned t = track();
    if (U32(PAGE_SHOWN) || !kind_of(t) || U32(U32(SETUP_WIN) + 8)) ar_page_close();
    else if (t != ar_win_t || ar_ctx_ui() != ar_win_ctx || U8(TRIG_CH + t) != ar_win_chan) page_draw();
}
