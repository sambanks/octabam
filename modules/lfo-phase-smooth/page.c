/* LFO PHASE SMOOTH: the page and the file. unit.s is the engines' side: it
 * reads a byte an LFO of PHS and of SMT, for the audio and the MIDI tracks.
 *
 * The page comes after LFO's (PAGES: LFO again on the LFO page, in audio or
 * MIDI mode). A-C turn PHS of LFO 1-3, D-F their SMT, for the track and the
 * Part the pages edit. The values live in lp_parts, 96 bytes a Part (24 PHS
 * then 24 SMT for the audio tracks, the same for the MIDI tracks; 3 * track
 * + LFO), 768 bytes a bank: its four Parts, then the copy PART SAVE made of
 * each, which PART RELOAD puts back. The table is lfophs.work (STORE), and
 * the current bank's 768 bytes are in battery RAM as well. lp_page_tick, the
 * display loop's, copies each track's three and three from the Part the
 * track plays into the engines' tables. */
#include "ot_stock.h"

enum {
    PLAY_BANK = 0x8000182au,    /* + track: the bank the audio engine plays the track from; + 8: its Part */
    MPLAY_BANK = 0x8000666eu,   /* the same of the MIDI engine and its tracks */
    TEMPO_PLAYED = 0x8000181cu, /* long: the tempo played, BPM x 24 (720..7200) */
    APPLIED   = 0x80001828u,    /* bank, Part: the engine's, for a track with none of its own yet */
    LFO_VALUE = 0x800010f0u,    /* + 28 * (3 * track + LFO): the LFO's value, before DEP */
    DIALOG_OPEN = 0x460e5cd0u,  /* long: nonzero while a stock dialog owns the keys */
    SCENE_HELD = 0x460d169cu,   /* long: 0 none, 1 scene A, else B */
    FONT5     = 0x400ba84eu,    /* the values' font (FONT: the labels') */
    BANK_EDITED = 0x9b332u,     /* BANK_PTR + this, long 1: the next bank write writes it. PROJECT_EDITED is
                                 * its copy in CS1: the power-up brings the mark back with the bank */
    UNSAVED   = 0x95048u,       /* BANK_PTR + this, a byte: bit p set, Part p was edited since its PART SAVE */
    UNSAVED_CS1 = 0x100b145eu,  /* UNSAVED's copy in CS1 */
    CLIP      = 0x460c8122u,    /* stock's clipboard: a Part copied (PART_STRIDE bytes) */
    UNDO      = 0x460bf218u,    /* stock's undo buffer: a Part as it was before a paste or a clear */
    CS1       = 0x100fbab0u,    /* battery RAM, 784 bytes: the current bank's Parts and saved copies (lp_cs1) */
};
/* The window lies over the LFO page's six knobs and nothing else: the left
 * of the screen (tempo, track, pattern) and the bar under it stay stock's.
 * Class 6 gives way to every stock popup. A window's place, text and fills
 * all count y from the bottom row: PAGE_DY lifts the window from the
 * screen's middle to its top. */
enum { PAGE_W = 60, PAGE_H = 57, PAGE_DX = 25, PAGE_DY = 4, PAGE_CLASS = 6, CELL_W = 20, CELL_H = 28 };
enum { TRACKS = 8, LFOS = 24, KIND_B = 2 * LFOS, PART_B = 2 * KIND_B, SAVED_B = 4 * PART_B, BANK_B = 2 * SAVED_B, FILE_B = 16 * BANK_B, TOP = 127 };

extern uint8_t lp_phase[LFOS], lp_smooth[LFOS];         /* unit.s: what the audio engine reads */
extern uint8_t lp_mphase[LFOS], lp_msmooth[LFOS];       /* and the MIDI engine */
extern int32_t lp_held[LFOS];                           /* unit.s: the audio smoothings' held values */
extern uint8_t lp_parts[FILE_B], lp_fbuf[FILE_B];       /* hooks.s, in the image: zero at boot */
_Static_assert(FILE_B == 12288, "hooks.s reserves 12288 bytes for lp_parts and for lp_fbuf");
extern char    lp_path[260], lp_path2[260];
extern const uint8_t lp_layer[];

