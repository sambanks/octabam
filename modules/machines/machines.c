/* MACHINES -- the machine list's shared code, once for every client.
 *
 * An added machine is a track whose stored machine is its `base` (FLEX) and
 * whose three signature bytes, in NEIGHBOR's unused PLAYBACK column, are its
 * client's. The tables (mc_count, mc_sigs, ...) are the remix's: manifest.py
 * writes them into remix.inc, one entry per client present, row 5 + index.
 *
 * Derived from ANALOG BD's registration (modules/analog-bassdrum, repeat98),
 * which DRUMMER, OCTA303 and WAVE CF each carried a copy of.
 */
#include "ot_stock.h"

enum {
    SRC_WIN = 0x460d175cu,      /* SRC SETUP's window while it is open, else 0 (measured under the port) */
    MACHINE = 0x22u,            /* a track's stored machine byte: Part + 0x22 + track */
    SIG = 0x2au + 18u,          /* NEIGHBOR's PLAYBACK column: Part + 0x3c + 30 * track */
    KNOBS1 = 0x2au + 6u,        /* FLEX's PLAYBACK bytes: page 1, then page 2 */
    KNOBS2 = 0x1dau + 6u,
    TRACKS = 8u,
    ROW0 = 5u,                  /* the first row after stock's five */
};

/* The remix's clients (remix.inc). mc_flags: bits 0-7 the base machine,
 * MC_SLOT when the client plays the base's sample slot (RIGHT on its row in
 * SRC SETUP opens the base's slot list). */
#define MC_SLOT 0x100u
typedef uint32_t (*mc_page_fn)(const volatile uint8_t *type_ptr);
typedef void (*mc_tick_fn)(void);
typedef void (*mc_keep_fn)(uint8_t *part, unsigned track, int restore);
typedef void (*mc_sign_fn)(volatile uint8_t *part, unsigned track);
typedef void (*mc_change_fn)(volatile uint8_t *part, volatile uint8_t *copy, unsigned track, int entering);
typedef void (*mc_admit_fn)(void);          /* HOOKS' admit ABI: called through mc_call_admit */
extern const uint32_t mc_count;
extern const uint32_t mc_sigs[];            /* 'A' 'B' version 0 */
extern const uint8_t *const mc_defaults[];  /* 12 knob bytes: page 1, then page 2 */
extern const uint32_t mc_flags[];
extern const mc_page_fn mc_pages[];
extern const mc_tick_fn mc_ticks[];         /* 0: none */
extern const mc_keep_fn mc_keeps[];         /* 0: none */
extern const mc_sign_fn mc_signs[];         /* 0: none */
extern const uint32_t mc_limits[];          /* a client's tracks a Part may hold, 0: not counted */
extern const uint32_t mc_part_limit;        /* the added machines a Part may hold, every counted client together */
extern const mc_admit_fn mc_admits[];       /* 0: none */
extern const mc_change_fn mc_changes[];     /* 0: none */
/* machines.s: a0 = part, d0 = track, a1 = sig -> fn's d0: 0, or the message that refuses the track */
extern uint32_t mc_call_admit(mc_admit_fn fn, volatile uint8_t *part, unsigned track, const uint32_t *sig);
extern uint32_t mc_pb_table[];              /* 0x400d5f38 up to three clients, else DRAM .data */

static const char limit_msg[] = "MACHINE LIMIT";

/* The row a pick of the base's slot list came from (0: no pick), and the
 * base's page it displaced from PB_TABLE meanwhile. DRAM .bss is not zeroed. */
DATA uint8_t mc_pick;
DATA uint32_t mc_pick_win;   /* SRC_WIN when the pick began (machines.s) */
DATA uint8_t mc_pb_held;      /* base + 1 while its page is displaced */
DATA uint32_t mc_pb_saved;

static unsigned bank_ok(void)
{
    uint32_t b = U32(BANK_PTR);
    return b >= 0x40000000u && b < 0x48000000u;
}

