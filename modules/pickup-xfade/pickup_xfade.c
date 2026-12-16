/* PICKUP XFADE -- seamless loop-boundary and overdub punch crossfade for
 * Elektron Octatrack OS 1.40C Pickup Machines (machine == 4).
 *
 * Addresses the four stock 1.40C Pickup seam defects in 0x400068e4:
 *   1. True 256-sample (5.8 ms) raised-cosine loop-boundary crossfade using
 *      live post-roll input continuation across END -> 0 on initial takes
 *      when FIN = 0.
 *   2. Mid-frame initial-take END clamp (0x40006f90) so non-multiple-of-16
 *      loop lengths (e.g. 82,687 samples at 128 BPM) never zero the final
 *      1..15 samples before END.
 *   3. Raised-cosine keep-gain ramp on initial-take -> overdub wrap
 *      (0x400070da) so existing buffer head samples fade in smoothly under
 *      continuous live overdubbing instead of snapping to unity at sample 0.
 *   4. Complementary 256-sample punch-in / punch-out tapers on overdub passes
 *      (alpha_k + (1 - alpha_k) == 1, preserving exact unity pass gain with
 *      zero runaway gain across arbitrary repeated passes), backed by an
 *      idempotent curvature-compensated C^2 quintic seam guard.
 */
#include "pickup_xfade.h"

#define REC_SETUP_SRAM  0x80000cf4u
#define INPUT_RING      0x80005660u
#define INPUT_CURSOR    0x46104d00u
#define SRC3_TRACKS     0x80003190u
#define SRC3_MAINS      0x80005e60u
#define SRC3_PART_IDX   0x800000e4u
#define POOL_CTL_BASE   0x46c922c4u
#define PAGE_MAP_BASE   0x46c2e9c0u
#define PAGE_MAP_STRIDE 14602u
#define PAGE_BYTES      6144u
#define REC_UNPACK_BUF  0x8000644cu
#define REC_MIX_BUF     0x800062ccu
#define REC_FMT_24BIT   0x80000053u

#define FS24_MAX  8388607
#define FS24_MIN (-8388608)

uint8_t  pxf_any_active   DATA = 0;
uint8_t  pxf_any_punch_in DATA = 0;
PxfTrack pxf_tracks[PXF_TRACKS] DATA = {{0}};

/* Q15 raised-cosine fade-in table: round(32768 * 0.5 * (1 - cos(pi*(k+1)/257))). */
static const uint16_t pxf_alpha256[256] = {
        1u,     5u,    11u,    20u,    31u,    44u,    60u,    78u,
       99u,   122u,   148u,   176u,   206u,   239u,   275u,   312u,
      352u,   395u,   440u,   487u,   537u,   589u,   643u,   700u,
      759u,   821u,   884u,   950u,  1019u,  1089u,  1162u,  1238u,
     1315u,  1395u,  1477u,  1561u,  1647u,  1736u,  1827u,  1920u,
     2015u,  2112u,  2212u,  2313u,  2417u,  2523u,  2631u,  2740u,
     2852u,  2966u,  3082u,  3200u,  3320u,  3442u,  3566u,  3691u,
     3819u,  3948u,  4080u,  4213u,  4348u,  4485u,  4623u,  4763u,
     4905u,  5049u,  5195u,  5342u,  5491u,  5641u,  5793u,  5947u,
     6102u,  6258u,  6417u,  6576u,  6738u,  6900u,  7064u,  7230u,
     7396u,  7564u,  7734u,  7905u,  8077u,  8250u,  8424u,  8600u,
     8777u,  8955u,  9134u,  9314u,  9495u,  9677u,  9861u, 10045u,
    10230u, 10416u, 10603u, 10791u, 10979u, 11169u, 11359u, 11550u,
    11742u, 11934u, 12127u, 12321u, 12515u, 12710u, 12906u, 13102u,
    13298u, 13495u, 13692u, 13890u, 14088u, 14287u, 14486u, 14685u,
    14884u, 15084u, 15283u, 15483u, 15683u, 15883u, 16084u, 16284u,
    16484u, 16684u, 16885u, 17085u, 17285u, 17485u, 17684u, 17884u,
    18083u, 18282u, 18481u, 18680u, 18878u, 19076u, 19273u, 19470u,
    19666u, 19862u, 20058u, 20253u, 20447u, 20641u, 20834u, 21026u,
    21218u, 21409u, 21599u, 21789u, 21977u, 22165u, 22352u, 22538u,
    22723u, 22907u, 23091u, 23273u, 23454u, 23634u, 23813u, 23991u,
    24168u, 24344u, 24518u, 24691u, 24863u, 25034u, 25204u, 25372u,
    25538u, 25704u, 25868u, 26030u, 26192u, 26351u, 26510u, 26666u,
    26821u, 26975u, 27127u, 27277u, 27426u, 27573u, 27719u, 27863u,
    28005u, 28145u, 28283u, 28420u, 28555u, 28688u, 28820u, 28949u,
    29077u, 29202u, 29326u, 29448u, 29568u, 29686u, 29802u, 29916u,
    30028u, 30137u, 30245u, 30351u, 30455u, 30556u, 30656u, 30753u,
    30848u, 30941u, 31032u, 31121u, 31207u, 31291u, 31373u, 31453u,
    31530u, 31606u, 31679u, 31749u, 31818u, 31884u, 31947u, 32009u,
    32068u, 32125u, 32179u, 32231u, 32281u, 32328u, 32373u, 32416u,
    32456u, 32493u, 32529u, 32562u, 32592u, 32620u, 32646u, 32669u,
    32690u, 32708u, 32724u, 32737u, 32748u, 32757u, 32763u, 32767u,
};