/* PAGES' locks (pages/locks.c), with LFO PHASE SMOOTH LOCKS in the remix:
 * lp_locks is 1 and these are pg_lk_value, pg_lk_shown and pg_lk_step.
 * Without that module hooks.s answers for no lock: the base, nothing held. */
enum { LK_PAGE = 2, LK_NONE = 0xffffu, LK_IS = 0x100u };       /* the page's id in PAGES' LOCKS; pg_lk_shown's answers */
extern const uint8_t lp_locks;
unsigned lp_pl_value(unsigned page, unsigned track, unsigned slot, unsigned base);
unsigned lp_pl_shown(unsigned page, unsigned track, unsigned slot);
void     lp_pl_step(unsigned page, unsigned track, unsigned bank, unsigned pattern, unsigned step, unsigned trig);

DATA uint32_t lp_win;                   /* the window, 0 closed */
DATA uint8_t  lp_pushed;
DATA uint8_t  lp_win_t, lp_win_c;       /* the track and the Part (bank * 4 + Part) the page shows */
DATA uint8_t  lp_win_m;                 /* 1: the MIDI tracks' page */
DATA uint32_t lp_win_h;                 /* the trigs and the scene held when the page was drawn */
DATA uint8_t  lp_dirty, lp_nowrite, lp_backup;
DATA uint8_t  lp_needfile;              /* bank + 1: battery RAM had no copy of it, the next load reads it */
char lp_text[8];

/* The Part the pages edit. */
static unsigned ui_context(void) {
    return (U8(UI_BANK) & 15u) * 4u + (U8(UI_PART) & 3u);
}

/* The trigs (GRID RECORDING) and the scene held, 0 none. */
static uint32_t held(void) {
    return (uint32_t)U16(TRIG_HELD) << 2 | (U32(SCENE_HELD) ? 1u + (U32(SCENE_HELD) != 1) : 0u);
}

/* A Part's 96 bytes; its saved copy is SAVED_B on. */
static uint8_t *part_of(unsigned bank, unsigned part) {
    return lp_parts + (bank & 15u) * BANK_B + (part & 3u) * PART_B;
}

/* ---- the engines' tables ---- */

/* The MIDI engine passes 96 times a quarter note and the audio engine
 * 44100 / 16 times a second: 41343.75 / (BPM x 24) audio passes to a MIDI
 * one. A smoothing takes 2^(n / 8) passes, so the MIDI engine's n for the
 * same time is SMT less 8 * log2 of that ratio, to the nearest: the count
 * of eighths of a doubling that bring the tempo to 41343.75 / 2^(1/16).
 * In sixteenths of a unit, so 47 steps lose under a twentieth of one. */
unsigned lp_midi_shift(uint32_t tempo24) {
    unsigned n = 0;
    if (tempo24 < 720 || tempo24 > 7200) tempo24 = 2880;
    tempo24 <<= 4;
    while (tempo24 < 633456 && n < 64) {
        tempo24 = tempo24 * 4467u >> 12;        /* x 2^(1/8) */
        n++;
    }
    return n;
}

