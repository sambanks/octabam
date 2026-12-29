/* MACHINE ARP's settings in the project: arp.work, and what the stock Part and bank gestures do to them. As LFO
 * PHASE SMOOTH's lfophs.work: ar_set is the working Parts, ar_sav the saved ones.
 *
 * The file (STORE client, docs/specs/STORE.md): 'ARPM', version 2, payload length 2 x SET_B, CRC-32; then ar_set, then
 * ar_sav. arp.strd is its copy at SAVE PROJECT. Version 1 (eight bytes a machine track, its own scale among them) is read
 * into it. With KITS a Kit's record holds an ArPart too (ar_kit_*). */
#include "ot_stock.h"
#include "arp.h"
#include "../chords/chords.h"

enum { PART_B = (int)sizeof(ArPart), SET_B = AR_CTX * PART_B, FILE_B = 2 * SET_B };
_Static_assert(sizeof(ArPart) == 324 && sizeof(ChSlot) == AR_SLOT_B, "arp.work and KITS' NTSZ");
enum { MAGIC = 0x4152504du, VERSION = 2u, V1_PART = 64, V1_B = 2 * AR_CTX * V1_PART };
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

extern ChSlot ch_bank[16][16];                              /* CHORDS FACTORY: the banks' saved chords (chords.work) */
extern uint8_t ar_clip[PART_B], ar_undo[PART_B];
DATA uint8_t ar_dirty = 0; DATA uint8_t ar_nowrite = 0, ar_backup = 0;

static uint8_t *set_at(unsigned c) { return (uint8_t *)&ar_set[c]; }
static uint8_t *sav_at(unsigned c) { return (uint8_t *)&ar_sav[c]; }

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

void ar_defaults(ArSet *a) {
    if (a->range) return;
    a->speed = 2;
    a->range = 1;
    a->nlen = 8;
}

static void sane_chord(ArMidi *m) {
    if (m->shape >= AR_CODES || (m->shape >= CH_SHAPE_N && m->shape < AR_SAVED)) m->shape = 0;
    if ((m->voice & 15) >= CH_STYLES || m->voice >> 4 >= CH_BASSES) m->voice = 0;
    m->flags &= AR_F_OFF | AR_F_STAY | AR_F_LATCH;
}

/* Every setting in its range; what was never set stays zero, as a Kit from before has it. */
static void sane(ArPart *p) {
    for (unsigned t = 0; t < AR_TRACKS; t++) {
        ArSet *a = &p->a[t];
        if (a->mode >= AR_MODES || a->speed >= AR_SPEEDS || a->range > AR_RANGE || a->nlen > AR_NLEN || !a->nlen != !a->range)
            a->mode = a->speed = a->range = a->nlen = 0;
        if (a->tran > AR_TRAN || a->tran < -AR_TRAN) a->tran = 0;
        if (a->mode) ar_defaults(a);
        sane_chord((ArMidi *)&a->shape);
        sane_chord(&p->m[t]);
    }
    p->own = p->own == 1;
    for (unsigned k = 0; k < 16; k++) {
        ChSlot *c = (ChSlot *)p->slot[k];
        unsigned ok = c->v.n <= CH_VOICES && c->root < 12 && c->type < CH_TYPES && c->oct <= CH_OCT_MAX;
        for (unsigned v = 0; ok && v < c->v.n; v++) ok = c->v.note[v] < 128 && (!v || c->v.note[v] > c->v.note[v - 1]);
        if (p->own && !ok) ch_slot_clear(c);
        if (!p->own) clear_bytes(c, sizeof *c);
    }
}

const uint8_t *ar_slots(unsigned c) {
    return ar_set[c].own ? ar_set[c].slot[0] : (const uint8_t *)ch_bank[c >> 2];
}

/* CHORDS writes a saved chord: the Part's own from now, the bank's to begin with. */
uint8_t *ar_slots_edit(void) {
    ArPart *p = &ar_set[ar_ctx_ui() & 63];
    if (!p->own) {
        copy_bytes(p->slot, ch_bank[(ar_ctx_ui() & 63) >> 2], sizeof p->slot);
        p->own = 1;
    }
    ar_dirty = 1;
    return p->slot[0];
}

/* A Part that starts new: its placed notes stay where they are when the scale changes. */
static void start(ArPart *p) {
    clear_bytes(p, PART_B);
    for (unsigned t = 0; t < AR_TRACKS; t++) p->a[t].flags = p->m[t].flags = AR_F_STAY;
}

/* A machine chosen for audio track t of a Part (in memory, or its working copy): the track starts new. */
void ar_track_new(unsigned t) {
    int32_t c = ar_ctx_ui();
    if (c < 0 || c >= AR_CTX || t >= AR_TRACKS) return;
    clear_bytes(&ar_set[c].a[t], sizeof(ArSet));
    ar_set[c].a[t].flags = AR_F_STAY;
    ar_dirty = 1;
    ar_changed();
}

