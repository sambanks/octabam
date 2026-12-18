/* PICKUP XFADE -- seamless loop-boundary & punch crossfade for Pickup Machines
 * (machine == 4) on Elektron Octatrack OS 1.40C.
 *
 * All mutable state is placed in .data (DATA macro from ot_stock.h) because
 * loader-owned DRAM .bss is not zeroed on hardware (TRAPS.md trap-dram-bss).
 */
#ifndef PICKUP_XFADE_H
#define PICKUP_XFADE_H

#include <stdint.h>
#include "ot_stock.h"

#define PXF_TRACKS     8u
#define PXF_MAX_LEN    256u
#define PXF_GUARD_HALF 64u
#define PXF_HEAD_SAVE  16u

/* Post-roll / seam operation modes per track. */
enum {
    PXF_POST_NONE      = 0,
    PXF_POST_INIT      = 1, /* initial take -> play: blend live post-roll into buf[0..N-1] */
    PXF_POST_INIT_SRC3 = 2, /* initial take with SRC3: uses saved orig head[0..15] */
    PXF_POST_ODUB_OUT  = 3, /* overdub punch-out: decay live overdub tail (1 - alpha_k) */
};

/* Segment descriptor built on 0x400068e4's stack at sp@(84..115). */
typedef struct {
    uint32_t byte_addr;
    int32_t  signed_count; /* >0 forward from byte_addr, <0 reverse from byte_addr */
} PxfSeg;

typedef struct {
    uint8_t  is_initial;
    uint8_t  post_mode;
    uint8_t  inab_off;
    uint8_t  incd_off;
    int8_t   src3;
    uint8_t  dir_rev;         /* 1 when (rec[0] ^ rec[1]) != 0 (reverse arena traversal) */
    uint8_t  lat_blocks;
    uint8_t  alpha_shift;     /* 0 for 256, 1 for 128, 2 for 64, 3 for 32, 4 for 16 */
    uint8_t  punch_shift;
    uint8_t  latched_part;    /* playing audio Part (0..3) when crossfade was armed */
    uint8_t  latched_is16;    /* (ctl.flags & 2) != 0 when crossfade was armed */
    uint8_t  pad0;
    uint16_t latched_blk0;    /* pmap[0] block index when crossfade was armed */
    uint16_t pad1;
    uint32_t latched_bank;    /* playing audio bank DRAM address when crossfade was armed */
    uint32_t src_mask;
    uint32_t post_pos;        /* next logical frame index in [0, end_frames) */
    uint16_t post_idx;        /* 0..post_total */
    uint16_t post_total;      /* 16, 32, 64, 128, or 256 */
    uint16_t punch_idx;       /* 0..punch_total during overdub punch-in */
    uint16_t punch_total;
    uint32_t end_frames;
    int32_t  head_save_l[PXF_HEAD_SAVE]; /* 24-bit signed scale */
    int32_t  head_save_r[PXF_HEAD_SAVE];
} PxfTrack;

extern uint8_t  pxf_any_active;
extern uint8_t  pxf_any_punch_in;
extern PxfTrack pxf_tracks[PXF_TRACKS];
extern const uint32_t pxf_arena_base;

void pxf_on_start(uint32_t track, const volatile uint8_t *rec, uint32_t rec_page);
void pxf_on_odub_wrap(uint32_t track, uint32_t end_frames, uint32_t dir_rev);
void pxf_on_punch_in_frame(uint32_t track, uint32_t nsegs, const PxfSeg *segs);
void pxf_on_stop(uint32_t track, int32_t stop_wpos, int32_t dir_rev,
                 uint32_t rec_page, uint32_t sub_end, uint32_t muted_cnt);
void pxf_on_idle(uint32_t track, uint32_t sub_start, uint32_t count);
void pxf_seam_guard(uint32_t track);

#endif
