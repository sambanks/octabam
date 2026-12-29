/* CHORDS FACTORY engine (chords.h). */
#include "chords.h"

const ChType ch_types[] = {
    {"",      3, {0, 4, 7}},
    {"m",     3, {0, 3, 7}},
    {"7",     4, {0, 4, 7, 10}},
    {"maj7",  4, {0, 4, 7, 11}},
    {"m7",    4, {0, 3, 7, 10}},
    {"m7b5",  4, {0, 3, 6, 10}},
    {"dim",   3, {0, 3, 6}},
    {"dim7",  4, {0, 3, 6, 9}},
    {"aug",   3, {0, 4, 8}},
    {"sus2",  3, {0, 2, 7}},
    {"sus4",  3, {0, 5, 7}},
    {"7sus4", 4, {0, 5, 7, 10}},
    {"6",     4, {0, 4, 7, 9}},
    {"m6",    4, {0, 3, 7, 9}},
    {"add9",  4, {0, 2, 4, 7}},
    {"madd9", 4, {0, 2, 3, 7}},
    {"mmaj7", 4, {0, 3, 7, 11}},
    {"9",     4, {0, 2, 4, 10}},
    {"m9",    4, {0, 2, 3, 10}},
    {"maj9",  4, {0, 2, 4, 11}},
    {"5",     2, {0, 7}},
};
const unsigned ch_ntypes = sizeof ch_types / sizeof ch_types[0];

static const char *const roots[12] = {"C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"};

static void sort(uint8_t *a, unsigned n) {
    for (unsigned i = 1; i < n; i++)
        for (unsigned j = i; j && a[j - 1] > a[j]; j--) {
            uint8_t t = a[j];
            a[j] = a[j - 1];
            a[j - 1] = t;
        }
}

static unsigned type_mask(unsigned root, unsigned type) {
    unsigned m = 0;
    for (unsigned k = 0; k < ch_types[type].n; k++) m |= 1u << ((root + ch_types[type].pc[k]) % 12);
    return m;
}

/* The scale's notes over its tonic; how many. */
static unsigned scale_steps(int32_t scale, uint8_t steps[12]) {
    unsigned n = 0;
    if (scale >= 0)
        for (unsigned d = 0; d < 12; d++)
            if (scale >> (4 + d) & 1) steps[n++] = (uint8_t)d;
    return n;
}

unsigned ch_degrees(int32_t scale) {
    uint8_t steps[12];
    unsigned n = scale_steps(scale, steps);
    return n >= 5 && n <= 9 ? n : 0;
}

unsigned ch_scaled(int32_t scale) {
    return ch_degrees(scale) != 0;
}

static unsigned over_tonic(int32_t scale, int note) {
    return (unsigned)(note + 132 - (scale & 15)) % 12;
}

int ch_degree(int32_t scale, unsigned note) {
    uint8_t steps[12];
    unsigned n = scale_steps(scale, steps), d = over_tonic(scale, (int)note);
    for (unsigned i = 0; i < n; i++)
        if (steps[i] == d) return (int)i;
    return -1;
}

unsigned ch_degree_pc(int32_t scale, unsigned degree) {
    uint8_t steps[12];
    unsigned n = scale_steps(scale, steps);
    return n ? (steps[degree % n] + (scale & 15)) % 12u : 0;
}

int ch_snap(int32_t scale, int note) {
    for (int d = 0; scale >= 0 && d < 12; d++) {
        if (ch_degree(scale, (unsigned)(note - d + 12)) >= 0) return note - d;
        if (ch_degree(scale, (unsigned)(note + d)) >= 0) return note + d;
    }
    return note;
}

const char *const ch_shape_names[CH_SHAPES] = {"135", "1357", "1359", "15", "125", "145", "1356", "1379", "1457"};
static const struct { uint8_t n, at[CH_VOICES], type; } shapes[CH_SHAPES] = {   /* scale steps over the root; its type */
    {3, {0, 2, 4}, 0}, {4, {0, 2, 4, 6}, 3}, {4, {0, 2, 4, 8}, 14}, {2, {0, 4}, 20}, {3, {0, 1, 4}, 9},
    {3, {0, 3, 4}, 10}, {4, {0, 2, 4, 5}, 12}, {4, {0, 2, 6, 8}, 19}, {4, {0, 3, 4, 6}, 11},
};
static const uint8_t type_shape[CH_TYPES] = {1, 1, 2, 2, 2, 2, 1, 2, 1, 5, 6, 9, 7, 7, 3, 3, 2, 8, 8, 8, 4};
_Static_assert(sizeof ch_types / sizeof ch_types[0] == CH_TYPES, "a shape for every type");

