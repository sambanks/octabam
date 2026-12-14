/* AUDIO ARP: an arpeggiator on an OCTA-303, CX OSC or WAVE track, without MIDI. The notes held (CHORDS FACTORY's
 * trig keys: ar_hold) are played one at a time through MACHINE NOTES (mn_on / mn_off), at the arp's speed on the
 * sequencer's tempo. Clocked from the frame interrupt's tail (hooks.s ar_tail): ar_frame once a frame. */
#include "ot_stock.h"

enum {
    TEMPO_NOW = 0x8000181cu,    /* long: BPM * 24, the tempo the frame plays at (docs/firmware/DSP.md; MORPH reads it) */
    TRANSPORT = 0x800065b8u,    /* long: 1 while the sequencer runs */
    STEPW     = 0x800065b2u,    /* u16: the sequencer's step word (MORPH, OCTA303's gate) */
    SUB_K     = 4329,           /* 2^32 / 992,250: frames * tempo24 * SUB_K >> 24 = 1/256 steps */
};

int32_t ar_mn_kind(unsigned t);             /* hooks.s: MACHINE NOTES' mn_kind_c */
int32_t ar_mn_on(unsigned t, int semis);    /* mn_on_c: semitones from C3 (MIDI note 48) */
int32_t ar_mn_off(unsigned t);              /* mn_off_c */

enum { AR_TRACKS = 8, AR_NOTES = 8 };
enum { MODE_UP, MODE_DOWN, MODE_UPDN, MODE_RND, AR_MODES };
enum { AR_SPEEDS = 7, AR_RANGE = 4, AR_LEN = 16 };

/* A track's settings: on, the mode, the speed (ar_len_256's index), the range in octaves 1..4, the note length
 * in sixteenths of the arp's step (16: to the next note). */
typedef struct { uint8_t on, mode, speed, range, len; } ArSet;

/* The arp's step in 1/256 sequencer steps: 1/64 1/32 1/16 1/8 1/4 1/2 1/1 (a sequencer step is a 1/16). */
static const uint16_t ar_len_256[AR_SPEEDS] = { 64, 128, 256, 512, 1024, 2048, 4096 };

DATA ArSet ar_set[AR_TRACKS] = {
    { 0, MODE_UP, 2, 1, 8 }, { 0, MODE_UP, 2, 1, 8 }, { 0, MODE_UP, 2, 1, 8 }, { 0, MODE_UP, 2, 1, 8 },
    { 0, MODE_UP, 2, 1, 8 }, { 0, MODE_UP, 2, 1, 8 }, { 0, MODE_UP, 2, 1, 8 }, { 0, MODE_UP, 2, 1, 8 },
};

/* The notes held per track, lowest first (MIDI numbers), and how many; written by the UI task, n last. */
DATA uint8_t ar_n[AR_TRACKS];
DATA uint8_t ar_note[AR_TRACKS][AR_NOTES];
DATA uint8_t ar_fresh[AR_TRACKS];           /* a new hold: start from its first note on the next frame */

/* What plays: the position in the pattern of n * range notes, the direction (UPDN), whether a note sounds. */
DATA uint8_t ar_idx[AR_TRACKS], ar_dir[AR_TRACKS], ar_sounding[AR_TRACKS];
DATA uint32_t ar_next[AR_TRACKS], ar_off[AR_TRACKS];    /* clock times, 1/256 steps (compared wrapping) */
DATA uint32_t ar_pos, ar_acc, ar_rnd = 0x2545f491u;
DATA uint16_t ar_stepw;
DATA uint8_t ar_running;

/* Is the arp on for track t: on, and the track a machine MACHINE NOTES plays. */
unsigned ar_active(unsigned t) {
    return t < AR_TRACKS && ar_set[t].on && ar_mn_kind(t) != 0;
}