/* Q15 half-step C^2 quintic kernel: round(16384 * (1-u)^3 * (1 + 3u + 6u^2)),
 * u = (m + 0.5) / 64 for m = 0..63. */
static const uint16_t pxf_quintic64[64] = {
    16384u, 16382u, 16375u, 16359u, 16333u, 16293u, 16237u, 16165u,
    16073u, 15960u, 15827u, 15671u, 15493u, 15292u, 15067u, 14820u,
    14550u, 14258u, 13944u, 13610u, 13255u, 12882u, 12491u, 12084u,
    11662u, 11227u, 10780u, 10324u,  9859u,  9387u,  8911u,  8432u,
     7952u,  7473u,  6997u,  6525u,  6060u,  5604u,  5157u,  4722u,
     4300u,  3893u,  3502u,  3129u,  2774u,  2440u,  2126u,  1834u,
     1564u,  1317u,  1092u,   891u,   713u,   557u,   424u,   311u,
      219u,   147u,    91u,    51u,    25u,     9u,     2u,     0u,
};

/* Q14 C^2 Hermite slope kernel (M1 = 16): round(16384 * 8 * u * (1-u)^3 * (1 + 3u)), u = (m + 0.5) / 16. */
static const uint16_t pxf_slope16[16] = {
     4073u, 11718u, 18068u, 22644u, 25237u, 25866u, 24730u, 22166u,
    18602u, 14512u, 10372u,  6615u,  3584u,  1490u,   364u,    15u,
};

static inline int32_t clamp24(int32_t v) {
    if (v > FS24_MAX) return FS24_MAX;
    if (v < FS24_MIN) return FS24_MIN;
    return v;
}

static inline int16_t pack16_from_24(int32_t v24) {
    int32_t s = (v24 + 128) >> 8;
    if (s > 32767) return 32767;
    if (s < -32768) return -32768;
    return (int16_t)s;
}

/* Exact 32-bit overflow-free Q15 linear interpolation on 24-bit samples:
 * returns round(u + (b - u) * (a15 / 32768.0)). */
static inline int32_t lerp24_q15(int32_t u, int32_t b, uint32_t a15) {
    int32_t d = b - u;
    int32_t hi = d >> 9;
    int32_t lo = d & 511;
    int32_t p_hi = hi * (int32_t)a15;
    int32_t rem = ((p_hi & 63) << 9) + lo * (int32_t)a15 + 16384;
    return clamp24(u + (p_hi >> 6) + (rem >> 15));
}

/* Exact 32-bit overflow-free Q15 scaling on 24-bit samples:
 * returns round(v * (a15 / 32768.0)). */
