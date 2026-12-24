/* LFO PHASE SMOOTH -- PHS and SMT for each LFO of each track, per Part: the
 * page, the engines' tables, and lfophs.work.
 *
 * The page: LFO pressed again on the LFO page (a PAGES client, audio and MIDI
 * mode) shows PHS1-3 over SMT1-3 in a window over the page's six knobs, so
 * the tempo, the track and the bottom bar stay stock's. A-C turn PHS, D-F
 * SMT, of the track and Part the pages edit. LFO again, or any other page,
 * closes it; so does a held trig or scene (stock's lock layer goes over a
 * window's: a turn there would lock SPD or DEP unseen).
 *
 *   PHS  0..127: the waveform is read PHS 128ths of a cycle ahead
 *        (engine.s, the waveform call).
 *   SMT  OFF, 1..127: the value glides to the waveform's instead of jumping;
 *        the glide's time constant is 2^(SMT/8) audio frames (2,756 a
 *        second): 93 ms at 64, twice as long every 8 more.
 *
 * The values: 96 bytes for each bank's four Parts (the context, bank x 4 +
 * Part, STORE's native Part access): 48 for the audio tracks, then 48 for
 * the MIDI tracks, each track's three LFOs' PHS, SMT. The display tick
 * copies each track's from the Part it plays (STORE's audio and MIDI engine
 * contexts) into engine.s's tables.
 *
 * Each context also has a saved copy, as each stock Part has: Part Save
 * copies the values into it (STORE's partsaved), Part Reload copies them
 * back (engine.s's hook in the stock reload, past its has-saved check), and
 * Part Clear sets both to 0 (STORE's partclear, then the save stock's clear
 * ends in). A Part copy keeps the values beside stock's clipboard, the undo
 * snapshot before a paste or a clear keeps them beside stock's undo buffer,
 * and the paste's store (a paste, or an undo) puts the matching ones in.
 *
 * Both are saved with the project in lfophs.work (a STORE client): at the
 * bank writer, before the project store and when LFO closes the page, when
 * they changed; lfophs.strd is its copy at the project store, copied back
 * at a reload. SAVE and RELOAD CUR BANK copy one bank's rows. As CHORDS
 * FACTORY's chords.work. */

#include <stdint.h>
#include "ot_stock.h"

enum {
    TEMPO_PLAYED = 0x8000181cu,   /* long: the tempo played, 24 x BPM */
    SCENE_HELD   = 0x460d169cu,   /* long: 0 none, 1 scene A, else B */
    FONT5        = 0x400ba84eu,   /* the bold font of the values */
    PAGE_LFO     = 1,             /* PAGE_SHOWN on the LFO page */
};

enum { TRACKS = 8, LFOS = 3, CTXS = 64, PART_B = 96, MIDI_B = 48, FILE_B = CTXS * PART_B,
       ENGINE = 48, MAX = 127 };

/* engine.s */
extern uint8_t  lps_phs[ENGINE], lps_sh[ENGINE];
extern uint16_t lps_m[ENGINE];
/* hooks.s: STORE's calls; a context is bank x 4 + Part, -1 none */
int32_t  lps_ctx_ui(void);
int32_t  lps_ctx_audio(unsigned track);
int32_t  lps_ctx_midi(unsigned track);
int32_t  lps_file_path(const char *format, char *out);
int32_t  lps_file_open(const char *path, const char *mode);
int32_t  lps_file_read(void *buffer, uint32_t length);
int32_t  lps_file_write(const void *buffer, uint32_t length);
void     lps_file_close(void);
uint32_t lps_file_crc(const void *buffer, uint32_t length);
void     lps_file_refuse(void);
extern const uint8_t lps_layer[];
extern char    lps_path[260], lps_path2[260];
extern uint8_t lps_stage[2 * FILE_B];  /* hooks.s, in the image: the file's bytes as read or written */

DATA uint8_t lps_tab[CTXS][PART_B] = { { 0 } };
DATA uint8_t lps_sav[CTXS][PART_B] = { { 0 } };   /* the saved Parts' */
DATA uint8_t lps_dirty, lps_nowrite, lps_backup;