static void follow(void) {
    unsigned shift = lp_midi_shift(U32(TEMPO_PLAYED));
    for (unsigned m = 0; m < 2; m++)
        for (unsigned t = 0; t < TRACKS; t++) {
            uint32_t plays = m ? MPLAY_BANK : PLAY_BANK;
            unsigned b = U8(plays + t), p = U8(plays + 8 + t);
            if (b > 15 || p > 3) { b = U8(APPLIED); p = U8(APPLIED + 1); }
            if (b > 15 || p > 3) continue;
            const uint8_t *v = part_of(b, p) + m * KIND_B + 3 * t;
            for (unsigned i = 3 * t; i < 3 * t + 3; i++, v++) {
                unsigned smt = v[LFOS];
                if (m) {
                    /* under a pass of the MIDI engine there is nothing to smooth */
                    lp_mphase[i] = v[0];
                    lp_msmooth[i] = (uint8_t)(smt > shift ? smt - shift : 0);
                } else {
                    /* with no smoothing the held value is the LFO's, where one then starts */
                    /* the step's lock, the scenes' on the crossfader, or the Part's */
                    unsigned k = i - 3 * t, phs = lp_pl_value(LK_PAGE, t, k, v[0]) & TOP;
                    smt = lp_pl_value(LK_PAGE, t, 3 + k, smt) & TOP;
                    if (!smt) lp_held[i] = (int32_t)U32(LFO_VALUE + 28 * i);
                    lp_phase[i] = (uint8_t)phs;
                    lp_smooth[i] = (uint8_t)smt;
                }
            }
        }
}

/* ---- the current bank in battery RAM ----
 * Stock keeps the current bank in CS1, the memory that holds with the power
 * off: a bank change copies the new bank there, an edit writes through, and
 * the power-up puts the bank back and reads only the other banks from the
 * card. The bank's 768 bytes of lp_parts go the same way, at CS1: 'LPCS'
 * (written last: a copy cut short has none), the bank, the sum of the bank
 * and of the copy's longs, a long unused; then the copy.
 *
 * The UI task (a turn, a bank change) can come in at any instruction of the
 * engine task's copy (a load). A copy that finds one running leaves its bank
 * in lp_cs1_want and asks for another pass; the running one's last pass is
 * the copy that stands. The interrupt mask covers the instructions that
 * decide, never the copy. */
uint32_t lp_irq_off(void);              /* hooks.s: the interrupts masked -> the status register before */
void     lp_irq_on(uint32_t sr);
enum { CS1_MAGIC = 0x4c504353u, CS1_DATA = CS1 + 16 };
DATA volatile uint8_t lp_cs1_busy, lp_cs1_again, lp_cs1_want;

void lp_cs1(unsigned bank) {
    uint32_t sr = lp_irq_off();
    lp_cs1_want = (uint8_t)(bank & 15u);
    if (lp_cs1_busy) {
        lp_cs1_again = 1;
        lp_irq_on(sr);
        return;
    }
    lp_cs1_busy = 1;
    do {
        lp_cs1_again = 0;
        lp_irq_on(sr);
        bank = lp_cs1_want;
        const uint8_t *v = lp_parts + bank * BANK_B;
        uint32_t sum = bank;
        U32(CS1) = 0;
        U32(CS1 + 4) = bank;
        for (unsigned i = 0; i < BANK_B; i += 4) {
            uint32_t four = U32(v + i);
            U32(CS1_DATA + i) = four;
            sum += four;
        }
        U32(CS1 + 8) = sum;
        sr = lp_irq_off();
    } while (lp_cs1_again);
    U32(CS1) = CS1_MAGIC;
    lp_cs1_busy = 0;
    lp_irq_on(sr);
}

/* The power-up's bank from CS1 (STORE's fromcs1): a whole copy of that bank
 * replaces the table's, and the file is due: the copy may hold turns it
 * lacks. With no such copy the load that follows reads the bank from
 * lfophs.work with the others. */
void lp_cs1_restore(unsigned bank) {
    bank &= 15u;
    uint32_t sum = bank;
    for (unsigned i = 0; i < BANK_B; i += 4) sum += U32(CS1_DATA + i);
    if (U32(CS1) != CS1_MAGIC || U32(CS1 + 4) != bank || U32(CS1 + 8) != sum) {
        lp_needfile = (uint8_t)(bank + 1);
        return;
    }
    uint8_t *v = lp_parts + bank * BANK_B;
    for (unsigned i = 0; i < BANK_B; i++) v[i] = U8(CS1_DATA + i) & TOP;
    lp_dirty = 1;
}

