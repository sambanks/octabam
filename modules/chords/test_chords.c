/* Host tests for the CHORDS FACTORY engine (run by verify.py). No firmware. */
#include <stdio.h>
#include <string.h>
#include "chords.h"

static int failures, checks;
#define CHECK(cond, ...) do { ++checks; if (!(cond)) { ++failures; \
    printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

enum { IONIAN = 0xab5, AEOLIAN = 0x5ad };

static unsigned type_of(const char *name) {
    for (unsigned t = 0; t < ch_ntypes; t++)
        if (!strcmp(ch_types[t].name, name)) return t;
    printf("no type %s\n", name);
    return 0;
}

static ChVoicing V(unsigned n, unsigned a, unsigned b, unsigned c, unsigned d) {
    ChVoicing v = {(uint8_t)n, {(uint8_t)a, (uint8_t)b, (uint8_t)c, (uint8_t)d}};
    for (unsigned k = n; k < CH_VOICES; k++) v.note[k] = CH_NONE;
    return v;
}

static int same(const ChVoicing *a, const ChVoicing *b) {
    return a->n == b->n && !memcmp(a->note, b->note, a->n);
}

static unsigned T(const char *name) { return 1u + CH_SHAPES + type_of(name); }
enum { S135 = 1, S1357, S1359, S15, S125, S145, S1356, S1379, S1457 };

static void is(int32_t scale, unsigned note, unsigned shape, unsigned voice, ChVoicing want, const char *what) {
    ChVoicing v;
    ch_chord(scale, note, shape, voice, &v);
    CHECK(same(&v, &want), "%s: %u notes %u %u %u %u", what, v.n, v.note[0], v.note[1], v.note[2], v.note[3]);
}

/* The scale's chords, the types, the styles and the bass. */
static void test_shapes(void) {
    int32_t c = IONIAN << 4, am = AEOLIAN << 4 | 9;
    is(c, 60, S135, 0, V(3, 60, 64, 67, 0), "C in C major");
    is(c, 62, S135, 0, V(3, 62, 65, 69, 0), "D is minor");
    is(c, 71, S1357, 0, V(4, 71, 74, 77, 81), "B half diminished");
    is(c, 67, S1357, 0, V(4, 67, 71, 74, 77), "G7");
    is(c, 60, S1359, 0, V(4, 60, 64, 67, 74), "the ninth over the octave");
    is(c, 61, S135, 0, V(3, 61, 64, 67, 0), "a note off the scale: the chord of the one below, itself kept");
    is(c, 60, S135, CH_CNTR, V(3, 55, 60, 64, 0), "round the root");
    is(c, 60, S135, CH_SPRD, V(3, 60, 67, 76, 0), "spread");
    is(c, 60, S135, 1 << 4, V(4, 48, 60, 64, 67), "the root below as well");
    is(c, 60, S1357, 2 << 4, V(4, 36, 64, 67, 71), "four notes: the root moved down");
    is(am, 57, S135, 0, V(3, 57, 60, 64, 0), "A minor");
    is(am, 59, S135, 0, V(3, 59, 62, 65, 0), "B diminished in A minor");
    is(-1, 60, S135, 0, V(3, 60, 64, 67, 0), "no scale: a scale's shape is its major type");
    is(-1, 62, T("m7"), 0, V(4, 62, 65, 69, 72), "Dm7");
    is(c, 62, T(""), 0, V(3, 62, 66, 69, 0), "a type stays itself in a scale");
    is(c, 60, 0, 0, V(0, 0, 0, 0, 0), "OFF");
    is(c, 2, S135, 1 << 4, V(4, 2, 14, 17, 21), "up into range");
    is(0xfff << 4, 60, S135, 0, V(3, 60, 64, 67, 0), "twelve notes are no scale to build on");
    CHECK(ch_scaled(0x295 << 4) && !ch_scaled(0x91 << 4) && !ch_scaled(-1), "five to nine notes");
    CHECK(ch_degree(c, 65) == 3 && ch_degree(c, 66) == -1 && ch_degree_pc(am, 2) == 0, "degrees");
    for (unsigned s = 1; s <= CH_SHAPES; s++)
        CHECK(ch_shape_as(ch_shape_as(s, 0), 1) == s, "shape %u through its type and back", s);
    for (unsigned s = 0; s < CH_SHAPE_N; s++)
        CHECK(!s == !ch_shape_as(s, 1) && ch_shape_as(s, 1) <= CH_SHAPES && (!s || ch_shape_as(s, 0) > CH_SHAPES),
              "shape %u has both forms", s);
}

