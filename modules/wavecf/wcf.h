/* WAVE's note layer: pitch, chords and the knob laws, over engine.h. */
#pragma once
#include "engine.h"

uint32_t wcf_inc(int32_t p_q8);                            /* phase increment of p (Q8 semitones above C3, clamped to +-48) */
void wcf_note(Engine *e, int32_t p_q8, int chrd, int voic);
/* a START on a chord given as n intervals above p (CHORDS FACTORY's, as built): the first n voices on them, the
 * rest off; no scale snap, no SPRD */
void wcf_note_iv(Engine *e, int32_t p_q8, const int8_t *iv, int n);  /* a START: CHORD: the first voic voices on the chord's notes, the rest off; POLY: the next of the voic voices, one note */
void wcf_scale(Engine *e, uint32_t mask);                      /* the scale to snap notes onto, 0 = none (read at a START) */
void wcf_init(Engine *e, const int16_t *table);             /* the engine, with its fixed internal attack (1.5 ms) and release (13 ms) */
void wcf_knobs(Engine *e, int fram, int sprd, int glid);     /* raw 0..127 each: frame position, voicing spread, pitch glide */
void wcf_setup(Engine *e, int vibr, int vrat, int oct, int detn, int comp, int mode);   /* SETUP: raw 0..127 each, oct 0..2 (-1, 0, +1), mode 0 CHORD / 1 POLY */
void wcf_kill(Engine *e);
void wcf_routed(uint32_t word);                   /* MIDI ROUTING delivered a message to an audio track (its ring word) */
int wcf_routed_chord(int track, int8_t *iv);       /* at a START: the routed notes held, as intervals above the last one; 0: not theirs */
void wcf_bend(Engine *e, int32_t q8);                         /* the pitch bend on every voice, Q8 semitones */
int wcf_silent(const Engine *e);                              /* 1: silent until the next START (wc_render's S_DORM) */
void wcf_wake(Engine *e);                                     /* a START after silence: the step clock starts again */
void wcf_clock(Engine *e, int step);                         /* once a frame: the sequencer's step word; times frames a step */
void wcf_amp(Engine *e, int atk, int hold, int rel, int start);   /* once a frame, before the render: the AMP page's ATK, HOLD, REL (raw 0..127)
                                                                   * as the DSP's own laws; start: a START this frame. The DSP is left at ATK 0 / HOLD INF / REL INF */