/* A value of the current bank moved: the file is due, the copy in CS1
 * follows, and the bank is marked as stock's editors mark it, so a bank
 * change writes the bank left and lfophs.work with it. */
static void edited(void) {
    lp_dirty = 1;
    lp_cs1(U8(UI_BANK));
    U32(U32(BANK_PTR) + BANK_EDITED) = 1;
    U32(PROJECT_EDITED) = 1;
}

/* A turn is an edit of its Part, marked as stock marks one: FUNC + CUE
 * reloads only a Part with the mark. */
static void turned(unsigned part) {
    edited();
    U8(U32(BANK_PTR) + UNSAVED) |= (uint8_t)(1u << (part & 3u));
    U8(UNSAVED_CS1) |= (uint8_t)(1u << (part & 3u));
}

/* The bytes the page shows and turns. */
static uint8_t *shown(void) {
    return part_of(lp_win_c >> 2, lp_win_c) + lp_win_m * KIND_B + 3 * lp_win_t;
}

/* ---- the page ---- */

static void text(uint32_t font, uint32_t s, int cx, int y, const char *t) {
    int w = (int)FN(TWIDTH, uint32_t, int, const char *)(font, -1, t);
    FN(TEXT, uint32_t, uint32_t, int, int, int, const char *)(font, s, cx - w / 2, y, -1, t);
}

static void fill(uint32_t s, int x1, int y1, int x2, int y2, int mode) {
    FN(FILL, uint32_t, int, int, int, int, int)(s, x1, y1, x2, y2, mode);
}

static char *put_u(char *p, unsigned v) {
    char d[4];
    unsigned n = 0;
    do { d[n++] = (char)('0' + v % 10); v /= 10; } while (v);
    while (n) *p++ = d[--n];
    return p;
}

static void page_draw(void) {
    if (!lp_win) return;
    uint32_t s = lp_win + 36;
    const uint8_t *v = shown();
    FN(CLEAR, uint32_t)(s);
    fill(s, 0, 0, PAGE_W - 1, PAGE_H - 1, 0);
    /* two rows of three where the LFO page has SPD over DEP: PHS 1-3 over
     * SMT 1-3, each label on its knob's label and each value on its knob */
    for (unsigned k = 0; k < 6; k++) {
        int cx = CELL_W / 2 - 1 + CELL_W * (int)(k % 3), y = k < 3 ? CELL_H + 9 : 9;
        unsigned value = v[k < 3 ? k : LFOS + k - 3];
        /* a trig or a scene held: the slot's lock, when it has one */
        unsigned lock = lp_win_m ? LK_NONE : lp_pl_shown(LK_PAGE, lp_win_t, k);
        if (lock != LK_NONE && (lock & LK_IS)) value = lock & TOP;
        else lock = LK_NONE;
        char *p = lp_text;
        *p++ = k < 3 ? 'P' : 'S'; *p++ = k < 3 ? 'H' : 'M'; *p++ = k < 3 ? 'S' : 'T';
        *p++ = (char)('1' + k % 3); *p = 0;
        text(FONT, s, cx, y + 12, lp_text);
        if (k >= 3 && !value) text(FONT5, s, cx, y, "OFF");
        else { *put_u(lp_text, value) = 0; text(FONT5, s, cx, y, lp_text); }
        if (lock != LK_NONE) fill(s, cx - 8, y - 1, cx + 8, y + 7, -1);         /* a lock: its value inverted */
    }
    /* the page's frame and dotted rules, pixel for pixel stock's */
    for (int x = CELL_W - 1; x < PAGE_W - 1; x += CELL_W)
        for (int y = 2; y < PAGE_H; y += 2) fill(s, x, y, x, y, 1);
    for (int x = 1; x < PAGE_W - 1; x += 2) fill(s, x, CELL_H, x, CELL_H, 1);
    fill(s, PAGE_W - 1, 0, PAGE_W - 1, PAGE_H - 1, 1);
    fill(s, 0, PAGE_H - 1, PAGE_W - 1, PAGE_H - 1, 1);
    U32(SCRDIRTY) = 1;
}

