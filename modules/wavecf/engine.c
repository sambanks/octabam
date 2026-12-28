/* WAVE engine; see engine.h for the formats and the licence. */
#include "engine.h"

#include "fx.h"

enum { IDLE, ATTACK, SUSTAIN, RELEASE };

#define ONE27 (1 << 27)
#define ATK_TGT_Q27 135559905
#define REL_TARGET (-1342177)          /* -0.01, Q27 */
#define POS_SLEW 8                     /* the position closes 1/256 of the gap a sample */

void eng_init(Engine *e, const int16_t *table, int32_t atk_d0, int32_t rel_d0)
{
    int32_t *p = (int32_t *)e;
    for (unsigned i = 0; i < sizeof(Engine) / 4; ++i) p[i] = 0;
    e->table = table;
    e->atk_d0 = atk_d0;
    e->rel_d0 = rel_d0;
    e->glide = 1 << 28;                    /* 1/8 a call: about 3 ms */
    e->fps = 345;                          /* 120 BPM at 1x until a step has been timed */
    e->last_step = -1;
}

void eng_adsr(Engine *e, int32_t atk_d0, int32_t rel_d0)
{
    e->atk_d0 = atk_d0;
    e->rel_d0 = rel_d0;
}

void eng_setup(Engine *e, int32_t lfo_amp, uint32_t lfo_inc, int32_t drive, int32_t makeup, int32_t poly, int32_t tune_off)
{
    e->lfo_amp = lfo_amp;
    e->lfo_inc = lfo_inc;
    e->drive = drive;
    e->makeup = makeup;
    e->poly = poly;
    e->tune_off = tune_off;
}

/* a triangle, Q30, -1 .. 1 */
static inline int32_t tri30(uint32_t ph)
{
    int32_t s = (int32_t)(ph ^ 0x80000000u);
    return (s ^ (s >> 31)) - (1 << 30);
}

/* 2^x for |x| <= 1/6 (x Q30), cubic, result Q30 */
static inline int32_t exp2_30(int32_t x)
{
    int32_t y = mul(x, 1488522236);                /* x ln2, Q30 */
    int32_t y2 = mul(y, y);                        /* y^2 / 2, Q30 */
    int32_t y3 = mul(y2, y);                       /* y^3, Q28 */
    return (1 << 30) + y + y2 + mul(y3, 1431655765);   /* + y^3 / 6, Q30 */
}

void eng_pos(Engine *e, int32_t pos)
{
    if (pos < 0) pos = 0;
    if (pos > POS_MAX) pos = POS_MAX;
    e->pos_tgt = pos;
}

void eng_on(Engine *e, int v, uint32_t inc, int32_t gain)
{
    Voice *p = &e->v[v];
    p->inc_tgt = inc;
    if (p->mode == IDLE) p->inc = inc;      /* a silent voice starts at its pitch; a sounding one glides to it */
    p->gain = gain;
    p->gate = 1;
    p->gate_prev = 0;           /* a rising edge for the next render, also on a sounding voice */
}

void eng_off(Engine *e, int v)
{
    e->v[v].gate = 0;
}

/* 1 / n, Q31, for the per-call ramps (n <= 16 samples a call) */
static const int32_t rcp[17] = {0, 0x7fffffff, 1073741824, 715827882, 536870912, 429496729, 357913941, 306783378,
                                268435456, 238609294, 214748364, 195225786, 178956970, 165191049, 153391689,
                                143165576, 134217728};

/* One voice into out[0..n): the frame cur alone (the position on a frame) or cur and nxt mixed by fa (Q31).
 * Sample k reads the phase before its step and plays at ge + (k + 1) dge: (a1 << 12) + (fr (a2 - a1) >> 2),
 * the frames' mix, then out += (s x ge) >> 31.  On the ColdFire the loops are written out by hand: the
 * compiler kept the count and fa on the stack and read the EMAC right after each mac. */
#ifdef __mcoldfire__
static void run1(const int16_t *cur, int32_t *o, uint32_t ph, uint32_t inc, int32_t ge, int32_t dge, int n)
{
    __asm__ volatile(
        "1:\n\t"
        "move.l  %2,%%d5\n\t"
        "moveq   #22,%%d6\n\t"
        "lsr.l   %%d6,%%d5\n\t"            /* j */
        "move.l  %2,%%d7\n\t"
        "lsr.l   #8,%%d7\n\t"
        "and.l   #0x3fff,%%d7\n\t"         /* fr */
        "mvs.w   (%0,%%d5.l*2),%%d6\n\t"   /* a1 */
        "addq.l  #1,%%d5\n\t"
        "and.l   #1023,%%d5\n\t"
        "mvs.w   (%0,%%d5.l*2),%%d5\n\t"   /* a2 */
        "sub.l   %%d6,%%d5\n\t"
        "muls.l  %%d7,%%d5\n\t"
        "moveq   #12,%%d7\n\t"
        "asl.l   %%d7,%%d6\n\t"
        "asr.l   #2,%%d5\n\t"
        "add.l   %%d6,%%d5\n\t"            /* s */
        "add.l   %5,%4\n\t"                /* ge += dge */
        "mac.l   %%d5,%4,%%acc0\n\t"
        "add.l   %3,%2\n\t"                /* ph += inc, beside the mac */
        "movclr.l %%acc0,%%d5\n\t"
        "add.l   %%d5,(%1)+\n\t"
        "subq.l  #1,%6\n\t"
        "bne     1b\n\t"
        : "+a"(cur), "+a"(o), "+d"(ph), "+d"(inc), "+d"(ge), "+d"(dge), "+d"(n)
        :
        : "d5", "d6", "d7", "cc", "memory");
}

