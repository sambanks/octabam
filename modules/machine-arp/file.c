/* MACHINE ARP's settings in the project: arp.work, and what the stock Part and bank gestures do to them. As LFO
 * PHASE SMOOTH's lfophs.work: ar_set is the working Parts, ar_sav the saved ones.
 *
 * The file (STORE client, docs/specs/STORE.md): 'ARPM', version 1, payload length 2 x SET_B, CRC-32; then ar_set, then
 * ar_sav. arp.strd is its copy at SAVE PROJECT. */
#include "ot_stock.h"
#include "arp.h"

enum { PART_B = AR_TRACKS * (int)sizeof(ArSet), SET_B = AR_CTX * PART_B, FILE_B = 2 * SET_B };
_Static_assert(sizeof(ArSet) == 8, "arp.work keeps eight bytes a track");
enum { MAGIC = 0x4152504du, VERSION = 1u };
enum { CLIP = 0x460c8122u, UNDO = 0x460bf218u, FILE_COPY = 0x40016388u };
static const char WORK[] = "%s/arp.work", STRD[] = "%s/arp.strd", BAK[] = "%s/arp.bak";

int32_t  ar_ctx_ui(void);                                   /* hooks.s: STORE's context reader and file calls */
int32_t  ar_file_path(const char *format, char *out);
int32_t  ar_file_open(const char *path, const char *mode);
int32_t  ar_file_read(void *buffer, uint32_t length);
int32_t  ar_file_write(const void *buffer, uint32_t length);
void     ar_file_close(void);
uint32_t ar_file_crc(const void *buffer, uint32_t length);
void     ar_file_refuse(void);
extern char ar_path[260], ar_path2[260];
extern uint8_t ar_stage[FILE_B];

extern ArSet ar_set[AR_CTX][AR_TRACKS];
extern ArSet ar_sav[AR_CTX][AR_TRACKS];
extern uint8_t ar_clip[PART_B], ar_undo[PART_B];
DATA uint8_t ar_dirty = 0; DATA uint8_t ar_nowrite = 0, ar_backup = 0;

static uint8_t *set_at(unsigned c) { return (uint8_t *)ar_set[c]; }
static uint8_t *sav_at(unsigned c) { return (uint8_t *)ar_sav[c]; }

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
    ar_file_path(to, ar_path);
    ar_file_path(from, ar_path2);
    return (int32_t)FN(FILE_COPY, const char *, const char *, uint32_t)(ar_path, ar_path2, 0);
}

/* A track never set is all zeros; what turning its arp on needs first. */
void ar_sane(ArSet *a) {
    if (a->mode >= AR_MODES) a->mode = AR_OFF;
    if (!a->range) a->speed = 2;
    if (a->range < 1 || a->range > AR_RANGE) a->range = 1;
    if (a->nlen < 1 || a->nlen > AR_NLEN) a->nlen = 8;
    if (a->speed >= AR_SPEEDS) a->speed = 2;
    if (a->shape >= AR_SHAPES) a->shape = 0;
    if (a->key >= AR_K_OWN + 12) a->key = AR_K_DEF;
}

static void sane_all(ArSet *a) {
    for (unsigned k = 0; k < AR_CTX * AR_TRACKS; k++) ar_sane(a + k);
}

static void fresh(void) {
    clear_bytes(ar_set, SET_B);
    clear_bytes(ar_sav, SET_B);
    ar_dirty = 0;
    ar_changed();
}

static int write_stage(const char *format) {
    uint32_t head[4] = { MAGIC, VERSION, FILE_B, ar_file_crc(ar_stage, FILE_B) };
    ar_file_path(format, ar_path);
    int32_t ok = ar_file_open(ar_path, "w") >= 0;
    if (ok) {
        ok = ar_file_write(head, sizeof head) == 1 && ar_file_write(ar_stage, FILE_B) == 1;
        ar_file_close();
    }
    return ok;
}

/* 1 read into the stage, 0 no file, -1 one this cannot use. */
static int read_stage(const char *format) {
    uint32_t head[4];
    ar_file_path(format, ar_path);
    if (ar_file_open(ar_path, "r") < 0) return 0;
    unsigned good = ar_file_read(head, sizeof head) == 1 && head[0] == MAGIC && head[1] == VERSION
                 && head[2] == FILE_B && ar_file_read(ar_stage, FILE_B) == 1;
    ar_file_close();
    return good && ar_file_crc(ar_stage, FILE_B) == head[3] ? 1 : -1;
}