/* SMT's glide: entry j - 1 for a time constant of 2^(j/8) engine passes, the
 * part 1 - e^(-1 / 2^(j/8)) of the way a pass as m / 2^(14 + sh) (engine.s
 * GLIDE; m in 32768..65535 where sh > 0). verify_lfo_phase_smooth_unit
 * computes it again. */
typedef struct { uint16_t m; uint8_t sh; } Glide;
static const Glide GLIDE[MAX] = {
    {39340, 2}, {37269, 2}, {35225, 2}, {33222, 2}, {62538, 3}, {58749, 3}, {55090, 3}, {51573, 3},
    {48204, 3}, {44990, 3}, {41933, 3}, {39035, 3}, {36294, 3}, {33709, 3}, {62554, 4}, {57986, 4},
    {53706, 4}, {49702, 4}, {45963, 4}, {42476, 4}, {39229, 4}, {36210, 4}, {33405, 4}, {61605, 5},
    {56780, 5}, {52312, 5}, {48176, 5}, {44352, 5}, {40818, 5}, {37555, 5}, {34543, 5}, {63530, 6},
    {58407, 6}, {53686, 6}, {49337, 6}, {45332, 6}, {41645, 6}, {38253, 6}, {35132, 6}, {64523, 7},
    {59244, 7}, {54391, 7}, {49931, 7}, {45833, 7}, {42067, 7}, {38608, 7}, {35431, 7}, {65027, 8},
    {59668, 8}, {54749, 8}, {50232, 8}, {46086, 8}, {42280, 8}, {38787, 8}, {35582, 8}, {65281, 9},
    {59882, 9}, {54928, 9}, {50383, 9}, {46213, 9}, {42387, 9}, {38878, 9}, {35658, 9}, {65408, 10},
    {59989, 10}, {55019, 10}, {50459, 10}, {46277, 10}, {42441, 10}, {38923, 10}, {35696, 10}, {65472, 11},
    {60043, 11}, {55064, 11}, {50497, 11}, {46309, 11}, {42468, 11}, {38945, 11}, {35715, 11}, {65504, 12},
    {60070, 12}, {55086, 12}, {50516, 12}, {46325, 12}, {42481, 12}, {38957, 12}, {35724, 12}, {65520, 13},
    {60083, 13}, {55098, 13}, {50526, 13}, {46333, 13}, {42488, 13}, {38962, 13}, {35729, 13}, {65528, 14},
    {60090, 14}, {55103, 14}, {50530, 14}, {46337, 14}, {42491, 14}, {38965, 14}, {35731, 14}, {65532, 15},
    {60093, 15}, {55106, 15}, {50533, 15}, {46339, 15}, {42493, 15}, {38967, 15}, {35733, 15}, {65534, 16},
    {60095, 16}, {55108, 16}, {50534, 16}, {46340, 16}, {42494, 16}, {38967, 16}, {35733, 16}, {32768, 16},
    {60096, 17}, {55108, 17}, {50535, 17}, {46340, 17}, {42494, 17}, {38968, 17}, {35733, 17},
};

/* 8 x log2(x), rounded, for x >= 1. */
static int lg8(uint32_t x) {
    /* 2^16 x 2^((i + 0.5) / 8): x at or past T[i] rounds up past i */
    static const uint32_t T[8] = { 68438, 74632, 81386, 88752, 96785, 105545, 115098, 125515 };
    int n = 16, f = 0;
    while (x >= 0x20000u) { x >>= 1; n++; }
    while (x < 0x10000u) { x <<= 1; n--; }
    while (f < 8 && x >= T[f]) f++;
    return 8 * n + f;
}

/* The MIDI engine passes 96 times a quarter note (1.6 x BPM a second), the
 * audio engine 2,756.25 times a second: on a MIDI track SMT's time constant
 * is 2^((SMT - off) / 8) passes, off = 8 x log2(2756.25 x 15 / tempo24). */
DATA uint32_t lps_tempo;
DATA int32_t  lps_off;

static int midi_off(void) {
    uint32_t t = U32(TEMPO_PLAYED);
    if (t != lps_tempo) {
        lps_tempo = t;
        lps_off = t ? lg8(41344u) - lg8(t) : 0;
    }
    return (int)lps_off;
}

