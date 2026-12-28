/* WAVE's note layer; see wcf.h.  Tables: wcf_data.c (tables.py). */
#include "wcf.h"
#include "fx.h"

extern const uint32_t wcf_base_inc;
extern const int32_t wcf_exp2[385];
extern const int32_t wcf_tc[128];
extern const int8_t wcf_chord[32][4];
extern const int32_t wcf_lfo[128];
extern const int32_t wcf_comp_drive[128];
extern const int32_t wcf_comp_makeup[128];
extern const int32_t wcf_glide[128];
extern const int32_t wcf_amp_atk[128];
extern const int32_t wcf_amp_rel[128];
extern const int32_t wcf_amp_hold[128];

/* 0.8 / n, Q31: four voices at the table amplitude sum to 0.36 at most */
static const int32_t gain_n[5] = {0, 1717986918, 858993459, 572662306, 429496730};

/* p (Q8 semitones above C3) moved to the nearest degree of the scale by whole semitones: the pitch class from C,
 * the lower candidate first at each distance (ties go down), as the quantizer does (modules/cxosc po_snap) */
/* DETN: voice v of n is moved by (2 v - (n - 1)) units, a unit being detn * 11 / 64 of 1/256 semitone: +-25 cents at 127 for the outer voices of four */
static int32_t detune(const Engine *e, int v, int n)
{
    return ((2 * v - (n - 1)) * e->detn * 11) >> 6;
}

static int32_t snap(int32_t p, uint32_t mask)
{
    if (!mask) return p;
    int32_t n = ((p + 128 + 120 * 256) >> 8) + 1080;      /* the nearest semitone number from C, biased positive */
    int32_t pc = n % 12;
    for (int d = 0; d <= 6; ++d) {
        int lo = pc - d;
        if (lo < 0) lo += 12;
        if (mask & (1u << lo)) return p - 256 * d;
        int hi = pc + d;
        if (hi >= 12) hi -= 12;
        if (mask & (1u << hi)) return p + 256 * d;
    }
    return p;
}

void wcf_scale(Engine *e, uint32_t mask)
{
    e->scale = mask & 0xfff;
}

uint32_t wcf_inc(int32_t p)
{
    if (p < -48 * 256) p = -48 * 256;
    if (p > 48 * 256) p = 48 * 256;
    int32_t k = (p >> 3) + 3072;                /* 1/32 semitones, 8 octaves up so it is positive */
    int32_t rem = p & 7;
    int32_t o = k / 384 - 8;
    int32_t kk = k % 384;
    int32_t e0 = wcf_exp2[kk], e1 = wcf_exp2[kk + 1];
    int32_t e = e0 + (((e1 - e0) * rem) >> 3);                 /* 2^(p / 12), Q29 */
    uint32_t inc = (uint32_t)(mul((int32_t)(wcf_base_inc << 6), e) >> 4);
    return o >= 0 ? inc << o : inc >> -o;
}

void wcf_note(Engine *e, int32_t p, int chrd, int voic)
{
    if (voic < 1) voic = 1;
    if (voic > NV) voic = NV;
    if (e->poly) {                                  /* POLY: one note on the next voice of the pool; the others keep sounding */
        int v = e->next;
        if (v >= voic) v = 0;
        eng_on(e, v, wcf_inc(snap(p + e->tune_off, e->scale) + detune(e, v, voic)), gain_n[voic]);
        e->next = v + 1;
        for (v = voic; v < NV; ++v) eng_off(e, v);
        return;
    }
    const int8_t *c = wcf_chord[chrd & 31];
    int lift = e->spread >> 5;                      /* SPRD 0..127: 0..3 of the upper notes (the 2nd, then the 3rd, the 4th) go up an octave */
    for (int v = 0; v < NV; ++v) {
        int iv = c[v] + (v >= 1 && v <= lift ? 12 : 0);
        if (v < voic) eng_on(e, v, wcf_inc(snap(p + e->tune_off + 256 * iv, e->scale) + detune(e, v, voic)), gain_n[voic]);
        else eng_off(e, v);
    }
    e->next = 0;
}

void wcf_note_iv(Engine *e, int32_t p, const int8_t *iv, int n)
{
    if (n < 1) n = 1;
    if (n > NV) n = NV;
    for (int v = 0; v < NV; ++v) {
        if (v < n) eng_on(e, v, wcf_inc(p + e->tune_off + 256 * iv[v] + detune(e, v, n)), gain_n[n]);
        else eng_off(e, v);
    }
    e->next = 0;
}

void wcf_init(Engine *e, const int16_t *table)
{
    eng_init(e, table, wcf_tc[20], wcf_tc[60]);
}

void wcf_knobs(Engine *e, int fram, int sprd, int glid)
{
    if (fram > 127) fram = 127;
    if (sprd > 127) sprd = 127;
    if (glid > 127) glid = 127;
    eng_pos(e, (fram * POS_MAX) / 127);
    e->spread = sprd;
    e->glide = wcf_glide[glid];
}


void wcf_setup(Engine *e, int vibr, int vrat, int oct, int detn, int comp, int mode)
{
    if (vibr > 127) vibr = 127;
    if (vrat > 127) vrat = 127;
    if (comp > 127) comp = 127;
    if (detn > 127) detn = 127;
    if (oct > 2) oct = 2;
    e->detn = detn;
    eng_setup(e, vibr * 16909320,                              /* depth: vibr / 127, Q31 */
              (uint32_t)wcf_lfo[vrat], wcf_comp_drive[comp], wcf_comp_makeup[comp], mode ? 1 : 0,
              (oct - 1) * 12 * 256);                            /* OCT: -1 / 0 / +1 octave */
}