static inline int32_t scale24_q15(int32_t v, uint32_t a15) {
    int32_t hi = v >> 9;
    int32_t lo = v & 511;
    int32_t p_hi = hi * (int32_t)a15;
    int32_t rem = ((p_hi & 63) << 9) + lo * (int32_t)a15 + 16384;
    return (p_hi >> 6) + (rem >> 15);
}

static inline int32_t scale24_q14(int32_t v, uint32_t a14) {
    int32_t hi = v >> 8;
    int32_t lo = v & 255;
    int32_t p_hi = hi * (int32_t)a14;
    int32_t rem = ((p_hi & 63) << 8) + lo * (int32_t)a14 + 8192;
    return (p_hi >> 6) + (rem >> 14);
}

static inline uint32_t alpha_at(uint32_t idx, uint32_t shift) {
    uint32_t pos = (idx << shift) + (shift ? (1u << (shift - 1u)) : 0u);
    if (pos >= 256u) pos = 255u;
    return pxf_alpha256[pos];
}

static unsigned is_pickup_track(uint32_t track) {
    if (track >= PXF_TRACKS) return 0u;
    uint32_t bank = U32(BANK_PTR);
    if (bank == 0u) return 0u;
    uint32_t ui_part = U8(UI_PART) & 3u;
    uint8_t m = U8(bank + ui_part * PART_STRIDE + 0x8eda2u + track);
    return m == 4u;
}

static void refresh_flags(void) {
    uint8_t act = 0u, pin = 0u;
    for (uint32_t t = 0; t < PXF_TRACKS; ++t) {
        if (pxf_tracks[t].post_mode != PXF_POST_NONE) act = 1u;
        if (pxf_tracks[t].punch_idx < pxf_tracks[t].punch_total) pin = 1u;
    }
    pxf_any_active = act;
    pxf_any_punch_in = pin;
}

static uint32_t choose_len(uint32_t end_frames, uint8_t *out_shift) {
    uint32_t max_n = end_frames >> 2;
    uint32_t n = 256u;
    uint8_t sh = 0u;
    while (n >= 16u) {
        if (n <= max_n) {
            *out_shift = sh;
            return n;
        }
        n >>= 1;
        ++sh;
    }
    *out_shift = 0u;
    return 0u;
}

static uint32_t frame_addr(uint32_t track, uint32_t idx, unsigned is16) {
    const volatile uint16_t *pmap = (const volatile uint16_t *)(uintptr_t)(
        PAGE_MAP_BASE + (track + 2u) * PAGE_MAP_STRIDE * 2u);
    uint32_t page, off, bpf;
    if (is16) {
        uint32_t q = idx >> 9;
        page = (q * 0xaaabu) >> 17; /* exact q / 3 for all arena frames */
        off = idx - (page << 10) - (page << 9);
        bpf = 4u;
    } else {
        page = idx >> 10;
        off = idx & 1023u;
        bpf = 6u;
    }
    if (page >= PAGE_MAP_STRIDE) return 0u;
    uint32_t blk = pmap[page];
    if (blk == 0u || blk > PAGE_MAP_STRIDE) return 0u;
    return pxf_arena_base + blk * PAGE_BYTES + off * bpf;
}

static unsigned read_arena24(uint32_t track, uint32_t idx, unsigned is16,
                             int32_t *out_l, int32_t *out_r) {
    uint32_t addr = frame_addr(track, idx, is16);
    if (addr == 0u) return 0u;
    if (is16) {
        int16_t l = (int16_t)U16(addr);
        int16_t r = (int16_t)U16(addr + 2u);
        *out_l = (int32_t)l << 8;
        *out_r = (int32_t)r << 8;
    } else {
        const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)addr;
        *out_l = ((int32_t)(int8_t)p[0] << 16) | ((int32_t)p[1] << 8) | (int32_t)p[2];
        *out_r = ((int32_t)(int8_t)p[3] << 16) | ((int32_t)p[4] << 8) | (int32_t)p[5];
    }
    return 1u;
}