static void save(void) {
    if (ar_nowrite || !ar_dirty) return;
    ar_dirty = 0;                               /* a turn during the write: written again next time */
    copy_bytes(ar_stage, ar_set, SET_B);
    copy_bytes(ar_stage + SET_B, ar_sav, SET_B);
    if (ar_backup) {
        ar_backup = 0;
        file_copy(BAK, WORK);
    }
    if (!write_stage(WORK)) ar_dirty = 1;
}

/* No file: a project from before the module, every track as it played. */
static void load(void) {
    ar_nowrite = 0;
    ar_backup = 0;
    int r = read_stage(WORK);
    if (r <= 0) {
        fresh();
        if (r < 0) {
            ar_nowrite = 1;
            ar_file_refuse();
        }
        return;
    }
    sane_all((ArSet *)ar_stage);
    sane_all((ArSet *)(ar_stage + SET_B));
    copy_bytes(ar_set, ar_stage, SET_B);
    copy_bytes(ar_sav, ar_stage + SET_B, SET_B);
    ar_dirty = 0;
    ar_changed();
}

/* "…/bankNN.work" or ".strd" -> the bank, -1 another file. */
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

/* SAVE and RELOAD CUR BANK: a bank's Parts go between ar_set / ar_sav and arp.strd with its bank file. */
void ar_bankcopy(const char *dst, const char *src) {
    unsigned dst_strd, src_strd;
    int bank = bank_of(dst, &dst_strd);
    if (bank < 0 || bank != bank_of(src, &src_strd) || dst_strd == src_strd || ar_nowrite) return;
    unsigned c = (unsigned)bank * 4;
    uint8_t *stage = ar_stage + c * PART_B;
    int r = read_stage(STRD);
    if (dst_strd) {
        if (r <= 0) {
            copy_bytes(ar_stage, ar_set, SET_B);
            copy_bytes(ar_stage + SET_B, ar_sav, SET_B);
        }
        copy_bytes(stage, set_at(c), 4 * PART_B);
        copy_bytes(stage + SET_B, sav_at(c), 4 * PART_B);
        write_stage(STRD);
    } else if (r > 0) {
        copy_bytes(set_at(c), stage, 4 * PART_B);
        copy_bytes(sav_at(c), stage + SET_B, 4 * PART_B);
        for (unsigned k = 0; k < 4 * AR_TRACKS; k++) {
            ar_sane(&ar_set[c][k]);
            ar_sane(&ar_sav[c][k]);
        }
        ar_dirty = 1;
        ar_changed();
        save();
    }
}

/* A Part of the bank the pages show, as stock's Part gestures take it. */
static int part_ctx(unsigned part) {
    int32_t c = ar_ctx_ui();
    return c >= 0 && c < AR_CTX && part < 4 ? (int)((c & ~3) | part) : -1;
}

static void put(int c, const uint8_t *from) {
    copy_bytes(set_at((unsigned)c), from, PART_B);
    ar_dirty = 1;
    ar_changed();
}

void ar_part_saved(unsigned part) {
    int c = part_ctx(part);
    if (c < 0) return;
    copy_bytes(sav_at((unsigned)c), set_at((unsigned)c), PART_B);
    ar_dirty = 1;
}

void ar_part_reload(unsigned part) {
    int c = part_ctx(part);
    if (c >= 0) put(c, sav_at((unsigned)c));
}

void ar_part_copy(unsigned part) {
    int c = part_ctx(part);
    if (c >= 0) copy_bytes(ar_clip, set_at((unsigned)c), PART_B);
}

void ar_part_snap(unsigned part) {
    int c = part_ctx(part);
    if (c >= 0) copy_bytes(ar_undo, set_at((unsigned)c), PART_B);
}

void ar_part_paste(unsigned part, uint32_t from) {
    int c = part_ctx(part);
    if (c >= 0 && (from == CLIP || from == UNDO)) put(c, from == CLIP ? ar_clip : ar_undo);
}

void ar_part_clear(unsigned part) {
    int c = part_ctx(part);
    if (c < 0) return;
    clear_bytes(set_at((unsigned)c), PART_B);
    ar_dirty = 1;
    ar_changed();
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
    if (!ar_nowrite && !ar_dirty) file_copy(STRD, WORK);
}
void ar_st_preload_post(void) {
    if (file_copy(WORK, STRD) >= 0) load();
    else ar_st_newproj();
}
void ar_answer(unsigned answer) {
    if (!answer) return;
    if (answer == 2) ar_backup = 1;
    ar_nowrite = 0;
    ar_dirty = 1;
}