void lp_win_closed(void) {
    lp_win = 0;
    if (lp_pushed) {
        lp_pushed = 0;
        FN(LPOP, const void *)(lp_layer);
    }
}

/* PAGES' calls. */
unsigned lp_page_shown(void) {
    return lp_win != 0;
}

void lp_page_close(void) {
    if (lp_win) FN(WDESTROY, uint32_t *)(&lp_win);
    lp_win_closed();
}

void lp_page_open(void) {
    if (lp_win) return;
    lp_win_t = U8(UI_TRACK) & 7;
    lp_win_c = (uint8_t)ui_context();
    lp_win_m = U32(MIDI_MODE) != 0;
    lp_win_h = held();
    lp_win = FN(WCREATE, int, int, int, int, int, void (*)(void))(PAGE_W, PAGE_H, PAGE_DX, PAGE_DY, PAGE_CLASS, lp_win_closed);
    if (!lp_win) return;
    FN(LPUSH, const void *)(lp_layer);
    lp_pushed = 1;
    page_draw();
}

/* A held trig or scene puts stock's lock layer over the page's. With the
 * locks the turn is then PAGES' (lp_lk_turn) for the audio tracks' page,
 * which stays and shows the locks. Without them, and on the MIDI tracks'
 * page, the turn would lock the LFO page's knob under the window: the page
 * gives way and that lock is made in sight. */
void lp_page_tick(void) {
    follow();
    if (!lp_win) return;
    uint32_t h = held();
    if (U32(PAGE_SHOWN) != 1 || (U32(MIDI_MODE) != 0) != lp_win_m || U32(DIALOG_OPEN) || U32(U32(SETUP_WIN) + 8) || (h && (!lp_locks || lp_win_m))) {
        lp_page_close();
        return;
    }
    unsigned t = U8(UI_TRACK) & 7, c = ui_context();
    if (t != lp_win_t || c != lp_win_c || h != lp_win_h) {
        lp_win_h = h;
        lp_win_t = (uint8_t)t;
        lp_win_c = (uint8_t)c;
        page_draw();
    }
}

/* ---- the locks' side: PAGES' callbacks for page LK_PAGE, and the steps ---- */

unsigned lp_lk_ctx(void) {              /* the lockable page in front: 0x8000 | page << 8 | track */
    return lp_win && !lp_win_m ? 0x8000u | LK_PAGE << 8 | lp_win_t : 0;
}

int lp_lk_turn(unsigned page, unsigned slot, unsigned value, int delta) {      /* a lock's value turned; -1, no lock */
    if (page != LK_PAGE || slot > 5) return -1;
    int n = (int)(value & TOP) + delta;
    return n < 0 ? 0 : n > TOP ? TOP : n;
}

unsigned lp_lk_part(unsigned page, unsigned track, unsigned slot) {            /* where a new lock starts: the Part's */
    if (page != LK_PAGE || slot > 5 || track >= TRACKS) return 0;
    unsigned c = ui_context();
    return part_of(c >> 2, c)[3 * track + (slot < 3 ? slot : LFOS + slot - 3)];
}

void lp_lk_redraw(unsigned page) {
    if (page == LK_PAGE) page_draw();
}

/* Stock builds a track's step one step ahead (0x4009d1e8; LFO PHASE SMOOTH
 * LOCKS calls here at its entry), and a step starts as the sequencer's tick
 * builds the next: the step built before is the one whose locks play from
 * now. The rebuild (the builder's n at -1: the stopped sequencer, an edit)
 * builds a step in place of that one, which then never started. */
enum { PATTERN_LEN = 0x8ed8u, TRACK_LEN = 0x91au, TRIGLESS = 0x10u };
DATA uint32_t lp_built[TRACKS] = {~0u, ~0u, ~0u, ~0u, ~0u, ~0u, ~0u, ~0u};     /* bank << 16 | pattern << 8 | step */