static void engine_set(unsigned i, const uint8_t *v, int off) {
    unsigned smt = v[1];
    int j = (int)smt - off;
    lps_phs[i] = v[0] <= MAX ? v[0] : 0;
    if (!smt || smt > MAX || j <= 0) {
        lps_m[i] = 0;
        return;
    }
    if (j > MAX) j = MAX;
    lps_sh[i] = GLIDE[j - 1].sh;     /* a pass between the two writes: one step of the old m at the new sh */
    lps_m[i] = GLIDE[j - 1].m;
}

/* The tables the engines read, from the Part each track plays. */
static void engines(void) {
    int off = midi_off();
    for (unsigned t = 0; t < TRACKS; t++) {
        int32_t a = lps_ctx_audio(t), m = lps_ctx_midi(t);
        for (unsigned l = 0; l < LFOS; l++) {
            static const uint8_t zero[2];
            unsigned k = t * 6 + l * 2;
            engine_set(t * 3 + l, a >= 0 && a < CTXS ? &lps_tab[a][k] : zero, 0);
            engine_set(24 + t * 3 + l, m >= 0 && m < CTXS ? &lps_tab[m][MIDI_B + k] : zero, off);
        }
    }
}

/* ---- the page ---- */

/* The six knobs' cells of the LFO page: 58 x 57 from screen column 60, row 0
 * (y from the window's bottom). */
enum { W = 58, H = 56, DX = 25, DY = 4, CLASS = 6, CELL_W = 19, ROW_H = 28 };

DATA uint32_t lps_win;
DATA uint8_t  lps_pushed, lps_opening, lps_win_t, lps_win_midi;
DATA int8_t   lps_win_ctx;
DATA char     lps_text[8];

static int width(uint32_t font, const char *t) {
    return (int)FN(TWIDTH, uint32_t, int, const char *)(font, -1, t);
}

static void centred(uint32_t font, uint32_t s, int cx, int y, const char *t) {
    FN(TEXT, uint32_t, uint32_t, int, int, int, const char *)(font, s, cx - width(font, t) / 2, y, -1, t);
}

static void fill(uint32_t s, int x1, int y1, int x2, int y2, int mode) {
    FN(FILL, uint32_t, int, int, int, int, int)(s, x1, y1, x2, y2, mode);
}

static char *put_u(char *p, unsigned v) {
    char d[3];
    unsigned n = 0;
    do {
        d[n++] = (char)('0' + v % 10);
        v /= 10;
    } while (v && n < 3);
    while (n) *p++ = d[--n];
    return p;
}

/* The edited Part's six values of the window's track: PHS1-3, SMT1-3. */
static uint8_t *values(void) {
    if (lps_win_ctx < 0) return 0;
    return &lps_tab[(unsigned)lps_win_ctx][(lps_win_midi ? MIDI_B : 0) + lps_win_t * 6u];
}

static void draw(void) {
    if (!lps_win) return;
    uint32_t s = lps_win + 36;
    const uint8_t *v = values();
    fill(s, 0, 0, W - 1, H - 1, 0);
    for (unsigned k = 0; k < 6; k++) {
        unsigned l = k % 3, smt = k >= 3, value = v ? v[l * 2 + smt] : 0;
        int x = (int)l * CELL_W, cx = x + CELL_W / 2, top = smt ? ROW_H - 2 : H - 1;
        char *p = lps_text;
        *p++ = smt ? 'S' : 'P';
        *p++ = smt ? 'M' : 'H';
        *p++ = smt ? 'T' : 'S';
        *p++ = (char)('1' + l);
        *p = 0;
        centred(FONT, s, cx, top - 7, lps_text);
        p = lps_text;
        if (smt && !value) {
            *p++ = 'O';
            *p++ = 'F';
            *p++ = 'F';
        } else {
            p = put_u(p, value);
        }
        *p = 0;
        centred(FONT5, s, cx, top - 17, lps_text);
        /* the value as a bar under it, 15 pixels for 127 */
        fill(s, x + 2, top - 24, x + 2 + 14, top - 24, 1);
        fill(s, x + 2, top - 25, x + 2 + (int)value * 14 / MAX, top - 23, 1);
    }
    /* stock's dotted rules between the cells */
    for (int y = 0; y < H; y += 2) {
        fill(s, CELL_W - 1, y, CELL_W - 1, y, 1);
        fill(s, 2 * CELL_W, y, 2 * CELL_W, y, 1);
    }
    for (int x = 0; x < W; x += 2) fill(s, x, ROW_H - 1, x, ROW_H - 1, 1);
    U32(SCRDIRTY) = 1;
}