static void write_arena24(uint32_t track, uint32_t idx, unsigned is16,
                          int32_t l24, int32_t r24) {
    uint32_t addr = frame_addr(track, idx, is16);
    if (addr == 0u) return;
    l24 = clamp24(l24);
    r24 = clamp24(r24);
    if (is16) {
        U16(addr)      = (uint16_t)pack16_from_24(l24);
        U16(addr + 2u) = (uint16_t)pack16_from_24(r24);
    } else {
        volatile uint8_t *p = (volatile uint8_t *)(uintptr_t)addr;
        p[0] = (uint8_t)((uint32_t)l24 >> 16);
        p[1] = (uint8_t)((uint32_t)l24 >> 8);
        p[2] = (uint8_t)l24;
        p[3] = (uint8_t)((uint32_t)r24 >> 16);
        p[4] = (uint8_t)((uint32_t)r24 >> 8);
        p[5] = (uint8_t)r24;
    }
}

static inline void route_pair(uint8_t off, int32_t in_l, int32_t in_r,
                              int32_t *acc_l, int32_t *acc_r) {
    if (off == 16u) {
        *acc_l += in_l;
        *acc_r += in_r;
    } else if (off == 32u) {
        *acc_l += in_l;
        *acc_r += in_l;
    } else if (off == 48u) {
        *acc_l += in_r;
        *acc_r += in_r;
    } else if (off == 64u) {
        int32_t m = (in_l + in_r) >> 1;
        *acc_l += m;
        *acc_r += m;
    }
}

static void read_live_input24(const PxfTrack *st, uint32_t ring_blk, uint32_t sub_idx,
                              int32_t *out_l, int32_t *out_r) {
    int32_t l = 0, r = 0;
    uint32_t base = INPUT_RING + ((ring_blk & 7u) << 8) + (sub_idx << 3);
    if (st->src_mask & 1u) {
        int32_t ab_l = ((int32_t)U32(base + 128u)) >> 8;
        int32_t ab_r = ((int32_t)U32(base + 132u)) >> 8;
        route_pair(st->inab_off, ab_l, ab_r, &l, &r);
    }
    if (st->src_mask & 2u) {
        int32_t cd_l = ((int32_t)U32(base + 0u)) >> 8;
        int32_t cd_r = ((int32_t)U32(base + 4u)) >> 8;
        route_pair(st->incd_off, cd_l, cd_r, &l, &r);
    }
    if ((st->src_mask & 4u) && st->src3 >= 0) {
        uint32_t sbase = 0u;
        if (st->src3 <= 7) {
            uint32_t p_idx = U32(SRC3_PART_IDX) & 3u;
            sbase = SRC3_TRACKS + ((((p_idx * 8u + (uint32_t)st->src3) << 4) + sub_idx) << 3);
        } else if (st->src3 <= 10) {
            sbase = SRC3_MAINS + (((((uint32_t)(st->src3 - 8)) << 4) + sub_idx) << 3);
        }
        if (sbase != 0u) {
            l += ((int32_t)U32(sbase)) >> 8;
            r += ((int32_t)U32(sbase + 4u)) >> 8;
        }
    }
    *out_l = clamp24(l);
    *out_r = clamp24(r);
}

static void apply_post_sample(uint32_t track, PxfTrack *st, unsigned is16,
                              int32_t live_l, int32_t live_r) {
    uint32_t idx = st->post_idx;
    if (idx >= st->post_total) return;
    uint32_t pos = st->post_pos;
    uint32_t a15 = alpha_at(idx, st->alpha_shift);

    int32_t buf_l = 0, buf_r = 0;
    if (st->post_mode == PXF_POST_INIT_SRC3 && idx < PXF_HEAD_SAVE) {
        buf_l = st->head_save_l[idx];
        buf_r = st->head_save_r[idx];
    } else {
        if (!read_arena24(track, pos, is16, &buf_l, &buf_r)) return;
    }

    int32_t out_l, out_r;
    if (st->post_mode == PXF_POST_ODUB_OUT) {
        uint32_t w_out = 32768u - a15;
        out_l = clamp24(buf_l + scale24_q15(live_l, w_out));
        out_r = clamp24(buf_r + scale24_q15(live_r, w_out));
    } else {
        out_l = lerp24_q15(live_l, buf_l, a15);
        out_r = lerp24_q15(live_r, buf_r, a15);
    }
    write_arena24(track, pos, is16, out_l, out_r);

    if (st->dir_rev) {
        st->post_pos = (pos == 0u) ? (st->end_frames - 1u) : (pos - 1u);
    } else {
        uint32_t nxt = pos + 1u;
        st->post_pos = (nxt >= st->end_frames) ? 0u : nxt;
    }
    st->post_idx = (uint16_t)(idx + 1u);
}