/* The notes held on track t (n 0: let go). From the UI task. */
void ar_hold(unsigned t, const uint8_t *notes, unsigned n) {
    if (t >= AR_TRACKS) return;
    if (n > AR_NOTES) n = AR_NOTES;
    ar_n[t] = 0;
    for (unsigned i = 0; i < n; i++) {          /* lowest first, as CHORDS keeps them; sorted again to be sure */
        unsigned k = i;
        while (k && ar_note[t][k - 1] > notes[i]) {
            ar_note[t][k] = ar_note[t][k - 1];
            k--;
        }
        ar_note[t][k] = notes[i];
    }
    if (n) ar_fresh[t] = 1;
    ar_n[t] = (uint8_t)n;
}

static unsigned rnd(void) {
    ar_rnd = ar_rnd * 1664525u + 1013904223u;
    return ar_rnd >> 16;
}

/* The next note of track t's pattern: n * range notes, octave by octave. */
static unsigned next_note(unsigned t, unsigned first) {
    const ArSet *s = &ar_set[t];
    unsigned n = ar_n[t], range = s->range < 1 ? 1 : s->range > AR_RANGE ? AR_RANGE : s->range;
    unsigned total = n * range, i = ar_idx[t];
    if (first) {
        i = s->mode == MODE_DOWN ? total - 1 : s->mode == MODE_RND ? rnd() % total : 0;
        ar_dir[t] = 0;
    } else if (s->mode == MODE_UP) {
        i = i + 1 >= total ? 0 : i + 1;
    } else if (s->mode == MODE_DOWN) {
        i = i == 0 || i >= total ? total - 1 : i - 1;
    } else if (s->mode == MODE_UPDN) {
        if (total < 2) i = 0;
        else if (!ar_dir[t]) { if (i + 1 >= total) { ar_dir[t] = 1; i = total - 2; } else i++; }
        else { if (i == 0 || i >= total) { ar_dir[t] = 0; i = 1; } else i--; }
    } else {
        i = rnd() % total;
    }
    ar_idx[t] = (uint8_t)i;
    return ar_note[t][i % n] + 12u * (i / n);
}

/* Once a frame, from the frame interrupt's tail. */
void ar_frame(void) {
    /* The clock: 1/256 steps at the tempo, every frame; while the sequencer runs, put on its step at each new
     * step word (to the nearest step), so the arp and the pattern keep together. */
    ar_acc += U32(TEMPO_NOW) * SUB_K >> 8;
    ar_pos += ar_acc >> 16;
    ar_acc &= 0xffff;
    unsigned run = U32(TRANSPORT) == 1;
    uint16_t w = U16(STEPW);
    if (run && (!ar_running || w != ar_stepw)) {
        ar_pos = (ar_pos + 128) & ~255u;
        ar_acc = 0;
    }
    ar_running = (uint8_t)run;
    ar_stepw = w;

    for (unsigned t = 0; t < AR_TRACKS; t++) {
        unsigned n = ar_n[t];
        if (!n || !ar_set[t].on) {
            if (ar_sounding[t]) {
                ar_mn_off(t);
                ar_sounding[t] = 0;
            }
            continue;
        }
        uint32_t step = ar_len_256[ar_set[t].speed < AR_SPEEDS ? ar_set[t].speed : 2];
        unsigned fresh = ar_fresh[t];
        if (fresh) {
            ar_fresh[t] = 0;
            ar_next[t] = ar_pos;
        }
        if (ar_sounding[t] && (int32_t)(ar_pos - ar_off[t]) >= 0) {
            ar_mn_off(t);
            ar_sounding[t] = 0;
        }
        if ((int32_t)(ar_pos - ar_next[t]) < 0) continue;
        unsigned note = next_note(t, fresh);
        if (!ar_mn_on(t, (int)note - 48)) {     /* not a machine track (any more): nothing plays */
            ar_sounding[t] = 0;
            continue;
        }
        ar_sounding[t] = 1;
        unsigned len = ar_set[t].len < 1 ? 1 : ar_set[t].len > AR_LEN ? AR_LEN : ar_set[t].len;
        ar_off[t] = ar_pos + (len >= AR_LEN ? step + step : step * len / AR_LEN);   /* 16: tied to the next */
        ar_next[t] += step;
        if ((int32_t)(ar_pos - ar_next[t]) >= 0) ar_next[t] = ar_pos + step;      /* far behind: from now */
    }
}