/* Every shape, note, style and bass, in five scales: sorted, distinct, on the scale, and ch_made gives it back. */
static void test_made(void) {
    static const int32_t scales[] = {IONIAN << 4, AEOLIAN << 4 | 9, 0x295 << 4 | 7, 0x4db << 4 | 2, -1};
    for (unsigned c = 0; c < 5; c++)
        for (unsigned s = scales[c] < 0 ? 1 + CH_SHAPES : 1; s < (scales[c] < 0 ? CH_SHAPE_N : 1 + CH_SHAPES); s++)
            for (unsigned note = 48; note < 60; note++)
                for (unsigned voice = 0; voice < 64; voice++) {
                    if ((voice & 15) >= CH_STYLES) continue;
                    ChVoicing v, w;
                    ch_chord(scales[c], note, s, voice, &v);
                    CHECK(v.n >= 2 && v.n <= CH_VOICES, "scale %u shape %u: %u notes", c, s, v.n);
                    unsigned in = scales[c] >= 0 && ch_degree(scales[c], note) >= 0;
                    for (unsigned k = 0; k < v.n; k++) {
                        CHECK(!k || v.note[k] > v.note[k - 1], "ascending");
                        CHECK(!in || ch_degree(scales[c], v.note[k]) >= 0, "scale %u shape %u on %u: %u is on it", c, s,
                              note, v.note[k]);
                    }
                    ChMade m = {0, 0, 255};
                    CHECK(ch_made(scales[c], &v, &m), "scale %u shape %u on %u voice %x: made again", c, s, note, voice);
                    ch_chord(scales[c], m.root, m.shape, m.voice, &w);
                    CHECK(same(&v, &w), "and the same notes");
                    ChMade like = {0, (uint8_t)voice, (uint8_t)note};
                    CHECK(ch_made(scales[c], &v, &like) && like.voice == voice && like.root == note, "as it was made");
                }
    ChVoicing user = V(3, 60, 61, 62, 0);
    ChMade m = {0, 0, 255};
    CHECK(!ch_made(IONIAN << 4, &user, &m), "a cluster: nothing makes it");
}

static void test_names(void) {
    char s[CH_NAME];
    ChVoicing v;
    ch_chord(-1, 62, T("m7"), 0, &v);
    ch_name(&v, s);
    CHECK(!strcmp(s, "Dm7"), "Dm7: %s", s);
    ch_chord(-1, 66, T("madd9"), 0, &v);
    ch_name(&v, s);
    CHECK(!strcmp(s, "F#madd9"), "the longest name: %s", s);
    ch_chord(-1, 58, T("m7b5"), 0, &v);
    ch_name(&v, s);
    CHECK(!strcmp(s, "Bbm7b5"), "Bbm7b5: %s", s);
    v = V(3, 60, 61, 62, 0);
    ch_name(&v, s);
    CHECK(!strcmp(s, "?"), "a cluster: %s", s);
    v.n = 0;
    ch_name(&v, s);
    CHECK(!strcmp(s, "-"), "empty: %s", s);
    v = V(4, 57, 60, 64, 67);              /* A C E G: Am7 over A, C6 when C is the bass */
    ch_name(&v, s);
    CHECK(!strcmp(s, "Am7"), "the bass names it: %s", s);
    v = V(4, 60, 64, 67, 69);
    ch_name(&v, s);
    CHECK(!strcmp(s, "C6"), "the bass names it: %s", s);
}