/* Symmetric curvature-compensated C^2 quintic seam guard across END-1 -> 0.
 * Annihilates 0th, 1st, and 2nd order signal components (zero modification on
 * smooth periodic signals or completed live post-roll crossfades) and is
 * strictly idempotent (P(P(x)) == P(x)) when a residual step jump exists. */
void pxf_seam_guard(uint32_t track) {
    if (!is_pickup_track(track)) return;

    uint32_t ctl = POOL_CTL_BASE + (128u + track) * 44u;
    uint32_t flags = U32(ctl + 0u);
    uint32_t end_frames = U32(ctl + 16u);
    if (end_frames < (PXF_GUARD_HALF * 4u)) return;
    unsigned is16 = (flags & 2u) != 0u;
    int32_t min_lsb = is16 ? (16 << 8) : 64;

    int32_t xl[20], xr[20];
    for (uint32_t i = 0; i < 10u; ++i) {
        if (!read_arena24(track, end_frames - 10u + i, is16, &xl[i], &xr[i])) return;
        if (!read_arena24(track, i, is16, &xl[10u + i], &xr[10u + i])) return;
    }

    for (unsigned ch = 0; ch < 2u; ++ch) {
        const int32_t *s = (ch == 0u) ? xl : xr;
        int32_t d3_max = 0;
        for (uint32_t i = 0; i <= 6u; ++i) {
            int32_t d3a = s[i + 3u] - 3 * s[i + 2u] + 3 * s[i + 1u] - s[i];
            if (d3a < 0) d3a = -d3a;
            if (d3a > d3_max) d3_max = d3a;
            int32_t d3b = s[10u + i + 3u] - 3 * s[10u + i + 2u] + 3 * s[10u + i + 1u] - s[10u + i];
            if (d3b < 0) d3b = -d3b;
            if (d3b > d3_max) d3_max = d3b;
        }

        int32_t num0 = 15 * (s[10] - s[9]) - 10 * (s[11] - s[8]) + 3 * (s[12] - s[7]);
        int32_t delta0 = num0 >> 3;
        int32_t slope_l = 2 * s[9] - 3 * s[8] + s[7];
        int32_t slope_r = -2 * s[10] + 3 * s[11] - s[12];
        int32_t delta1 = slope_r - slope_l;

        int32_t ad0 = (delta0 < 0) ? -delta0 : delta0;
        int32_t ad1 = (delta1 < 0) ? -delta1 : delta1;
        int32_t thresh = (d3_max << 2) + min_lsb;
        int32_t c0 = (ad0 > thresh) ? delta0 : 0;
        int32_t c1 = (ad1 > thresh) ? delta1 : 0;
        if (c0 == 0 && c1 == 0) continue;

        for (uint32_t m = 0; m < PXF_GUARD_HALF; ++m) {
            int32_t corr0 = (c0 != 0) ? scale24_q15(c0, pxf_quintic64[m]) : 0;
            int32_t corr1 = (c1 != 0 && m < 16u) ? scale24_q14(c1, pxf_slope16[m]) : 0;
            if (corr0 == 0 && corr1 == 0 && m >= 16u) break;

            uint32_t idx_l = end_frames - 1u - m;
            int32_t l_l, l_r;
            if (read_arena24(track, idx_l, is16, &l_l, &l_r)) {
                if (ch == 0u) l_l = clamp24(l_l + corr0 - corr1);
                else          l_r = clamp24(l_r + corr0 - corr1);
                write_arena24(track, idx_l, is16, l_l, l_r);
            }

            uint32_t idx_r = m;
            int32_t r_l, r_r;
            if (read_arena24(track, idx_r, is16, &r_l, &r_r)) {
                if (ch == 0u) r_l = clamp24(r_l - corr0 - corr1);
                else          r_r = clamp24(r_r - corr0 - corr1);
                write_arena24(track, idx_r, is16, r_l, r_r);
            }
        }
    }
}