/* ---- the page: SRC pressed again on a machine track (a PAGES client, after DRUMMER's) ----
 * A window of the screen's size, the track's arp: A ON, B MODE, C SPEED, D RANGE, E LEN, one cell each. It
 * follows the UI track while it stays a machine track and closes itself off the SRC page, in MIDI mode, on
 * another machine's track or under a setup window. */
enum { PAGE_W = 128, PAGE_H = 64, PAGE_DX = -1, PAGE_CLASS = 6, CELL_W = 25, CELLS = 5 };

extern const uint8_t ar_layer[];            /* hooks.s: the page's encoders */
DATA uint32_t ar_win;
DATA uint8_t ar_pushed, ar_win_t;
char ar_band[16];

static const char *const mode_names[AR_MODES] = { "UP", "DOWN", "UPDN", "RND" };
static const char *const speed_names[AR_SPEEDS] = { "1/64", "1/32", "1/16", "1/8", "1/4", "1/2", "1/1" };
static const char *const cell_names[CELLS] = { "ARP", "MODE", "SPD", "RNGE", "LEN" };

static char *put_s(char *p, const char *s) {
    while (*s) *p++ = *s++;
    return p;
}

static char *put_u(char *p, unsigned v) {
    char d[4];
    unsigned n = 0;
    do { d[n++] = (char)('0' + v % 10); v /= 10; } while (v);
    while (n) *p++ = d[--n];
    return p;
}

static void text(uint32_t s, int x, int y, const char *t) {
    FN(TEXT, uint32_t, uint32_t, int, int, int, const char *)(FONT, s, x, y, -1, t);
}

static int width(const char *t) {
    return (int)FN(TWIDTH, uint32_t, int, const char *)(FONT, -1, t);
}

static void page_draw(void) {
    if (!ar_win) return;
    uint32_t s = ar_win + 36;
    const ArSet *a = &ar_set[ar_win_t];
    char *p = put_u(put_s(ar_band, "AUDIO ARP T"), ar_win_t + 1u);
    *p = 0;
    FN(WTITLE, uint32_t, const char *, int)(ar_win, ar_band, 0);
    FN(WINSIDE, uint32_t)(s);
    int top = (int)U32(s + 4) - 20;
    for (unsigned c = 0; c < CELLS; c++) {
        char v[8];
        const char *val = v;
        if (c == 0) val = a->on ? "ON" : "OFF";
        else if (c == 1) val = mode_names[a->mode < AR_MODES ? a->mode : 0];
        else if (c == 2) val = speed_names[a->speed < AR_SPEEDS ? a->speed : 2];
        else if (c == 3) { p = put_u(v, a->range); *p++ = 'O'; *p++ = 'C'; *p = 0; }
        else { p = put_u(v, a->len); *p++ = '/'; p = put_u(p, AR_LEN); *p = 0; }
        int cx = 2 + (int)c * CELL_W + CELL_W / 2;
        text(s, cx - width(cell_names[c]) / 2, top - 12, cell_names[c]);
        text(s, cx - width(val) / 2, top - 26, val);
    }
    if (!ar_mn_kind(ar_win_t)) text(s, 4, top - 40, "NOT A MACHINE TRACK");
    U32(SCRDIRTY) = 1;
}

void ar_win_closed(void) {
    ar_win = 0;
    if (ar_pushed) {
        ar_pushed = 0;
        FN(LPOP, const void *)(ar_layer);
    }
}

unsigned ar_page_shown(void) {
    return ar_win != 0;
}