void lp_lk_built(unsigned track, unsigned bank, unsigned pattern, unsigned step, int n) {
    if (!lp_locks || track >= TRACKS) return;
    uint32_t now = (bank & 15u) << 16 | (pattern & 15u) << 8 | (step & 63u), was = lp_built[track];
    if (now == was) return;
    lp_built[track] = now;
    if (was == ~0u || n == -1) return;
    unsigned b = was >> 16, p = was >> 8 & 15u, s = was & 63u;
    /* the track's trigs, and its trigless ones: step s is bit s % 8 of byte 7 - s / 8 */
    uint32_t trigs = BANK_BLOB + b * BANK_STRIDE + p * PATTERN_LEN + track * TRACK_LEN + 7u - (s >> 3);
    lp_pl_step(LK_PAGE, track, b, p, s, ((U8(trigs) | U8(trigs + TRIGLESS)) >> (s & 7u)) & 1u);
}

/* An encoder turned: A-C PHS 1-3, D-F SMT 1-3, of the page's track. */
void lp_page_enc(unsigned index, int delta) {
    if (!lp_win) { lp_win_closed(); return; }
    if (index > 5) return;
    uint8_t *v = shown() + (index < 3 ? index : LFOS + index - 3);
    int n = *v + delta;
    n = n < 0 ? 0 : n > TOP ? TOP : n;
    if (n != *v) {
        *v = (uint8_t)n;
        turned(lp_win_c);
    }
    page_draw();
}

/* ---- lfophs.work, through STORE (docs/specs/STORE.md) ----
 * 'LFPS', version 1, payload length FILE_B, CRC-32; then lp_parts. Written
 * at the bank writer and before the project store when a value changed;
 * lfophs.strd is its copy at the project store, copied back at a reload,
 * and takes one bank at that bank's own save (lp_bank_copy).
 * Read before stock loads its banks: stock's copy of the current bank into
 * CS1, made in that load, then finds the table read. */

enum { MAGIC = 0x4c465053u, VERSION = 1u };
static const char WORK[] = "%s/lfophs.work", STRD[] = "%s/lfophs.strd", BAK[] = "%s/lfophs.bak";

int32_t  lp_file_path(const char *format, char *out);
int32_t  lp_file_open(const char *path, const char *mode);
int32_t  lp_file_read(void *buffer, uint32_t length);
int32_t  lp_file_write(const void *buffer, uint32_t length);
void     lp_file_close(void);
uint32_t lp_file_crc(const void *buffer, uint32_t length);
void     lp_file_refuse(void);

static int32_t file_copy(const char *to, const char *from) {
    lp_file_path(to, lp_path);
    lp_file_path(from, lp_path2);
    return (int32_t)FN(F_COPY, const char *, const char *, uint32_t)(lp_path, lp_path2, 0);
}

/* The banks of `mask` without a phase offset or a smoothing: stock's LFOs. */
static void wipe(unsigned mask) {
    for (unsigned i = 0; i < FILE_B; i++)
        if (mask >> i / BANK_B & 1) lp_parts[i] = 0;
}

/* A project with nothing read and nothing to write. */
static void fresh(void) {
    wipe(0xffff);
    lp_nowrite = 0;
    lp_backup = 0;
    lp_dirty = 0;
    lp_needfile = 0;
}

/* lp_fbuf to the file at `format`, under its header -> written whole. */
static int put(const char *format) {
    uint32_t head[4] = {MAGIC, VERSION, FILE_B, lp_file_crc(lp_fbuf, FILE_B)};
    lp_file_path(format, lp_path);
    if (lp_file_open(lp_path, "w") < 0) return 0;
    int ok = lp_file_write(head, sizeof head) == 1 && lp_file_write(lp_fbuf, FILE_B) == 1;
    lp_file_close();
    return ok;
}