void pxf_on_start(uint32_t track, const volatile uint8_t *rec, uint32_t part) {
    if (!is_pickup_track(track)) return;
    PxfTrack *st = &pxf_tracks[track];

    st->post_mode   = PXF_POST_NONE;
    st->post_idx    = 0u;
    st->post_total  = 0u;
    st->punch_idx   = 0u;
    st->punch_total = 0u;

    int32_t wpos = (int32_t)U32((uintptr_t)(rec + 24));
    int32_t keep = (int32_t)U32((uintptr_t)(rec + 64));
    st->is_initial = (rec[3] != 0u && wpos == 0 && keep == 0) ? 1u : 0u;
    st->inab_off   = rec[8];
    st->incd_off   = rec[9];
    st->src3       = (int8_t)rec[10];
    st->dir_rev    = (int8_t)rec[1];
    st->src_mask   = U32((uintptr_t)(rec + 12));
    uint32_t lat   = U32((uintptr_t)(rec + 20)) >> 4;
    st->lat_blocks = (uint8_t)(lat <= 7u ? lat : 4u);

    if (!st->is_initial) {
        uint32_t rsetup = REC_SETUP_SRAM + (part & 3u) * 96u + track * 12u;
        uint8_t fin = U8(rsetup + 6u);
        uint32_t ctl = POOL_CTL_BASE + (128u + track) * 44u;
        uint32_t end_frames = U32(ctl + 16u);
        if (fin == 0u && end_frames >= 64u) {
            uint8_t sh = 0u;
            uint32_t n = choose_len(end_frames, &sh);
            st->punch_shift = sh;
            st->punch_total = (uint16_t)n;
        }
    }
    refresh_flags();
}

void pxf_on_odub_wrap(uint32_t track, uint32_t end_frames) {
    if (!is_pickup_track(track)) return;
    PxfTrack *st = &pxf_tracks[track];

    st->is_initial  = 0u;
    st->punch_idx   = 0u;
    st->punch_total = 0u;
    refresh_flags();

    if (end_frames < 64u) return;
    uint32_t ctl = POOL_CTL_BASE + (128u + track) * 44u;
    unsigned is16 = (U32(ctl + 0u) & 2u) != 0u;
    uint8_t sh = 0u;
    uint32_t n = choose_len(end_frames, &sh);
    for (uint32_t k = 0; k < n; ++k) {
        uint32_t idx = st->dir_rev ? (end_frames - 1u - k) : k;
        int32_t l, r;
        if (!read_arena24(track, idx, is16, &l, &r)) break;
        uint32_t a15 = alpha_at(k, sh);
        write_arena24(track, idx, is16, scale24_q15(l, a15), scale24_q15(r, a15));
    }
}

void pxf_on_punch_in_frame(uint32_t track, uint32_t nsegs, const PxfSeg *segs) {
    if (track >= PXF_TRACKS) return;
    PxfTrack *st = &pxf_tracks[track];
    if (st->punch_idx >= st->punch_total) return;

    unsigned is24 = U8(REC_FMT_24BIT) != 0u;
    const volatile int32_t *orig  = (const volatile int32_t *)(uintptr_t)REC_UNPACK_BUF;
    const volatile int32_t *mixed = (const volatile int32_t *)(uintptr_t)REC_MIX_BUF;

    uint32_t sample_i = 0u;
    for (uint32_t s = 0; s < nsegs && s < 4u; ++s) {
        uint32_t addr = segs[s].byte_addr;
        int32_t cnt = segs[s].signed_count;
        int32_t dir = 1;
        if (cnt < 0) {
            cnt = -cnt;
            dir = -1;
        }
        for (int32_t j = 0; j < cnt; ++j, ++sample_i) {
            uint32_t pidx = st->punch_idx;
            if (pidx < st->punch_total) {
                uint32_t a15 = alpha_at(pidx, st->punch_shift);
                int32_t o_l = orig[sample_i * 2u]      >> 8;
                int32_t o_r = orig[sample_i * 2u + 1u] >> 8;
                int32_t m_l = mixed[sample_i * 2u]     >> 8;
                int32_t m_r = mixed[sample_i * 2u + 1u] >> 8;
                int32_t out_l = lerp24_q15(o_l, m_l, a15);
                int32_t out_r = lerp24_q15(o_r, m_r, a15);
                if (!is24) {
                    if (dir < 0) addr -= 4u;
                    U16(addr)      = (uint16_t)pack16_from_24(out_l);
                    U16(addr + 2u) = (uint16_t)pack16_from_24(out_r);
                    if (dir > 0) addr += 4u;
                } else {
                    if (dir < 0) addr -= 6u;
                    volatile uint8_t *p = (volatile uint8_t *)(uintptr_t)addr;
                    p[0] = (uint8_t)((uint32_t)out_l >> 16);
                    p[1] = (uint8_t)((uint32_t)out_l >> 8);
                    p[2] = (uint8_t)out_l;
                    p[3] = (uint8_t)((uint32_t)out_r >> 16);
                    p[4] = (uint8_t)((uint32_t)out_r >> 8);
                    p[5] = (uint8_t)out_r;
                    if (dir > 0) addr += 6u;
                }
                st->punch_idx = (uint16_t)(pidx + 1u);
            } else {
                uint32_t bpf = is24 ? 6u : 4u;
                addr = (dir < 0) ? (addr - bpf) : (addr + bpf);
            }
        }
    }
    if (st->punch_idx >= st->punch_total) {
        refresh_flags();
    }
}