static void test_keyboard(void) {
    ChVoicing v = V(0, 0, 0, 0, 0);
    CHECK(ch_toggle(&v, 67) && ch_toggle(&v, 60) && ch_toggle(&v, 64), "three keys in");
    ChVoicing w = V(3, 60, 64, 67, 0);
    CHECK(same(&v, &w), "kept sorted");
    CHECK(ch_toggle(&v, 64) && v.n == 2 && v.note[1] == 67 && v.note[2] == CH_NONE, "a key again: out");
    CHECK(ch_toggle(&v, 70) && ch_toggle(&v, 72) && !ch_toggle(&v, 74), "four voices at most");
}

static void test_slots(void) {
    ChSlot a;
    ch_slot_clear(&a);
    CHECK(!a.v.n && a.oct == 4 && a.degree == CH_NONE, "a cleared slot is empty");
}

static void test_file(void) {
    static ChSlot bank[CH_BANKS][CH_SLOTS], back[CH_BANKS][CH_SLOTS];
    static uint8_t buf[CH_FILE_B];
    CHECK(CH_FILE_B == 3584, "chords.work's payload: %d", (int)CH_FILE_B);
    for (unsigned b = 0; b < CH_BANKS; b++)
        for (unsigned i = 0; i < CH_SLOTS; i++) {
            ChSlot *s = &bank[b][i];
            ch_slot_clear(s);
            if (!((b + i) % 3)) continue;
            s->root = (uint8_t)(i % 12);
            s->type = (uint8_t)((b * 7 + i) % ch_ntypes);
            s->inv = (uint8_t)(i % 3);
            s->spread = (uint8_t)(b % CH_SPREADS);
            s->oct = (uint8_t)(3 + b % 4);
            s->lead = (uint8_t)(i % CH_LEADS);
            s->mode = (uint8_t)(i % CH_MODES);
            s->degree = (uint8_t)(i % 2 ? i % 7 : CH_NONE);
            s->flags = (uint8_t)(b & 1);
            ch_chord(-1, s->oct * 12u + s->root, 1u + CH_SHAPES + s->type, 0, &s->v);
        }
    ch_pack(bank, buf);
    memset(back, 0xa5, sizeof back);
    ch_unpack(buf, back);
    unsigned ok = 1;
    for (unsigned b = 0; b < CH_BANKS; b++)
        for (unsigned i = 0; i < CH_SLOTS; i++) ok &= !memcmp(&bank[b][i], &back[b][i], sizeof(ChSlot));
    CHECK(ok, "every slot of every bank back");
    uint8_t *p = buf + 1 + CH_VOICES;
    buf[0] = 9;                                 /* n past 4 */
    buf[CH_SLOT_B] = 2; buf[CH_SLOT_B + 1] = 70; buf[CH_SLOT_B + 2] = 60;    /* descending */
    buf[2 * CH_SLOT_B] = 1; buf[2 * CH_SLOT_B + 1] = 200;                    /* past 127 */
    p[3 * CH_SLOT_B + 1] = (uint8_t)ch_ntypes;                               /* no such type */
    p[4 * CH_SLOT_B + 6] = CH_MODES;                                         /* no such mode */
    ch_unpack(buf, back);
    for (unsigned i = 0; i < 5; i++)
        CHECK(!back[0][i].v.n && back[0][i].v.note[0] == CH_NONE && back[0][i].oct == 4, "bad slot %u is cleared", i);
}

int main(void) {
    test_shapes();
    test_made();
    test_names();
    test_keyboard();
    test_slots();
    test_file();
    printf("  CHORDS FACTORY engine: %d checks, %d failed\n", checks, failures);
    return failures != 0;
}
