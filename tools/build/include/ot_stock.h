/* The 1.40C's addresses that more than one C module uses, and the access
 * macros they all use. tools/build/c_unit.py puts this directory on every
 * C module's include path. One home per address: a module includes this
 * header and keeps only the addresses it alone uses. The compiler refuses a
 * module's own name that repeats one of these, so a name means one address
 * in every module.
 *
 * An address is added here once a second module needs it, under the name
 * and comment the two agree on. Reads no firmware: these are numbers.
 */
#ifndef OT_STOCK_H
#define OT_STOCK_H

#include <stdint.h>

/* ---- access ---------------------------------------------------------- */

#ifndef ADDR
#define ADDR(a) ((volatile uint8_t *)(uintptr_t)(a))
#endif
#define U8(a)  (*(volatile uint8_t *)ADDR(a))
#define U16(a) (*(volatile uint16_t *)ADDR(a))
#define U32(a) (*(volatile uint32_t *)ADDR(a))
/* A stock routine at `addr`, called with these argument types. */
#define FN(addr, ...) ((uint32_t (*)(__VA_ARGS__))(uintptr_t)(addr))
/* The platform leaves a unit's .bss as the boot left it, nonzero on the unit
 * (TRAPS trap-dram-bss): state read before the unit first writes it lives in
 * .data. */
#define DATA __attribute__((section(".data")))

/* ---- the project: bank, Part, track ------------------------------------ */

enum {
    BANK_PTR       = 0x46c82456u, /* long: -> the current bank in DRAM (MIDI_TRACKS.md: B) */
    BANK_BLOB      = 0x400e21e0u, /* bank 0 in DRAM; bank b at + b * BANK_STRIDE */
    BANK_STRIDE    = 0x9b340u,
    PART_OFF       = 0x8ed80u,    /* the working Parts in a bank */
    PART_STRIDE    = 0x18b2u,     /* a Part */
    PART_CS1       = 0x100a4eceu, /* the battery-backed copy of the working Parts (PARTS.md 1) */
    UI_BANK        = 0x80000002u, /* byte: the bank the UI shows */
    UI_TRACK       = 0x100b14ccu, /* byte: the track the pages edit (MIDI_TRACKS.md) */
    UI_PART        = 0x100b14cfu, /* byte: the Part the pages edit (low two bits) */
    MIDI_MODE      = 0x80000012u, /* long: nonzero in MIDI mode */
    PROJECT_EDITED = 0x100f8598u, /* long 1: the project edited (the lock editor's, 0x40050ea0) */
    LOCKS_DONE     = 0x40027e00u, /* (): after a lock is written (the lock editor's call) */
    F_COPY         = 0x40016388u, /* (dst, src, 0) -> < 0 error: a file copied */
    QUEUE_POST     = 0x40000c3cu, /* (queue, record): an event to a task's queue */
};

/* ---- the sequencer ----------------------------------------------------- */

enum {
    SEQ_TRANSPORT = 0x800065b8u,  /* long: 0 stopped, 1 playing */
    STEP_COUNT    = 0x800064d0u,  /* + t: the audio track's step counter, a byte; the step handler
                                   * runs one step ahead of the trig (TRAPS trap-step-ahead) */
    TEMPO24       = 0x80001814u,  /* long: the project tempo, 24 x BPM (RECORDER.md) */
};

/* ---- the machines ------------------------------------------------------ */

enum {
    PB_TABLE      = 0x400d5f38u,  /* the PLAYBACK page of each machine row */
    FLEX_DEFAULTS = 0x400d320cu,  /* FLEX's PLAYBACK defaults */
};

/* ---- the keys and pages ------------------------------------------------ */

enum {
    FUNC_HELD  = 0x46c7dd26u,     /* long: nonzero while [FUNCTION] is down */
    TRIG_HELD  = 0x460d174au,     /* u16: the trig keys held, bit k = trig k + 1 */
    STEP_PAGE  = 0x460d174cu,     /* long: the step of trig key 1 on the page shown (STEP_LOCKS.md) */
    PAGE_SHOWN = 0x460d1684u,     /* long: the page key shown, 0 = SRC */
    SETUP_WIN  = 0x400bcd14u,     /* -> the setup window's record, +8 nonzero while open */
};

/* ---- windows and drawing (y counts from the bottom) -------------------- */

enum {
    SCRDIRTY = 0x46c7c72cu,       /* long 1: the screen is drawn again */
    WCREATE  = 0x4005829cu,       /* (w, h, dx, dy, class, closed) -> handle, centred + (dx, dy) */
    WDESTROY = 0x40055db4u,       /* (&handle): handle = 0, the screen redrawn */
    WTITLE   = 0x40057c84u,       /* (window, title, 0): its frame and title band */
    WINSIDE  = 0x400356a8u,       /* (surface): the inside cleared */
    LPUSH    = 0x40031494u,       /* (layer): the keys' layer pushed */
    LPOP     = 0x4003146cu,       /* (): and popped */
    CLEAR    = 0x40035624u,       /* (surface) */
    TEXT     = 0x40012bd8u,       /* (font, surface, x, y, limit, text); y = the bottom row */
    TWIDTH   = 0x40012f30u,       /* (font, limit, text) -> pixels */
    FILL     = 0x40012254u,       /* (surface, x1, y1, x2, y2, mode): 1 set, 0 clear, -1 toggle */
    RULE     = 0x40011910u,       /* (surface, x1, y, x2, rows): a rule from x1 to x2 */
    FONT     = 0x400ba876u,       /* the small UI font */
    ARROW_UP = 0x400b4315u,       /* PERSONALIZE's scroll arrows */
    ARROW_DOWN = 0x400b4317u,
    NOTIFY   = 0x4005a2b8u,       /* (text, ticks): stock's toast; 0x30, about 0.8 s */
};

#endif