void pxf_on_stop(uint32_t track, int32_t stop_wpos, int32_t dir_rev,
                 uint32_t part, uint32_t sub_end, uint32_t muted_cnt) {
    if (!is_pickup_track(track)) return;
    PxfTrack *st = &pxf_tracks[track];
    uint8_t was_initial = st->is_initial;
    uint16_t prev_pidx  = st->punch_idx;
    uint16_t prev_ptot  = st->punch_total;
    st->is_initial  = 0u;
    st->punch_idx   = 0u;
    st->punch_total = 0u;

    uint32_t ctl = POOL_CTL_BASE + (128u + track) * 44u;
    uint32_t flags = U32(ctl + 0u);
    uint32_t end_frames = U32(ctl + 16u);
    if (end_frames < 64u) {
        refresh_flags();
        return;
    }

    unsigned is16 = (flags & 2u) != 0u;
    uint32_t rsetup = REC_SETUP_SRAM + (part & 3u) * 96u + track * 12u;
    uint8_t fin  = U8(rsetup + 6u);
    uint8_t fout = U8(rsetup + 7u);

    uint8_t sh = 0u;
    uint32_t n = choose_len(end_frames, &sh);
    if (n == 0u) {
        refresh_flags();
        return;
    }

    st->dir_rev     = (int8_t)(dir_rev != 0);
    st->end_frames  = end_frames;
    st->alpha_shift = sh;

    if (was_initial) {
        if (fin == 0u && fout == 0u && (st->src_mask & 7u) != 0u) {
            st->post_pos   = st->dir_rev ? (end_frames - 1u) : 0u;
            st->post_idx   = 0u;
            st->post_total = (uint16_t)n;

            if ((st->src_mask & 4u) == 0u && st->lat_blocks == 4u && sub_end == 16u) {
                st->post_mode = PXF_POST_INIT;
                uint32_t cur = U32(INPUT_CURSOR);
                uint32_t pre_blks = (n < 64u) ? (n >> 4) : 4u;
                for (uint32_t b = 0; b < pre_blks; ++b) {
                    uint32_t blk = (cur - 3u + b) & 7u;
                    for (uint32_t i = 0; i < 16u; ++i) {
                        int32_t ll, lr;
                        read_live_input24(st, blk, i, &ll, &lr);
                        apply_post_sample(track, st, is16, ll, lr);
                    }
                }
                st->lat_blocks = 0u;
                if (st->post_idx >= st->post_total) {
                    st->post_mode = PXF_POST_NONE;
                    pxf_seam_guard(track);
                }
            } else {
                st->post_mode = PXF_POST_INIT_SRC3;
                for (uint32_t i = 0; i < PXF_HEAD_SAVE; ++i) {
                    uint32_t hpos = st->dir_rev ? (end_frames - 1u - i) : i;
                    read_arena24(track, hpos, is16, &st->head_save_l[i], &st->head_save_r[i]);
                }
                pxf_seam_guard(track);
            }
            refresh_flags();
            return;
        }
        pxf_seam_guard(track);
        refresh_flags();
        return;
    }

    if (fout == 0u && (st->src_mask & 7u) != 0u) {
        uint32_t start_pos;
        if (stop_wpos < 0 || (uint32_t)stop_wpos >= end_frames) {
            start_pos = st->dir_rev ? (end_frames - 1u) : 0u;
        } else {
            start_pos = (uint32_t)stop_wpos;
        }
        uint32_t mc = (muted_cnt <= 16u && muted_cnt <= sub_end && muted_cnt <= end_frames)
                      ? muted_cnt : 0u;
        if (mc > 0u) {
            if (st->dir_rev) {
                start_pos += mc;
                if (start_pos >= end_frames) start_pos -= end_frames;
            } else {
                start_pos = (start_pos >= mc) ? (start_pos - mc) : (end_frames + start_pos - mc);
            }
        }
        st->post_pos   = start_pos;
        st->post_total = (uint16_t)n;
        st->post_idx   = (prev_ptot == (uint16_t)n && prev_pidx > 0u && prev_pidx < prev_ptot)
                         ? (uint16_t)(prev_ptot - prev_pidx) : 0u;
        st->post_mode  = PXF_POST_ODUB_OUT;

        if ((st->src_mask & 4u) == 0u && st->lat_blocks == 4u && sub_end == 16u) {
            uint32_t cur = U32(INPUT_CURSOR);
            if (mc > 0u) {
                uint32_t mblk = (cur - 4u) & 7u;
                for (uint32_t i = 16u - mc; i < 16u && st->post_idx < st->post_total; ++i) {
                    int32_t ll, lr;
                    read_live_input24(st, mblk, i, &ll, &lr);
                    apply_post_sample(track, st, is16, ll, lr);
                }
            }
            for (uint32_t b = 0; b < 4u && st->post_idx < st->post_total; ++b) {
                uint32_t blk = (cur - 3u + b) & 7u;
                for (uint32_t i = 0; i < 16u && st->post_idx < st->post_total; ++i) {
                    int32_t ll, lr;
                    read_live_input24(st, blk, i, &ll, &lr);
                    apply_post_sample(track, st, is16, ll, lr);
                }
            }
            st->lat_blocks = 0u;
            if (st->post_idx >= st->post_total) {
                st->post_mode = PXF_POST_NONE;
            }
        } else if (mc > 0u && (st->src_mask & 4u) != 0u) {
            uint32_t mblk = (U32(INPUT_CURSOR) - (uint32_t)st->lat_blocks) & 7u;
            for (uint32_t i = sub_end - mc; i < sub_end && st->post_idx < st->post_total; ++i) {
                int32_t ll, lr;
                read_live_input24(st, mblk, i, &ll, &lr);
                apply_post_sample(track, st, is16, ll, lr);
            }
        }
        refresh_flags();
        return;
    }

    if (fin != 0u || fout != 0u) {
        pxf_seam_guard(track);
    }
    refresh_flags();
}