static void follow(void) {
    lps_win_t = U8(UI_TRACK) & 7;
    lps_win_midi = U32(MIDI_MODE) != 0;
    int32_t c = lps_ctx_ui();
    lps_win_ctx = (int8_t)(c >= 0 && c < CTXS ? c : -1);
}

void lps_win_closed(void) {
    if (lps_opening) return;
    lps_win = 0;
    if (lps_pushed) {
        lps_pushed = 0;
        FN(LPOP, const void *)(lps_layer);
    }
}

static void page_close(void) {
    if (lps_win) FN(WDESTROY, uint32_t *)(&lps_win);
    lps_win_closed();
}

/* The page may stand: the LFO page shown, no setup window, no trig or scene held. */
static unsigned here(void) {
    return U32(PAGE_SHOWN) == PAGE_LFO && !U32(U32(SETUP_WIN) + 8) && !U16(TRIG_HELD) && !U32(SCENE_HELD);
}

/* PAGES' calls. */
unsigned lps_page_shown(void) {
    return lps_win != 0;
}

static void save(void);

/* PAGES' close, at a page key: the window's edits are written at once
 * (stock keeps no room in battery RAM for a copy). */
void lps_page_close(void) {
    page_close();
    save();
}

void lps_page_open(void) {
    if (lps_win || !here()) return;
    follow();
    lps_opening = 1;
    lps_win = FN(WCREATE, int, int, int, int, int, void (*)(void))(W, H, DX, DY, CLASS, lps_win_closed);
    lps_opening = 0;
    if (!lps_win) return;
    FN(LPUSH, const void *)(lps_layer);
    lps_pushed = 1;
    draw();
}

/* The display loop's tick: the engines' tables; the window follows the
 * track, the Part and the mode, and closes off its page. */
void lps_page_tick(void) {
    engines();
    if (!lps_win) return;
    if (!here()) {
        page_close();
        return;
    }
    unsigned t = lps_win_t, midi = lps_win_midi;
    int c = lps_win_ctx;
    follow();
    if (t != lps_win_t || midi != lps_win_midi || c != lps_win_ctx) draw();
}

/* An encoder turned: A-C PHS1-3, D-F SMT1-3, 0..127. */
void lps_page_enc(unsigned index, int delta) {
    if (!lps_win) { lps_win_closed(); return; }
    follow();
    uint8_t *v = values();
    if (!v || index > 5) return;
    uint8_t *at = &v[(index % 3) * 2 + (index >= 3)];
    int now = *at + delta;
    now = now < 0 ? 0 : now > MAX ? MAX : now;
    if (now == *at) return;
    *at = (uint8_t)now;
    lps_dirty = 1;
    U32(PROJECT_EDITED) = 1;
    engines();
    draw();
}

/* An encoder pushed: nothing (stock's would act on the page under the window). */
void lps_page_push(unsigned code, unsigned event) {
    (void)code;
    (void)event;
    if (!lps_win) lps_win_closed();
}

/* ---- lfophs.work, through STORE (docs/specs/STORE.md), client 16 ----
 * 'LFPS', version 2, payload length 2 x FILE_B, CRC-32; then lps_tab, then
 * lps_sav. Version 1 (lps_tab alone) loads with each saved copy the same
 * as its Part. */

enum { MAGIC = 0x4c465053u, VERSION = 2u };
static const char WORK[] = "%s/lfophs.work", STRD[] = "%s/lfophs.strd", BAK[] = "%s/lfophs.bak";