static void run2(const int16_t *cur, int32_t *o, uint32_t ph, uint32_t inc, int32_t ge, int32_t dge, int n, int32_t fa)
{
    const int16_t *nxt = cur + FLEN;
    __asm__ volatile(
        "1:\n\t"
        "move.l  %2,%%d5\n\t"
        "moveq   #22,%%d6\n\t"
        "lsr.l   %%d6,%%d5\n\t"            /* j */
        "move.l  %%d5,%%a0\n\t"
        "addq.l  #1,%%d5\n\t"
        "and.l   #1023,%%d5\n\t"           /* j + 1 */
        "move.l  %2,%%d7\n\t"
        "lsr.l   #8,%%d7\n\t"
        "and.l   #0x3fff,%%d7\n\t"         /* fr */
        "mvs.w   (%0,%%a0.l*2),%%d6\n\t"   /* a1 */
        "mvs.w   (%0,%%d5.l*2),%%d4\n\t"   /* a2 */
        "sub.l   %%d6,%%d4\n\t"
        "muls.l  %%d7,%%d4\n\t"
        "asr.l   #2,%%d4\n\t"
        "moveq   #12,%%d3\n\t"
        "asl.l   %%d3,%%d6\n\t"
        "add.l   %%d6,%%d4\n\t"            /* a */
        "mvs.w   (%8,%%a0.l*2),%%d6\n\t"   /* b1 */
        "mvs.w   (%8,%%d5.l*2),%%d5\n\t"   /* b2 */
        "sub.l   %%d6,%%d5\n\t"
        "muls.l  %%d7,%%d5\n\t"
        "asr.l   #2,%%d5\n\t"
        "asl.l   %%d3,%%d6\n\t"
        "add.l   %%d6,%%d5\n\t"            /* b */
        "sub.l   %%d4,%%d5\n\t"
        "mac.l   %%d5,%7,%%acc0\n\t"       /* (b - a) fa */
        "add.l   %5,%4\n\t"                /* ge += dge */
        "add.l   %3,%2\n\t"                /* ph += inc */
        "movclr.l %%acc0,%%d5\n\t"
        "add.l   %%d5,%%d4\n\t"            /* s */
        "mac.l   %%d4,%4,%%acc0\n\t"
        "subq.l  #1,%6\n\t"
        "movclr.l %%acc0,%%d5\n\t"
        "add.l   %%d5,(%1)+\n\t"
        "tst.l   %6\n\t"
        "bne     1b\n\t"
        : "+a"(cur), "+a"(o), "+d"(ph), "+a"(inc), "+d"(ge), "+a"(dge), "+d"(n)
        : "a"(fa), "a"(nxt)
        : "d3", "d4", "d5", "d6", "d7", "a0", "cc", "memory");
}
#else
static void run1(const int16_t *cur, int32_t *o, uint32_t ph, uint32_t inc, int32_t ge, int32_t dge, int n)
{
    for (; n > 0; --n) {
        int j = ph >> 22;
        int32_t fr = (ph >> 8) & 0x3fff;
        int32_t a1 = cur[j], a2 = cur[(j + 1) & (FLEN - 1)];
        int32_t s = (a1 << 12) + ((fr * (a2 - a1)) >> 2);
        ph += inc;
        ge += dge;
        *o++ += mul(s, ge);
    }
}

static void run2(const int16_t *cur, int32_t *o, uint32_t ph, uint32_t inc, int32_t ge, int32_t dge, int n, int32_t fa)
{
    const int16_t *nxt = cur + FLEN;
    for (; n > 0; --n) {
        int j = ph >> 22, j1 = (j + 1) & (FLEN - 1);
        int32_t fr = (ph >> 8) & 0x3fff;
        int32_t a1 = cur[j], a2 = cur[j1], b1 = nxt[j], b2 = nxt[j1];
        int32_t a = (a1 << 12) + ((fr * (a2 - a1)) >> 2);
        int32_t b = (b1 << 12) + ((fr * (b2 - b1)) >> 2);
        int32_t s = a + mul(b - a, fa);
        ph += inc;
        ge += dge;
        *o++ += mul(s, ge);
    }
}
#endif