void ar_page_close(void) {
    if (ar_win) FN(WDESTROY, uint32_t *)(&ar_win);
    ar_win_closed();
}

/* SRC again: the page, on a machine track only (stock's answer, the SRC page, elsewhere). */
void ar_page_open(void) {
    unsigned t = U8(UI_TRACK) & 7;
    if (ar_win || U32(MIDI_MODE) || !ar_mn_kind(t)) return;
    ar_win_t = (uint8_t)t;
    ar_win = FN(WCREATE, int, int, int, int, int, void (*)(void))(PAGE_W, PAGE_H, PAGE_DX, 0, PAGE_CLASS, ar_win_closed);
    if (!ar_win) return;
    FN(LPUSH, const void *)(ar_layer);
    ar_pushed = 1;
    page_draw();
}

void ar_page_tick(void) {
    if (!ar_win) return;
    unsigned t = U8(UI_TRACK) & 7;
    if (U32(PAGE_SHOWN) != 0 || U32(MIDI_MODE) || U32(U32(SETUP_WIN) + 8) || !ar_mn_kind(t)) {
        ar_page_close();
        return;
    }
    if (t != ar_win_t) {
        ar_win_t = (uint8_t)t;
        page_draw();
    }
}

static int clampi(int v, int lo, int hi) {
    return v < lo ? lo : v > hi ? hi : v;
}

/* An encoder turned on the page: A..E the track's settings. Turning ON off lets go of nothing held: the
 * notes stop at the next frame (ar_frame) and come back if it is turned on while the chord is held. */
void ar_page_enc(unsigned index, int delta) {
    if (!ar_win) { ar_win_closed(); return; }
    ArSet *a = &ar_set[ar_win_t];
    int d = delta > 0 ? 1 : -1;
    if (index == 0) a->on = (uint8_t)(d > 0);
    else if (index == 1) a->mode = (uint8_t)clampi(a->mode + d, 0, AR_MODES - 1);
    else if (index == 2) a->speed = (uint8_t)clampi(a->speed + d, 0, AR_SPEEDS - 1);
    else if (index == 3) a->range = (uint8_t)clampi(a->range + d, 1, AR_RANGE);
    else if (index == 4) a->len = (uint8_t)clampi(a->len + d, 1, AR_LEN);
    else return;
    if (index == 0 && a->on && ar_n[ar_win_t]) ar_fresh[ar_win_t] = 1;
    page_draw();
}

/* ---- arp.work, through STORE (modules/store/README.md), client 12 ----
 * 'ARP1', version 1, payload length AR_FILE_B, CRC-32; then the eight tracks' settings, five bytes each.
 * Written at the bank writer and before the project store when it changed; arp.strd is its copy at the
 * project store, copied back at a reload. As CHORDS FACTORY's chords.work. */

enum { MAGIC = 0x41525031u, VERSION = 1u, AR_FILE_B = AR_TRACKS * (int)sizeof(ArSet) };
_Static_assert(sizeof(ArSet) == 5, "arp.work keeps five bytes a track");
static const char WORK[] = "%s/arp.work", STRD[] = "%s/arp.strd", BAK[] = "%s/arp.bak";
static const ArSet defaults = { 0, MODE_UP, 2, 1, 8 };

int32_t  ar_file_path(const char *format, char *out);       /* hooks.s: STORE's file calls */
int32_t  ar_file_open(const char *path, const char *mode);
int32_t  ar_file_read(void *buffer, uint32_t length);
int32_t  ar_file_write(const void *buffer, uint32_t length);
void     ar_file_close(void);
uint32_t ar_file_crc(const void *buffer, uint32_t length);
void     ar_file_refuse(void);
extern char ar_path[260], ar_path2[260];
DATA uint8_t ar_fbuf[AR_FILE_B], ar_fsaved[AR_FILE_B];
DATA uint8_t ar_nowrite, ar_backup;