void pxf_on_idle(uint32_t track, uint32_t sub_start, uint32_t count) {
    if (track >= PXF_TRACKS || count == 0u) return;
    PxfTrack *st = &pxf_tracks[track];
    if (st->post_mode == PXF_POST_NONE) return;

    if (!is_pickup_track(track)) {
        st->post_mode = PXF_POST_NONE;
        refresh_flags();
        return;
    }

    uint32_t ctl = POOL_CTL_BASE + (128u + track) * 44u;
    unsigned is16 = (U32(ctl + 0u) & 2u) != 0u;
    uint32_t blk = (U32(INPUT_CURSOR) - (uint32_t)st->lat_blocks) & 7u;
    uint32_t end_sub = sub_start + count;
    if (end_sub > 16u) end_sub = 16u;

    uint8_t finished_mode = PXF_POST_NONE;
    for (uint32_t i = sub_start; i < end_sub; ++i) {
        int32_t ll, lr;
        read_live_input24(st, blk, i, &ll, &lr);
        apply_post_sample(track, st, is16, ll, lr);
        if (st->post_idx >= st->post_total) {
            finished_mode = st->post_mode;
            st->post_mode = PXF_POST_NONE;
            break;
        }
    }

    if (finished_mode == PXF_POST_INIT || finished_mode == PXF_POST_INIT_SRC3) {
        pxf_seam_guard(track);
    }
    if (st->post_mode == PXF_POST_NONE) {
        refresh_flags();
    }
}