/* STOP: every voice off, the AMP level and its timers zero, so the next START is cold */
void wcf_kill(Engine *e)
{
    for (int i = 0; i < NV; i++) {
        e->v[i].gate = 0;
        e->v[i].gate_prev = 0;
        e->v[i].env = 0;
    }
    e->amp_cur = e->amp_tgt = 0;
    e->amp_on = 0;
    e->amp_htim = 0;
}

/* Notes MIDI ROUTING sends a track (a MIDI track's CHAN T1..T8). Stock plays one held note on an audio track, so a
 * chord's notes reach the START one after another and only the last one's pitch is in the TUNE lock. WAVE keeps the
 * routed notes held, a track's newest four in the order they came (note + 1; 0 = none), and plays them all as sent at
 * the START they cause: no scale snap (the MIDI track has placed them) and no chord shape of WAVE's own. */
static uint8_t rt_held[8][4] = {{0}};
static uint8_t rt_last[8] = {0};
static uint8_t rt_pend[8] = {0};

/* word: the routing ring's message, status << 24 | note << 16 | value << 8 | (0x80 | the audio track) */
void wcf_routed(uint32_t word)
{
    if (!(word & 0x80))
        return;
    int t = word & 7;
    int st = (word >> 24) & 0xf0, key = ((word >> 16) & 0x7f) + 1, val = (word >> 8) & 0xff;
    if (st != 0x80 && st != 0x90)
        return;
    uint8_t *h = rt_held[t];
    int n = 0;
    for (int i = 0; i < 4; ++i)
        if (h[i] && h[i] != key)
            h[n++] = h[i];
    for (int i = n; i < 4; ++i)
        h[i] = 0;
    if (st == 0x90 && val) {
        if (n == 4) {
            h[0] = h[1];
            h[1] = h[2];
            h[2] = h[3];
            n = 3;
        }
        h[n] = (uint8_t)key;
        rt_last[t] = (uint8_t)key;
        rt_pend[t] = 1;
    } else if (!n) {
        rt_pend[t] = 0;
    }
}

/* iv: four intervals above the last routed note's pitch (the TUNE lock's) -> how many, 0 when the START is not a
 * routed note's */
int wcf_routed_chord(int track, int8_t *iv)
{
    track &= 7;
    if (!rt_pend[track])
        return 0;
    rt_pend[track] = 0;
    int n = 0;
    for (int i = 0; i < 4; ++i)
        if (rt_held[track][i])
            iv[n++] = (int8_t)(rt_held[track][i] - rt_last[track]);
    if (!n)
        iv[n++] = 0;
    return n;
}

/* 1: the track is silent until its next START: the AMP closed and not opening (the engine then renders zeros and
 * leaves its voices as they are) */
int wcf_silent(const Engine *e)
{
    return !e->amp_cur && !e->amp_tgt && !e->amp_on;
}

/* a START after silence: the step clock slept, so its next step change is a first (fps stays) */
void wcf_bend(Engine *e, int32_t q8)
{
    e->bend = q8 * 349525;                          /* Q8 semitones -> octaves Q30 (2^30 / 3072) */
}

void wcf_wake(Engine *e)
{
    e->last_step = -1;
}

void wcf_clock(Engine *e, int step)
{
    e->frames++;
    if (step == e->last_step) return;
    int first = e->last_step < 0;
    e->last_step = step;
    int d = e->frames - e->fstep;
    e->fstep = e->frames;
    if (!first && d >= 16) e->fps = d;              /* a plausible step (not the first after a stop) */
}

/* the AMP envelope of the DSP as Tim Hastie measured it (modules/cxosc/poly.s po_mono_env): a linear attack, a HOLD timer in
 * 1/128 steps from the START, an exponential release; a START on a sounding track re-attacks from its level */
void wcf_amp(Engine *e, int atk, int hold, int rel, int start)
{
    if (atk > 127) atk = 127;
    if (hold > 127) hold = 127;
    if (rel > 127) rel = 127;
    int32_t g = e->amp_cur;
    if (start) {
        e->amp_on = 1;
        e->amp_htim = hold >= 127 ? 0 : (int32_t)(((uint32_t)wcf_amp_hold[hold] * (uint32_t)e->fps) >> 7) + 1;
    }
    int releasing = !e->amp_on;
    if (e->amp_on && e->amp_htim && --e->amp_htim == 0) {
        e->amp_on = 0;
        releasing = 1;
    }
    if (releasing) {
        int32_t k = wcf_amp_rel[rel];
        if (k) {                                    /* 0 = INF: the level holds */
            int32_t d = mul(g, k << 15);
            if (d < (1 << 15)) d = 1 << 15;         /* a step below one Q15 unit still makes progress */
            g -= d;
            if (g <= (64 << 15)) g = 0;             /* -54 dB: silent, the next START is cold */
        }
    } else if (g < (1 << 30)) {
        g += wcf_amp_atk[atk] << 15;
        if (g > (1 << 30)) g = 1 << 30;
    }
    e->amp_tgt = g;
}