static void copy_bytes(void *dst, const void *src, uint32_t n) {
    uint8_t *d = dst;
    const uint8_t *s = src;
    while (n--) *d++ = *s++;
}

static void clear_bytes(void *dst, uint32_t n) {
    uint8_t *d = dst;
    while (n--) *d++ = 0;
}

static int32_t file_copy(const char *to, const char *from) {
    lps_file_path(to, lps_path);
    lps_file_path(from, lps_path2);
    return (int32_t)FN(F_COPY, const char *, const char *, uint32_t)(lps_path, lps_path2, 0);
}

static void fresh(void) {
    clear_bytes(lps_tab, FILE_B);
    clear_bytes(lps_sav, FILE_B);
    lps_dirty = 0;
}

/* The stage as a file: 1 written. */
static int write_stage(const char *format) {
    uint32_t head[4] = { MAGIC, VERSION, 2 * FILE_B, lps_file_crc(lps_stage, 2 * FILE_B) };
    lps_file_path(format, lps_path);
    int32_t ok = lps_file_open(lps_path, "w") >= 0;
    if (ok) {
        ok = lps_file_write(head, sizeof head) == 1 && lps_file_write(lps_stage, 2 * FILE_B) == 1;
        lps_file_close();
    }
    return ok;
}

/* A file into the stage, as version 2 (a version 1 file's saved copies are
 * its Parts): 1 read, 0 no file, -1 one this cannot use. */
static int read_stage(const char *format) {
    uint32_t head[4];
    lps_file_path(format, lps_path);
    if (lps_file_open(lps_path, "r") < 0) return 0;
    unsigned good = lps_file_read(head, sizeof head) == 1 && head[0] == MAGIC;
    uint32_t n = !good ? 0 : head[1] == 1 ? FILE_B : head[1] == VERSION ? 2 * FILE_B : 0;
    good = n && head[2] == n && lps_file_read(lps_stage, n) == 1;
    lps_file_close();
    if (!good || lps_file_crc(lps_stage, n) != head[3]) return -1;
    if (n == FILE_B) copy_bytes(lps_stage + FILE_B, lps_stage, FILE_B);
    return 1;
}

static void save(void) {
    if (lps_nowrite || !lps_dirty) return;
    lps_dirty = 0;                              /* a turn during the write: written again next time */
    copy_bytes(lps_stage, lps_tab, FILE_B);
    copy_bytes(lps_stage + FILE_B, lps_sav, FILE_B);
    if (lps_backup) {
        lps_backup = 0;
        file_copy(BAK, WORK);
    }
    if (!write_stage(WORK)) lps_dirty = 1;
}

static void load(void) {
    lps_nowrite = 0;
    lps_backup = 0;
    fresh();
    int r = read_stage(WORK);                   /* none: a project from before the module, all at 0 */
    if (r < 0) {
        lps_nowrite = 1;
        lps_file_refuse();
        return;
    }
    if (!r) return;
    copy_bytes(lps_tab, lps_stage, FILE_B);
    copy_bytes(lps_sav, lps_stage + FILE_B, FILE_B);
}

/* ---- SAVE and RELOAD CUR BANK ----
 * Stock's bank store copies bankNN.work to bankNN.strd, its reload the other
 * way (STORE's bankcopy, after stock's copy; the project store and reload
 * copy each bank the same way, then copy lfophs.work whole). A bank's four
 * Parts and their saved copies go the same way between lps_tab/lps_sav and
 * lfophs.strd; at a reload lfophs.work is written at once, as the bank load
 * that follows reads it. */

static int bank_of(const char *p, unsigned *to_strd) {
    const char *b = 0;
    for (const char *q = p; *q; q++)
        if (q[0] == '/' && (q[1] | 32) == 'b' && (q[2] | 32) == 'a' && (q[3] | 32) == 'n' && (q[4] | 32) == 'k')
            b = q + 5;
    if (!b || b[0] < '0' || b[0] > '9' || b[1] < '0' || b[1] > '9' || b[2] != '.') return -1;
    int n = (b[0] - '0') * 10 + (b[1] - '0') - 1;
    *to_strd = (b[3] | 32) == 's';
    return n >= 0 && n < 16 ? n : -1;
}