static volatile uint8_t *part_base(void)
{
    return ADDR(U32(BANK_PTR) + PART_OFF + (U8(UI_PART) & 3u) * PART_STRIDE);
}

static unsigned base_of(unsigned i)
{
    return mc_flags[i] & 0xffu;
}

static uint32_t sig_at(const volatile uint8_t *s)
{
    return (uint32_t)s[0] << 24 | (uint32_t)s[1] << 16 | (uint32_t)s[2] << 8;
}

/* The client signing track t of a Part, or -1. */
int mc_client(const volatile uint8_t *part, unsigned t)
{
    unsigned i;
    uint32_t s;
    if (t >= TRACKS)
        return -1;
    s = sig_at(part + SIG + 30u * t);
    for (i = 0; i < mc_count; ++i)
        if (mc_sigs[i] == s && part[MACHINE + t] == base_of(i))
            return (int)i;
    return -1;
}

/* A stored machine type and its byte in the playing Part: the client's row
 * for a signed track, else the type. */
unsigned mc_type(unsigned type, const volatile uint8_t *ptr)
{
    volatile uint8_t *part;
    uintptr_t t;
    int i;
    if (!bank_ok())
        return type;
    part = part_base();
    t = (uintptr_t)ptr - (uintptr_t)(part + MACHINE);
    if (t >= TRACKS)
        return type;
    i = mc_client(part, (unsigned)t);
    return i >= 0 && type == base_of((unsigned)i) ? ROW0 + (unsigned)i : type;
}

/* How many of a Part's tracks other than `skip` client i signs. */
static unsigned held(const volatile uint8_t *part, int i, unsigned skip)
{
    unsigned t, n = 0;
    for (t = 0; t < TRACKS; ++t)
        n += t != skip && mc_client(part, t) == i;
    return n;
}

/* How many of a Part's tracks other than `skip` a counted client (one with a limit) signs. */
static unsigned held_all(const volatile uint8_t *part, unsigned skip)
{
    unsigned t, n = 0;
    int i;
    for (t = 0; t < TRACKS; ++t) {
        i = t != skip ? mc_client(part, t) : -1;
        n += i >= 0 && mc_limits[i] != 0;
    }
    return n;
}

/* Client i on track t of a Part is past a limit: the Part's other tracks hold `limit` of it, or
 * mc_part_limit added machines of every counted client. A client without a limit is never refused. */
static int over_limit(const volatile uint8_t *part, int i, unsigned t)
{
    return mc_limits[i] && (held(part, i, t) >= mc_limits[i] || held_all(part, t) >= mc_part_limit);
}

/* HOOKS' admit question (machines.s mc_part_admit: a0 = the Part', d0 = the track, a1 = the signature's
 * place): a paste, an undo or a module's built Part (mc_admit_part) that would put a counted client's
 * track into a Part past a limit is refused with MACHINE LIMIT. The caller has checked that the track is
 * stored as FLEX. */
uint32_t mc_part_check(const volatile uint8_t *part, unsigned t, const volatile uint8_t *sig)
{
    unsigned i;
    uint32_t s = sig_at(sig);
    if (t >= TRACKS)
        return 0;
    for (i = 0; i < mc_count; ++i)
        if (mc_sigs[i] == s)
            return over_limit(part, (int)i, t) ? (uint32_t)(uintptr_t)limit_msg : 0;
    return 0;
}

/* One copy of a track's signature (the working Part's or its battery copy);
 * 1 on a first signing, after the client's knob defaults when `defaults`. */