unsigned ch_shape_as(unsigned shape, unsigned scaled) {
    if (!shape || shape >= CH_SHAPE_N) return 0;
    if (scaled) return shape <= CH_SHAPES ? shape : type_shape[shape - 1 - CH_SHAPES];
    return shape <= CH_SHAPES ? 1u + CH_SHAPES + shapes[shape - 1].type : shape;
}

unsigned ch_shape(int32_t scale, int note, unsigned shape, unsigned voice, int8_t iv[CH_VOICES]) {
    uint8_t steps[12];
    int x[CH_VOICES];
    unsigned len = scale_steps(scale, steps), scaled = len >= 5 && len <= 9, n;
    unsigned style = voice & 15, bass = voice >> 4 & 3;
    if (!shape || shape >= CH_SHAPE_N) return 0;
    if (scaled && shape <= CH_SHAPES) {
        unsigned d = over_tonic(scale, note), i = 0;
        int near = 99;
        for (unsigned k = 0; k <= len; k++) {           /* the nearest step, the lower of two; len: the octave's tonic */
            int off = (k < len ? steps[k] : 12) - (int)d;
            if ((off < 0 ? -off : off) < (near < 0 ? -near : near)) near = off, i = k;
        }
        int root = i < len ? steps[i] : 12;
        n = shapes[shape - 1].n;
        for (unsigned k = 0; k < n; k++) {
            unsigned at = i + shapes[shape - 1].at[k], oct = 0;
            while (at >= len) at -= len, oct += 12;
            x[k] = steps[at] + (int)oct - root + near;
        }
    } else {
        const ChType *t = &ch_types[ch_shape_as(shape, 0) - 1 - CH_SHAPES];
        n = t->n;
        for (unsigned k = 0; k < n; k++) x[k] = t->pc[k];
    }
    x[0] = 0;
    for (unsigned k = 1; k < n; k++) {
        if (style == CH_CNTR) while (x[k] > 6) x[k] -= 12;
        if (style == CH_SPRD && k & 1) x[k] += 12;
    }
    if (bass) {
        unsigned at = n < CH_VOICES ? n++ : 0;
        x[at] = -12 * (int)bass;
    }
    for (unsigned i = 1; i < n; i++)
        for (unsigned j = i; j && x[j - 1] > x[j]; j--) {
            int t = x[j];
            x[j] = x[j - 1];
            x[j - 1] = t;
        }
    unsigned m = 0;                                     /* two on one note sound once */
    for (unsigned k = 0; k < n; k++)
        if (!m || iv[m - 1] != x[k]) iv[m++] = (int8_t)x[k];
    return m;
}

void ch_chord(int32_t scale, unsigned note, unsigned shape, unsigned voice, ChVoicing *out) {
    int8_t iv[CH_VOICES];
    unsigned n = ch_shape(scale, (int)note, shape, voice, iv);
    int shift = 0;
    if (n) {
        while ((int)note + iv[0] + shift < 0) shift += 12;
        while ((int)note + iv[n - 1] + shift > 127) shift -= 12;
    }
    out->n = (uint8_t)n;
    for (unsigned k = 0; k < CH_VOICES; k++) out->note[k] = k < n ? (uint8_t)((int)note + iv[k] + shift) : CH_NONE;
}

static unsigned makes(int32_t scale, const ChVoicing *v, unsigned shape, unsigned voice, unsigned root) {
    ChVoicing c;
    ch_chord(scale, root, shape, voice, &c);
    if (c.n != v->n) return 0;
    for (unsigned k = 0; k < c.n; k++)
        if (c.note[k] != v->note[k]) return 0;
    return 1;
}

/* A shape of the scale's (or a type) on this root in this voice. */
static unsigned shape_of(int32_t scale, const ChVoicing *v, ChMade *m, unsigned voice, unsigned root) {
    unsigned from = ch_scaled(scale) ? 1 : 1 + CH_SHAPES;
    for (unsigned s = from; s < CH_SHAPE_N; s++)
        if (makes(scale, v, s, voice, root)) {
            m->shape = (uint8_t)s;
            m->voice = (uint8_t)voice;
            m->root = (uint8_t)root;
            return 1;
        }
    return 0;
}

unsigned ch_made(int32_t scale, const ChVoicing *v, ChMade *m) {
    if (!v->n) return 0;
    if (m->root < 128 && shape_of(scale, v, m, m->voice, m->root)) return 1;
    for (unsigned bass = 0; bass < CH_BASSES; bass++)
        for (unsigned style = 0; style < CH_STYLES; style++)
            for (unsigned k = 0; k < (bass ? 1u : v->n); k++) {     /* the bass is the root's own note */
                unsigned root = v->note[k] + 12 * bass;
                if (root < 128 && shape_of(scale, v, m, style | bass << 4, root)) return 1;
            }
    return 0;
}