void lps_bankcopy(const char *dst, const char *src) {
    unsigned dst_strd, src_strd;
    int bank = bank_of(dst, &dst_strd);
    if (bank < 0 || bank != bank_of(src, &src_strd) || dst_strd == src_strd || lps_nowrite) return;
    uint32_t at = (uint32_t)bank * 4u * PART_B, len = 4u * PART_B;
    int r = read_stage(STRD);
    if (dst_strd) {                             /* the bank stored */
        if (r <= 0) {                           /* no copy yet: the other banks as they are */
            copy_bytes(lps_stage, lps_tab, FILE_B);
            copy_bytes(lps_stage + FILE_B, lps_sav, FILE_B);
        }
        copy_bytes(lps_stage + at, &lps_tab[0][0] + at, len);
        copy_bytes(lps_stage + FILE_B + at, &lps_sav[0][0] + at, len);
        write_stage(STRD);
    } else if (r > 0) {                         /* the bank reloaded */
        copy_bytes(&lps_tab[0][0] + at, lps_stage + at, len);
        copy_bytes(&lps_sav[0][0] + at, lps_stage + FILE_B + at, len);
        lps_dirty = 1;
        save();
        if (lps_win) draw();
    }
}

/* ---- the Part's saved copy ----
 * Stock's Part Save, Reload and Clear act on a Part of the bank the pages
 * show: the pages' context's bank, the Part they are given. */

static int part_ctx(unsigned part) {
    int32_t c = lps_ctx_ui();
    return c >= 0 && c < CTXS && part < 4 ? (int)((c & ~3) | part) : -1;
}

void lps_part_saved(unsigned part) {
    int c = part_ctx(part);
    if (c < 0) return;
    copy_bytes(lps_sav[c], lps_tab[c], PART_B);
    lps_dirty = 1;
}

void lps_part_reload(unsigned part) {
    int c = part_ctx(part);
    if (c < 0) return;
    copy_bytes(lps_tab[c], lps_sav[c], PART_B);
    lps_dirty = 1;
    if (lps_win && lps_win_ctx == c) draw();
}

/* Beside stock's clipboard and undo buffer: the values of the Part last
 * copied, and of the Part last snapshotted for an undo. */
enum { CLIP = 0x460c8122u, UNDO = 0x460bf218u };
DATA uint8_t lps_clip[PART_B], lps_undo[PART_B];

void lps_part_copy(unsigned part) {
    int c = part_ctx(part);
    if (c >= 0) copy_bytes(lps_clip, lps_tab[c], PART_B);
}

void lps_part_snap(unsigned part) {
    int c = part_ctx(part);
    if (c >= 0) copy_bytes(lps_undo, lps_tab[c], PART_B);
}

void lps_part_paste(uint32_t from, unsigned part) {
    int c = part_ctx(part);
    if (c < 0 || (from != CLIP && from != UNDO)) return;
    copy_bytes(lps_tab[c], from == CLIP ? lps_clip : lps_undo, PART_B);
    lps_dirty = 1;
    if (lps_win && lps_win_ctx == c) draw();
}

void lps_part_clear(unsigned part) {
    int c = part_ctx(part);
    if (c < 0) return;
    clear_bytes(lps_tab[c], PART_B);
    lps_dirty = 1;
    if (lps_win && lps_win_ctx == c) draw();
}

void lps_st_loadall_post(void)  { load(); }
void lps_st_loadmask_post(void) { load(); }
void lps_st_newproj(void) {
    lps_nowrite = 0;
    lps_backup = 0;
    fresh();
}
void lps_st_bankw_post(void) { save(); }
void lps_st_pstore_pre(void) { save(); }
void lps_st_pstore_post(void) {
    if (!lps_nowrite && !lps_dirty) file_copy(STRD, WORK);
}
void lps_st_preload_post(void) {
    if (file_copy(WORK, STRD) >= 0) load();
    else lps_st_newproj();
}
void lps_answer(unsigned answer) {
    if (!answer) return;
    if (answer == 2) lps_backup = 1;
    lps_nowrite = 0;
    lps_dirty = 1;
}