static int sign_one(volatile uint8_t *s, int i, int defaults)
{
    unsigned k;
    int first;
    if (i < 0) {
        int j;
        uint32_t cur = sig_at(s);
        for (j = 0; j < (int)mc_count; ++j)
            if (mc_sigs[j] == cur) {
                s[0] = s[1] = s[2] = 0;
                return 0;
            }
        return 0;
    }
    first = sig_at(s) != mc_sigs[i];
    if (first && defaults) {                /* a first signing: the client's knob defaults */
        const uint8_t *d = mc_defaults[i];
        for (k = 0; k < 6; ++k) {
            s[KNOBS1 - SIG + k] = d[k];
            s[KNOBS2 - SIG + k] = d[6 + k];
        }
    }
    s[0] = (uint8_t)(mc_sigs[i] >> 24);
    s[1] = (uint8_t)(mc_sigs[i] >> 16);
    s[2] = (uint8_t)(mc_sigs[i] >> 8);
    return first;
}

/* The machine change's init (CX OSC's rule, Tim, 10 Oct 2026: "all the parameters, including any LFO
 * settings, should be set to init"; modules/machines/trkinit.inc is the same for the HOOKS machines):
 * track t's AMP, AMP SETUP, LFO page and LFO SETUP at the stock new-track values, in the Part at p and its
 * battery copy at c, read from the stock descriptors as the stock Part initialiser (0x40005638) writes
 * them. FX1 / FX2 and the locks are kept. In the playing Part the live lane gets them too, with FLEX's
 * knob bytes, their value words (byte << 8) and the slew counters cleared: the frame builder refreshes
 * the lane from the Part only at a trig from another bank or Part. */
enum {
    LFO_DEFS = 0x400d37f6u + 0x5eu,     /* the stock LFO page descriptor's twelve defaults */
    AMP_DEFS = 0x400d3988u + 0x5eu,     /* the stock AMP page descriptor's */
    PAGE1 = 0x11au,                     /* Part + 24 * track: LFO (6), AMP (6), FX1 (6), FX2 (6) */
    PAGE2 = 0x2f2u,                     /* Part + 30 * track: PMTR / WAVE (6), AMP SETUP (6), FX SETUP (12), MULT / TRIG (6) */
    CURVALS = 0x80000810u, CV_STRIDE = 72u, CV_SETUP = 0x20u, CV_LFO = 6u, CV_P2 = 38u, CV_MT = 62u,
    CV_WORDS = 0x80000a50u,             /* + 64 * track */
    CV_SLEW = 0x80000db4u,              /* + 32 * track: a long per four lane bytes */
};

static void trk_init(volatile uint8_t *p, volatile uint8_t *c, unsigned t)
{
    const volatile uint8_t *lfo = ADDR(LFO_DEFS), *amp = ADDR(AMP_DEFS);
    volatile uint8_t *lane = 0;
    volatile uint16_t *words = 0;
    unsigned k;
    uint8_t v;
    if (bank_ok() && p == part_base()) {
        lane = ADDR(CURVALS + CV_STRIDE * t);
        words = (volatile uint16_t *)ADDR(CV_WORDS + 64u * t);
    }
    for (k = 0; k < 12; ++k) {              /* page 1: SPD1..3 DEP1..3, then ATK HOLD REL VOL BAL XVOL */
        v = k < 6 ? lfo[k] : amp[k - 6];
        p[PAGE1 + 24u * t + k] = c[PAGE1 + 24u * t + k] = v;
        if (lane) {
            lane[CV_LFO + k] = v;
            words[CV_LFO + k] = (uint16_t)(v << 8);
        }
    }
    for (k = 0; k < 30; ++k) {              /* page 2: PMTR / WAVE, AMP SETUP, MULT / TRIG (FX SETUP kept) */
        if (k >= 12 && k < 24)
            continue;
        v = k < 6 ? lfo[6 + (k & 1u)] : k < 12 ? amp[k] : lfo[8 + (k & 1u)];
        p[PAGE2 + 30u * t + k] = c[PAGE2 + 30u * t + k] = v;
        if (lane)
            lane[k < 24 ? CV_P2 + k : CV_MT + k - 24u] = v;
    }
    if (lane) {
        for (k = 0; k < 6; ++k) {
            lane[k] = p[KNOBS1 + 30u * t + k];
            words[k] = (uint16_t)(p[KNOBS1 + 30u * t + k] << 8);
            lane[CV_SETUP + k] = p[KNOBS2 + 30u * t + k];
        }
        for (k = 0; k < 5; ++k)
            U32(CV_SLEW + 32u * t + 4u * k) = 0;
    }
}