unsigned ch_identify(const ChVoicing *v, unsigned *root, unsigned *type) {
    if (!v->n) return 0;
    unsigned mask = 0;
    for (unsigned k = 0; k < v->n; k++) mask |= 1u << (v->note[k] % 12);
    unsigned bass = v->note[0] % 12;
    for (unsigned pass = 0; pass < 2; pass++)       /* the bass as root first, then any */
        for (unsigned t = 0; t < ch_ntypes; t++)
            for (unsigned r = 0; r < 12; r++) {
                if ((pass == 0) != (r == bass) || !(mask >> r & 1)) continue;
                if (type_mask(r, t) == mask) {
                    *root = r;
                    *type = t;
                    return 1;
                }
            }
    return 0;
}

void ch_name(const ChVoicing *v, char out[CH_NAME]) {
    unsigned root, type, k = 0;
    if (!v->n) { out[0] = '-'; out[1] = 0; return; }
    if (!ch_identify(v, &root, &type)) { out[0] = '?'; out[1] = 0; return; }
    for (const char *p = roots[root]; *p; p++) out[k++] = *p;
    for (const char *p = ch_types[type].name; *p && k < CH_NAME - 1; p++) out[k++] = *p;
    out[k] = 0;
}

unsigned ch_toggle(ChVoicing *v, unsigned note) {
    for (unsigned k = 0; k < v->n; k++)
        if (v->note[k] == note) {
            for (unsigned j = k + 1; j < v->n; j++) v->note[j - 1] = v->note[j];
            v->note[--v->n] = CH_NONE;
            return 1;
        }
    if (v->n >= CH_VOICES || note > 127) return 0;
    v->note[v->n++] = (uint8_t)note;
    sort(v->note, v->n);
    return 1;
}

void ch_slot_clear(ChSlot *s) {
    s->v.n = 0;
    for (unsigned k = 0; k < CH_VOICES; k++) s->v.note[k] = CH_NONE;
    s->root = 0;
    s->type = 0;
    s->inv = 0;
    s->spread = 0;
    s->oct = 4;
    s->lead = 0;
    s->mode = 0;
    s->degree = CH_NONE;
    s->flags = 0;
}

void ch_pack(const ChSlot bank[CH_BANKS][CH_SLOTS], uint8_t out[CH_FILE_B]) {
    for (unsigned b = 0; b < CH_BANKS; b++)
        for (unsigned i = 0; i < CH_SLOTS; i++) {
            const ChSlot *s = &bank[b][i];
            uint8_t *o = out + (b * CH_SLOTS + i) * CH_SLOT_B;
            o[0] = s->v.n;
            for (unsigned k = 0; k < CH_VOICES; k++) o[1 + k] = s->v.note[k];
            o += 1 + CH_VOICES;
            o[0] = s->root; o[1] = s->type; o[2] = s->inv; o[3] = s->spread; o[4] = s->oct;
            o[5] = s->lead; o[6] = s->mode; o[7] = s->degree; o[8] = s->flags;
        }
}

void ch_unpack(const uint8_t in[CH_FILE_B], ChSlot bank[CH_BANKS][CH_SLOTS]) {
    for (unsigned b = 0; b < CH_BANKS; b++)
        for (unsigned i = 0; i < CH_SLOTS; i++) {
            const uint8_t *r = in + (b * CH_SLOTS + i) * CH_SLOT_B, *p = r + 1 + CH_VOICES;
            ChSlot *s = &bank[b][i];
            unsigned ok = r[0] <= CH_VOICES && p[0] < 12 && p[1] < ch_ntypes && p[2] < CH_VOICES
                       && p[3] < CH_SPREADS && p[4] <= CH_OCT_MAX && p[5] < CH_LEADS && p[6] < CH_MODES
                       && (p[7] < 7 || p[7] == CH_NONE) && p[8] <= 1;
            for (unsigned k = 0; ok && k < r[0]; k++)
                ok = r[1 + k] <= 127 && (!k || r[1 + k] > r[k]);
            ch_slot_clear(s);
            if (!ok) continue;
            s->v.n = r[0];
            for (unsigned k = 0; k < s->v.n; k++) s->v.note[k] = r[1 + k];
            s->root = p[0]; s->type = p[1]; s->inv = p[2]; s->spread = p[3]; s->oct = p[4];
            s->lead = p[5]; s->mode = p[6]; s->degree = p[7]; s->flags = p[8];
        }
}