/* Version 1 in the stage -> version 2, from the end back: a machine's arp; its chord, WAVE's names for it, as the nearest
 * shape; and whether it had a scale. */
extern const int8_t wcf_chord[32][4];
static void from_v1(void) {
    for (unsigned k = 2 * AR_CTX; k--;) {
        uint8_t in[V1_PART];
        ArPart *p = (ArPart *)(ar_stage + k * PART_B);
        copy_bytes(in, ar_stage + k * V1_PART, V1_PART);
        clear_bytes(p, PART_B);
        for (unsigned t = 0; t < AR_TRACKS; t++) {
            const uint8_t *o = in + 8 * t;
            ArSet *a = &p->a[t];
            copy_bytes(a, o, 4);
            a->flags = o[5] == 1 ? AR_F_OFF : 0;
            if (o[4] >= AR_SAVED) a->shape = o[4];
            else if (o[4]) {
                ChVoicing v = {0, {0}};
                unsigned r, type, on = 0;
                for (unsigned i = 0; i < 4; i++) {      /* each note once: a second toggle would take the root out again */
                    unsigned n = (unsigned)wcf_chord[o[4]][i] % 12u;
                    if (!(on >> n & 1u)) ch_toggle(&v, 48u + n);
                    on |= 1u << n;
                }
                if (v.n > 1 && ch_identify(&v, &r, &type)) a->shape = (uint8_t)(1 + CH_SHAPES + type);
            }
        }
    }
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

/* 1 read into the stage, every value in its range; 0 no file, -1 one this cannot use. */
static int read_stage(const char *format) {
    uint32_t head[4], n = 0;
    ar_file_path(format, ar_path);
    if (ar_file_open(ar_path, "r") < 0) return 0;
    if (ar_file_read(head, sizeof head) == 1 && head[0] == MAGIC) {
        if (head[1] == VERSION && head[2] == FILE_B) n = FILE_B;
        else if (head[1] == 1 && head[2] == V1_B) n = V1_B;
    }
    unsigned good = n && ar_file_read(ar_stage, n) == 1;
    ar_file_close();
    if (!good || ar_file_crc(ar_stage, n) != head[3]) return -1;
    if (n == V1_B) from_v1();
    for (unsigned k = 0; k < 2 * AR_CTX; k++) sane((ArPart *)(ar_stage + k * PART_B));
    return 1;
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
    start(&ar_set[c]);
    ar_dirty = 1;
    ar_changed();
}

void ar_st_loadall_pre(void)  { load(); }
void ar_st_loadmask_pre(void) { load(); }
void ar_st_newproj(void) {
    ar_nowrite = 0;
    ar_backup = 0;
    fresh();
    for (unsigned c = 0; c < AR_CTX; c++) {
        start(&ar_set[c]);
        start(&ar_sav[c]);
    }
    ar_dirty = 1;
}
void ar_st_bankw_post(void) { save(); }
void ar_st_pstore_pre(void) { save(); }
void ar_st_pstore_post(void) {
    if (!ar_nowrite && !ar_dirty) file_copy(STRD, WORK);
}
void ar_st_preload_post(void) {
    if (file_copy(WORK, STRD) >= 0) load();
    else {
        ar_nowrite = ar_backup = 0;
        fresh();
    }
}
void ar_answer(unsigned answer) {
    if (!answer) return;
    if (answer == 2) ar_backup = 1;
    ar_nowrite = 0;
    ar_dirty = 1;
}

/* ---- a Kit's (KITS, hooks.s nt_kit_*): the block of its record, a Part ---- */
void ar_kit_put(ArPart *kit, unsigned c) {
    copy_bytes(kit, &ar_set[c & 63], PART_B);
}

void ar_kit_get(const ArPart *kit, unsigned c) {
    copy_bytes(&ar_set[c & 63], kit, PART_B);
    sane(&ar_set[c & 63]);
    copy_bytes(&ar_sav[c & 63], &ar_set[c & 63], PART_B);
    ar_dirty = 1;
    ar_changed();
}

unsigned ar_kit_eq(const ArPart *kit, unsigned c) {
    const uint8_t *a = (const uint8_t *)kit, *b = set_at(c & 63);
    for (unsigned k = 0; k < PART_B; k++) if (a[k] != b[k]) return 0;
    return 1;
}

/* Nothing set: a Part from before, or one that starts new. */
unsigned ar_kit_none(unsigned c) {
    const ArPart *p = &ar_set[c & 63];
    if (p->own) return 0;
    for (unsigned t = 0; t < AR_TRACKS; t++) {
        const ArSet *a = &p->a[t];
        const ArMidi *m = &p->m[t];
        if (a->mode | a->range | a->shape | a->voice | (a->flags & ~AR_F_STAY) | m->shape | m->voice | (m->flags & ~AR_F_STAY))
            return 0;
    }
    return 1;
}
