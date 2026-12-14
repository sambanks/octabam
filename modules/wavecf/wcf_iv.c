/* A chord from CHORDS FACTORY (its ch_wave_chord, asked at wc_start): only in
 * a remix with CHORDS, so generate.py builds this file into a block of its own
 * under `.if HAVE_CHORDS` and WAVE stays byte-identical without it. */
#include "wcf.h"
#include "fx.h"

/* wcf.c's: 0.8 / n, Q31; DETN's spread of voice v of n (detune) */
static const int32_t iv_gain[5] = {0, 1717986918, 858993459, 572662306, 429496730};

static int32_t iv_detune(const Engine *e, int v, int n)
{
    return ((2 * v - (n - 1)) * e->detn * 11) >> 6;
}

/* Voice v on p + iv[v] semitones, as voiced (no SPRD) and as written (no scale
 * snap: CHORDS' chords play as built beside SCALES); the voices past n off. */
void wcf_note_iv(Engine *e, int32_t p, const int8_t *iv, int n)
{
    if (n < 1) n = 1;
    if (n > NV) n = NV;
    for (int v = 0; v < NV; ++v) {
        if (v < n) eng_on(e, v, wcf_inc(p + e->tune_off + 256 * iv[v] + iv_detune(e, v, n)), iv_gain[n]);
        else eng_off(e, v);
    }
    e->next = 0;
}