static void render(Engine *e, int32_t *out, int n)
{
    /* the pitch LFO, once a call: +-2 semitones at full depth (CHOMPI's pitchLfo, 2^(lfo * 2 / 12)) */
    /* and the pitch bend, in octaves, added to it */
    int32_t pmul = 1 << 30;
    if (e->lfo_amp || e->bend) {
        int32_t oct = e->bend;
        if (e->lfo_amp) {
            int32_t pl = mul(tri30(e->lfo_ph), e->lfo_amp);
            oct += mul(pl, 357913941);             /* x 1/6 */
            e->lfo_ph += e->lfo_inc * (uint32_t)n;
        }
        pmul = exp2_30(oct);
    }
    for (int k = 0; k < NV; ++k) {
        Voice *v = &e->v[k];
        v->inc += (uint32_t)mul((int32_t)v->inc_tgt - (int32_t)v->inc, e->glide);   /* the glide to the new pitch, a step a call */
        v->incm = pmul == (1 << 30) ? v->inc : (uint32_t)(mul((int32_t)v->inc, pmul) << 1);
    }

    int32_t g = e->amp_cur, tgt = e->amp_tgt, dg = 0;
    if (g == 0 && tgt == 0) {                       /* the AMP is closed: silence, and none of the voices' work */
        for (int i = 0; i < n; ++i) out[i] = 0;
        return;
    }
    if (tgt != g) dg = (tgt - g) / n;               /* a linear ramp across this call */

    /* control rate: the position slews per sample as before, but the call plays at where it ends */
    int32_t pos = e->pos, ptgt = e->pos_tgt;
    for (int i = 0; i < n; ++i) pos += (ptgt - pos) >> POS_SLEW;
    e->pos = pos;
    const int16_t *cur = e->table + (pos >> 16) * FLEN;
    int32_t fa = (pos & 0xffff) << 15;                         /* Q31 */
    int32_t rn = rcp[n];

    for (int i = 0; i < n; ++i) out[i] = 0;
    Voice *v = e->v;
    for (int k = 0; k < NV; ++k, ++v) {
        /* Adsr::Process: the gate only changes between calls, so its edges are a call's */
        int32_t gt = v->gate;
        if (gt && !v->gate_prev) v->mode = ATTACK;
        else if (!gt && v->gate_prev) v->mode = RELEASE;
        v->gate_prev = gt;
        int32_t mode = v->mode, env0 = v->env, env = env0;
        if (mode == IDLE) continue;
        if (mode == ATTACK) {
            for (int i = 0; i < n; ++i) {
                env += mul(e->atk_d0, ATK_TGT_Q27 - env);
                if (env > ONE27) { env = ONE27; mode = SUSTAIN; break; }
            }
        } else if (mode == RELEASE) {
            for (int i = 0; i < n; ++i) {
                env += mul(e->rel_d0, REL_TARGET - env);
                if (env < 0) { env = 0; mode = IDLE; break; }
            }
        }
        v->env = env;
        v->mode = mode;
        /* gain x envelope, Q31 at 1.0 x 1.0, a linear ramp across the call to where the envelope ends */
        int32_t ge0 = mul(v->gain, env0) << 4, ge1 = mul(v->gain, env) << 4;
        int32_t dge = mul(ge1 - ge0, rn), ge = ge0;
        uint32_t ph = v->phase, inc = v->incm;
        v->phase = ph + inc * (uint32_t)n;
        if (fa == 0) run1(cur, out, ph, inc, ge, dge, n);
        else run2(cur, out, ph, inc, ge, dge, n, fa);
    }

    for (int i = 0; i < n; ++i) {
        int32_t sum = out[i];                                  /* Q27 */
        if (e->drive) {                                        /* COMP: drive into the cubic soft clip y = x - x^3 / 3 */
            int32_t t = mul(sum, e->drive);                    /* Q22 */
            if (t > (1 << 22)) t = 1 << 22;
            if (t < -(1 << 22)) t = -(1 << 22);
            t <<= 8;                                           /* Q30 */
            int32_t t3 = mul(mul(t, t), t);                    /* Q28 */
            int32_t y = t - (mul(t3, 715827883) << 2);         /* Q30 */
            sum = mul(y, e->makeup);                           /* Q27 */
        }
        g += dg;
        out[i] = mul(sum, g) << 1;                             /* the AMP level, Q30 */
    }
    e->amp_cur = tgt;
}

/* the machine's calls ship at most 16 samples; a longer one (the tests) is played as calls of 16 */
void eng_render(Engine *e, int32_t *out, int n)
{
    for (; n > 16; n -= 16, out += 16) render(e, out, 16);
    if (n > 0) render(e, out, n);
}