/* A commit of row `row` on track t of a Part: signs the track for a client's
 * row and returns the machine to store (the client's base), else clears a
 * client's signature and returns the row. The same client again keeps the
 * patch.
 *
 * Choosing a client's row on another machine's track asks first. Past its
 * limit (the Part's other tracks hold that many of it already) it shows
 * MACHINE LIMIT and stores the base unsigned. A client's admit hook that
 * refuses the track shows its message, and nothing changes: the track's
 * machine is stored again.
 *
 * A change to or from a client gives the track the new machine's init: the
 * client's knob defaults (FLEX's when it leaves for a stock machine) and
 * trk_init. A client with a change hook does its own instead: the hook runs
 * on leaving, while the track is still the client's, and on entering, once
 * it is; MACHINES writes neither defaults nor trk_init for that side. A track
 * leaving a client without the hook for one with it gets FLEX's defaults
 * first. A first signing calls the client's sign hook, on the Part then its
 * copy. */
unsigned mc_commit(volatile uint8_t *part, unsigned t, unsigned row)
{
    int i = row >= ROW0 && row - ROW0 < mc_count ? (int)(row - ROW0) : -1;
    uintptr_t off = (uintptr_t)part - U32(BANK_PTR) - PART_OFF;
    unsigned store = i >= 0 ? base_of((unsigned)i) : row;
    if (t < TRACKS) {
        volatile uint8_t *c = ADDR(PART_CS1 + off);
        int was = mc_client(part, t);
        unsigned k;
        int first, first_c, enter, leave;
        if (i >= 0 && was != i) {
            if (over_limit(part, i, t)) {
                FN(NOTIFY, const char *, uint32_t)(limit_msg, 0x30);
                i = -1;
            } else if (mc_admits[i]) {
                const char *msg = (const char *)mc_call_admit(mc_admits[i], part, t, &mc_sigs[i]);
                if (msg) {
                    FN(NOTIFY, const char *, uint32_t)(msg, 0x30);
                    return part[MACHINE + t];
                }
            }
        }
        enter = i >= 0 && was != i && mc_changes[i];
        leave = was >= 0 && was != i && mc_changes[was];
        if (leave)
            mc_changes[was](part, c, t, 0);
        first = sign_one(part + SIG + 30u * t, i, !enter);
        first_c = sign_one(c + SIG + 30u * t, i, !enter);
        if (was != i) {
            if (was >= 0 && !leave && (i < 0 || enter)) {   /* FLEX starts clean */
                const volatile uint8_t *d = ADDR(FLEX_DEFAULTS);
                for (k = 0; k < 6; ++k) {
                    part[KNOBS1 + 30u * t + k] = c[KNOBS1 + 30u * t + k] = d[k];
                    part[KNOBS2 + 30u * t + k] = c[KNOBS2 + 30u * t + k] = d[6 + k];
                }
            }
            if (i >= 0 ? !enter : was >= 0 && !leave)
                trk_init(part, c, t);
            if (enter)
                mc_changes[i](part, c, t, 1);
        }
        if (i >= 0 && mc_signs[i]) {
            if (first)
                mc_signs[i](part, t);
            if (first_c)
                mc_signs[i](c, t);
        }
    }
    return store;
}

/* The page of the client at row `row` for the machine byte at type_ptr. */
uint32_t mc_page(unsigned row, const volatile uint8_t *type_ptr)
{
    return mc_pages[row - ROW0](type_ptr);
}

/* While the base's slot list is open from a client's row, mc_pb_table[base] is
 * the client's page, so the SETUP knobs beside the list stay the client's. */