/* The file at `format` into lp_fbuf -> 1 the unit's and whole, 0 not, -1 no file. */
static int staged(const char *format) {
    uint32_t head[4];
    lp_file_path(format, lp_path);
    if (lp_file_open(lp_path, "r") < 0) return -1;
    unsigned good = lp_file_read(head, sizeof head) == 1 && head[0] == MAGIC && head[1] == VERSION
                 && head[2] == FILE_B && lp_file_read(lp_fbuf, FILE_B) == 1;
    lp_file_close();
    return good && lp_file_crc(lp_fbuf, FILE_B) == head[3];
}

/* The file is a copy taken at once: the page may turn a value while the
 * card is written, and the CRC is the copy's. */
static void save(void) {
    if (lp_nowrite || !lp_dirty) return;
    lp_dirty = 0;
    for (unsigned i = 0; i < FILE_B; i++) lp_fbuf[i] = lp_parts[i];
    if (lp_backup) {
        lp_backup = 0;
        file_copy(BAK, WORK);
    }
    if (!put(WORK)) lp_dirty = 1;
}

/* The banks of `mask` from the file, as stock reads its own: every bank at a
 * project load, the others at power-up, when the current one came from CS1
 * (and that one too when CS1 had no copy of it). */
static void load(unsigned mask) {
    if (lp_needfile) {
        mask |= 1u << (lp_needfile - 1);
        lp_needfile = 0;
    }
    if ((mask & 0xffffu) == 0xffffu) fresh();
    else wipe(mask);
    int got = staged(WORK);
    if (got < 0) return;
    if (!got) {
        lp_nowrite = 1;
        lp_file_refuse();
        return;
    }
    for (unsigned i = 0; i < FILE_B; i++)
        if (mask >> i / BANK_B & 1) lp_parts[i] = lp_fbuf[i] & TOP;
}

void lp_st_loadall_pre(void)   { load(0xffff); }
void lp_loadmask(unsigned mask) { load(mask); }         /* hooks.s hands loadmask_pre's banks over */
void lp_st_newproj(void) {
    fresh();
    lp_cs1(U8(UI_BANK));
}
void lp_st_bankw_post(void)    { save(); }
void lp_st_pstore_pre(void)    { save(); }
void lp_st_pstore_post(void) {
    if (!lp_nowrite) file_copy(STRD, WORK);
}
/* A reload with nothing stored: no offsets, and lfophs.work written so at the next save. */
void lp_st_preload_post(void) {
    if (file_copy(WORK, STRD) >= 0) load(0xffff);
    else {
        fresh();
        lp_dirty = 1;
    }
    lp_cs1(U8(UI_BANK));
}

/* Stock's "<project>/bankNN.work" or ".strd" -> the bank, 1..16, and
 * whether it is the .strd; 0 for any other path. */
static unsigned bank_file(const char *path, unsigned *stored) {
    unsigned n = 0;
    while (n < 260 && path[n]) n++;
    if (n < 12 || n == 260) return 0;
    const char *s = path + n - 12;
    unsigned tens = (unsigned)(s[5] - '0'), ones = (unsigned)(s[6] - '0'), bank = 10 * tens + ones;
    *stored = s[8] == 's';
    if (s[0] != '/' || s[1] != 'b' || s[2] != 'a' || s[3] != 'n' || s[4] != 'k' || tens > 1 || ones > 9 || s[7] != '.'
        || (*stored ? s[9] != 't' || s[10] != 'r' || s[11] != 'd' : s[8] != 'w' || s[9] != 'o' || s[10] != 'r' || s[11] != 'k'))
        return 0;
    return bank > 16 ? 0 : bank;
}

/* SAVE CUR BANK and RELOAD CUR BANK (PROJECT > BANKS) copy a bank's file to
 * its .strd and back, and the project's store and reload copy every bank's
 * the same way. STORE's bankcopy comes after each copy, done or failed. The
 * bank's 768 bytes follow: into lfophs.strd, beside the other banks stored
 * there, or back from it, at 0 with nothing stored. A reload writes
 * lfophs.work at once, because stock loads the bank next and that load
 * reads the file; a bank stock has no .strd of is not reloaded (its copy
 * failed, and it loads nothing). */