static void copy_bytes(void *dst, const void *src, uint32_t n) {
    uint8_t *d = dst;
    const uint8_t *s = src;
    while (n--) *d++ = *s++;
}

static unsigned same(const void *a, const void *b, uint32_t n) {
    const uint8_t *x = a, *y = b;
    while (n--) if (*x++ != *y++) return 0;
    return 1;
}

static int32_t file_copy(const char *to, const char *from) {
    ar_file_path(to, ar_path);
    ar_file_path(from, ar_path2);
    return (int32_t)FN(F_COPY, const char *, const char *, uint32_t)(ar_path, ar_path2, 0);
}

/* Settings a file could not have written are put back in range. */
static void sane(ArSet *a) {
    a->on = a->on ? 1 : 0;
    if (a->mode >= AR_MODES) a->mode = MODE_UP;
    if (a->speed >= AR_SPEEDS) a->speed = defaults.speed;
    if (a->range < 1 || a->range > AR_RANGE) a->range = 1;
    if (a->len < 1 || a->len > AR_LEN) a->len = defaults.len;
}

static void fresh(void) {
    for (unsigned t = 0; t < AR_TRACKS; t++) ar_set[t] = defaults;
    copy_bytes(ar_fsaved, ar_set, AR_FILE_B);
}

static void save(void) {
    if (ar_nowrite) return;
    copy_bytes(ar_fbuf, ar_set, AR_FILE_B);
    if (same(ar_fbuf, ar_fsaved, AR_FILE_B)) return;
    if (ar_backup) {
        ar_backup = 0;
        file_copy(BAK, WORK);
    }
    uint32_t head[4] = {MAGIC, VERSION, AR_FILE_B, ar_file_crc(ar_fbuf, AR_FILE_B)};
    ar_file_path(WORK, ar_path);
    if (ar_file_open(ar_path, "w") < 0) return;
    int32_t ok = ar_file_write(head, sizeof head) == 1 && ar_file_write(ar_fbuf, AR_FILE_B) == 1;
    ar_file_close();
    if (ok) copy_bytes(ar_fsaved, ar_fbuf, AR_FILE_B);
}

/* A missing file: every track at the defaults (a project from before AUDIO ARP). */
static void load(void) {
    uint32_t head[4];
    ar_nowrite = 0;
    ar_backup = 0;
    fresh();
    ar_file_path(WORK, ar_path);
    if (ar_file_open(ar_path, "r") < 0) return;
    unsigned good = ar_file_read(head, sizeof head) == 1 && head[0] == MAGIC && head[1] == VERSION
                 && head[2] == AR_FILE_B && ar_file_read(ar_fbuf, AR_FILE_B) == 1;
    ar_file_close();
    if (!good || ar_file_crc(ar_fbuf, AR_FILE_B) != head[3]) {
        ar_nowrite = 1;
        ar_file_refuse();
        return;
    }
    copy_bytes(ar_set, ar_fbuf, AR_FILE_B);
    for (unsigned t = 0; t < AR_TRACKS; t++) sane(&ar_set[t]);
    copy_bytes(ar_fsaved, ar_set, AR_FILE_B);
}

void ar_st_loadall_post(void)  { load(); }
void ar_st_loadmask_post(void) { load(); }
void ar_st_newproj(void) {
    ar_nowrite = 0;
    ar_backup = 0;
    fresh();
}
void ar_st_bankw_post(void) { save(); }
void ar_st_pstore_pre(void) { save(); }
void ar_st_pstore_post(void) {
    if (!ar_nowrite) file_copy(STRD, WORK);
}
void ar_st_preload_post(void) {
    if (file_copy(WORK, STRD) >= 0) load();
    else ar_st_newproj();
}
void ar_answer(unsigned answer) {
    if (!answer) return;
    if (answer == 2) ar_backup = 1;
    ar_nowrite = 0;
    ar_fsaved[0] = 0xff;                        /* an on of 255: matches nothing, the next save writes */
}