void mc_pick_page(void)
{
    unsigned base;
    uint32_t page;
    if (mc_pick) {
        base = base_of(mc_pick - ROW0);
        page = mc_page(mc_pick, bank_ok() ? part_base() + MACHINE + (U8(UI_TRACK) & 7u) : 0);
        if (mc_pb_table[base] != page) {
            if (!mc_pb_held) {
                mc_pb_saved = mc_pb_table[base];
                mc_pb_held = (uint8_t)(base + 1u);
            }
            mc_pb_table[base] = page;
        }
    } else if (mc_pb_held) {
        mc_pb_table[mc_pb_held - 1u] = mc_pb_saved;
        mc_pb_held = 0;
    }
}

/* Each client's page for the UI track as its row's, for the stock code that
 * reads mc_pb_table by row (SETUP's editor and drawer). A client calls it when
 * its page changes between ticks. */
void mc_publish(void)
{
    const volatile uint8_t *ptr = bank_ok() ? part_base() + MACHINE + (U8(UI_TRACK) & 7u) : 0;
    unsigned i;
    for (i = 0; i < mc_count; ++i)
        mc_pb_table[ROW0 + i] = mc_pages[i](ptr);
}

/* The UI tick: the pages, a pick's page, then each client's own tick. A pick
 * ends when SRC SETUP's window is no longer the one it began in: NO or
 * FUNC + SRC close SRC SETUP with the slot list open, and LEFT is never seen. */
void mc_ui_tick(void)
{
    unsigned i;
    if (mc_pick && U32(SRC_WIN) != mc_pick_win)
        mc_pick = 0;
    mc_publish();
    mc_pick_page();
    for (i = 0; i < mc_count; ++i)
        if (mc_ticks[i])
            mc_ticks[i]();
}

/* The Part validator sees the base's defaults on a signed track's 12 knob
 * bytes (its ranges would clamp a client's values), then they are put back;
 * a client's keep hook saves and restores any other byte it borrows. A Part
 * with more of a client's tracks than its limit, or more counted tracks than
 * mc_part_limit, keeps the first in track order; the rest are unsigned with
 * the base's defaults and play as the base. */
extern int mc_stock_validate(void *part);
int mc_validate(uint8_t *part)
{
    uint8_t saved[TRACKS][12];
    const volatile uint8_t *stock = ADDR(FLEX_DEFAULTS);
    unsigned t, k;
    int who[TRACKS], result;
    for (t = 0; t < TRACKS; ++t) {
        who[t] = mc_client(part, t);
        if (who[t] >= 0 && mc_limits[who[t]]) {
            unsigned before = 0, all = 0, u;
            for (u = 0; u < t; ++u) {
                before += who[u] == who[t];
                all += who[u] >= 0 && mc_limits[who[u]] != 0;
            }
            if (before >= mc_limits[who[t]] || all >= mc_part_limit) {
                part[SIG + 30u * t] = part[SIG + 30u * t + 1] = part[SIG + 30u * t + 2] = 0;
                for (k = 0; k < 6; ++k) {
                    part[KNOBS1 + 30u * t + k] = stock[k];
                    part[KNOBS2 + 30u * t + k] = stock[6 + k];
                }
                who[t] = -1;
            }
        }
        if (who[t] < 0)
            continue;
        for (k = 0; k < 12; ++k) {
            unsigned at = (k < 6 ? KNOBS1 : KNOBS2) + 30u * t + k % 6u;
            saved[t][k] = part[at];
            part[at] = stock[k];
        }
        if (mc_keeps[who[t]])
            mc_keeps[who[t]](part, t, 0);
    }
    result = mc_stock_validate(part);
    for (t = 0; t < TRACKS; ++t) {
        if (who[t] < 0)
            continue;
        for (k = 0; k < 12; ++k)
            part[(k < 6 ? KNOBS1 : KNOBS2) + 30u * t + k % 6u] = saved[t][k];
        if (mc_keeps[who[t]])
            mc_keeps[who[t]](part, t, 1);
    }
    return result;
}