void lp_bank_copy(const char *to, const char *from) {
    unsigned stored, source, bank = bank_file(to, &stored);
    if (!bank || bank_file(from, &source) != bank || source == stored || lp_nowrite) return;
    uint8_t *v = lp_parts + --bank * BANK_B, *f = lp_fbuf + bank * BANK_B;
    if (stored) {
        unsigned same = staged(STRD) > 0;
        if (!same)
            for (unsigned i = 0; i < FILE_B; i++) lp_fbuf[i] = 0;
        for (unsigned i = 0; i < BANK_B; i++) {
            same &= f[i] == v[i];
            f[i] = v[i];
        }
        if (!same) put(STRD);
        return;
    }
    if (lp_file_open(from, "r") < 0) return;
    lp_file_close();
    unsigned moved = 0, got = staged(STRD) > 0;
    for (unsigned i = 0; i < BANK_B; i++) {
        uint8_t n = got ? f[i] & TOP : 0;
        moved |= n != v[i];
        v[i] = n;
    }
    if (moved) lp_dirty = 1;
    save();
    if (moved && bank == (U8(UI_BANK) & 15u)) lp_cs1(bank);
    page_draw();
}
/* Stock's Part Clear, Save and Reload of a Part of the current bank (hooks.s
 * hands the Part over): the Part and its saved copy as a new Part's, the
 * Part to its saved copy, the saved copy back. Stock marks the Part itself. */
void lp_part_clear(unsigned part) {
    uint8_t *v = part_of(U8(UI_BANK), part);
    for (unsigned i = 0; i < PART_B; i++) v[i] = v[SAVED_B + i] = 0;
    edited();
    page_draw();
}
void lp_part_saved(unsigned part) {
    uint8_t *v = part_of(U8(UI_BANK), part);
    for (unsigned i = 0; i < PART_B; i++) v[SAVED_B + i] = v[i];
    edited();
}
void lp_part_reloaded(unsigned part) {
    uint8_t *v = part_of(U8(UI_BANK), part);
    for (unsigned i = 0; i < PART_B; i++) v[i] = v[SAVED_B + i];
    edited();
    page_draw();
}
/* ---- a Part copied, pasted and undone: EVENTS' edit.copy_pre ----
 * Stock copies a Part of the current bank to its clipboard at COPY and to its
 * undo buffer before a paste or a clear, and copies either back over a Part
 * at PASTE and at UNDO. EVENTS calls here before each of those copies with
 * stock's arguments, and the Part's 96 bytes go the same four ways. A copy
 * of another length, or to or from anything else, is not a Part's. */
DATA uint8_t lp_clip[PART_B] = {0}, lp_undo[PART_B] = {0};

/* The Part of the current bank that stock holds at `a`; 4, none. */
static unsigned part_at(uint32_t a) {
    uint32_t off = a - (U32(BANK_PTR) + PART_OFF);
    return off % PART_STRIDE || off / PART_STRIDE > 3 ? 4 : off / PART_STRIDE;
}

void lp_copy(uint32_t dst, uint32_t src, uint32_t len) {
    if (len != PART_STRIDE) return;
    uint8_t *kept = dst == CLIP || src == CLIP ? lp_clip : dst == UNDO || src == UNDO ? lp_undo : 0;
    unsigned from = part_at(src), to = part_at(dst);
    if (!kept || (from > 3) == (to > 3)) return;
    uint8_t *v = part_of(U8(UI_BANK), from < 4 ? from : to);
    for (unsigned i = 0; i < PART_B; i++) {
        if (from < 4) kept[i] = v[i];
        else v[i] = kept[i];
    }
    if (to < 4) {
        edited();
        page_draw();
    }
}

/* STORE's prompt for a file it refused: 0 keep it, 1 replace it, 2 back it up first. */
void lp_answer(unsigned answer) {
    if (!answer) return;
    if (answer == 2) lp_backup = 1;
    lp_nowrite = 0;
    lp_dirty = 1;
}
