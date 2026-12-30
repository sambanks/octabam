// The machine RUNNING: the firmware's own scheduler, its tasks, its timers.
//
// This is the C++ counterpart of `tools/emu/emu_rtos.py`'s `Rtos` class, and route
// A is the oracle (`git show 3ceba41:docs/history/COLDFIRE_PORT.md`; route A retired 26 Sep 2026, 60509404). Everything here is a translation
// of a named piece of that file, with its measurements and its warnings
// carried across rather than summarised.
//
// ⚠️ ONE DELIBERATE DIFFERENCE FROM ROUTE A, and it is the only one: route A
// hand-rolls exception entry and exit (`_push`, `_pop`) because Unicorn's
// CFV4E will not dispatch them -- its VBR is a no-op and its `rte` never
// arrives. The vendored Musashi DOES both: `m68ki_stack_frame_0000` has the
// ColdFire 2-longword frame (format `4 | A7[1:0]`, vector, SR, then PC --
// MCF5206e UM 3.4) and `m68ki_jump_vector` reads REG_VBR, which the firmware
// sets itself with a `movec %a0,%vbr` at 0x40000db6. So this port lets the
// CPU take its own exceptions, which is the hardware mechanism rather than a
// model of it. The oracle diff is what proves the two agree; if it ever
// disagrees, THAT is the finding, and the hand-rolled path is the fallback.
//
// Time is counted in SAMPLES, as route A counts it, because the two clocks the
// firmware cares about are fixed ratios of the sample clock. Instructions per
// sample (`ips`) is a knob with a default, not a truth.
#pragma once

#include <algorithm>
#include <array>

#include <cstdint>
#include <functional>
#include <string>
#include <fstream>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include "card.h"
#include "machine.h"
#include "periph.h"
#include "usb.h"

namespace ot
{
	// The kernel, byte-exact (docs/history/RTOS_FORK.md §2, and route A's own header).
	inline constexpr uint32_t g_vbr       = 0x40000000;		// [0x400b9668], set at 0x40000db6
	inline constexpr uint32_t g_sched     = 0x40000550;		// one handler for trap #0 and PIT0
	inline constexpr uint32_t g_schedRte  = 0x400005a6;		// the scheduler's rte: a task is (re)entered
	inline constexpr uint32_t g_create    = 0x400005fc;		// create(tcb, entry, prio, stack, size)
	inline constexpr uint32_t g_curTcb    = 0x800068fc;		// current TCB
	inline constexpr uint32_t g_mainSpin  = 0x4001fc9c;		// `bras .` -- main's park, the idle point
	inline constexpr uint32_t g_mainTcb   = 0x46c7ae84;
	inline constexpr uint32_t g_bootTcb   = 0x46c7ae30;		// the context the first trap saves
	inline constexpr uint32_t g_handoff   = 0x40000e46;		// the boot's trap #0

	inline constexpr uint32_t g_kernelPost    = 0x40000c3c;	// post(queue, msg): never blocks
	inline constexpr uint32_t g_sysQueue      = 0x460d17ae;	// the sys task's command queue
	inline constexpr uint32_t g_sysMsgScratch = 0x46c00000;	// scratch for a hand-built message
	inline constexpr uint32_t g_ataSource     = 54;			// INTC1 source 54 -> vector 0xb6

	// The project load, from `emu_card.py`'s constants.
	inline constexpr uint32_t g_cardReady   = 0x460d1cb8;	// := 1 after a successful init+mount
	inline constexpr uint32_t g_setName     = 0x100f8480;	// current SET folder (0x104 bytes)
	inline constexpr uint32_t g_projectName = 0x100f8378;	// current PROJECT folder
	inline constexpr uint32_t g_postLoad    = 0x40023c7c;	// (name*) -> posts engine command 4
	inline constexpr uint32_t g_partPtr     = 0x46c82456;	// null until a project loads
	// The engine's command loop: a queue receive (`pea 0x460d17ce / jsr
	// 0x40000d00` at 0x4008484e) and a `jmp` through the 45-entry table at
	// 0x40084870; every handler ends by jumping back to the receive. LOAD
	// Measured 28 Sep 2026:
	// Octakit's post-load persistence work (her banks-load wrapper's
	// load-or-migrate, 2.7 G instructions of card writes on a fresh card)
	// runs inside that handler, and a fixed load budget left it running
	// into the transport, her lifecycle QUIESCED and every page-1 write
	// dropped as busy (bottleservice's CC 40/41 at --ata-latency 8).
	// PROJECT is entry 4 = 0x40085336. The receive blocks when the queue's
	// count (`tstl 4(queue)` at 0x40000d1c) is zero, so the load is COMPLETE
	// when the engine has entered the handler and is next at the receive
	// with an empty queue: the handler's own return is followed at once by
	// a second command sys posted while it ran (Octakit's background
	// banks-load path, ~360 M instructions, the hosts muted throughout).
	inline constexpr uint32_t g_engineQueue   = 0x460d17ce;
	inline constexpr uint32_t g_engineReceive = 0x4008484e;
	inline constexpr uint32_t g_loadHandler   = 0x40085336;

	// ✅ O7b, 8 Sep 2026. `sys`'s media case reloads the current project when
	// one is named: `0x4006203a` calls `0x40056744` and, if it answers ZERO,
	// calls `0x4002574c` -- which is `if(strlen(0x100f8378)) post LOAD
	// PROJECT`. So whether a mount triggers a SECOND full load depends on
	// nothing but whether the project NAME has been written by the time `sys`
	// next gets the CPU. `g_mediaCaseJoin` is where that decision rejoins the
	// case, and waiting for it is how the harness makes the order a CHOICE
	// instead of a race (see `Rtos::loadProjectLive`).
	inline constexpr uint32_t g_mediaCaseJoin = 0x40062050;
	inline constexpr uint32_t g_projectExists = 0x4002574c;	// if(strlen(name)) post LOAD PROJECT

	// -- M6c: the sequencer, from route A's own constants ------------------
	// The bank blobs in RAM: PART_PTR = g_bankBlob + bank * g_bankStride,
	// i.e. the CURRENT bank's data. 0x400e21e0 is bank A, 0x4017d520 bank B.
	// ⚠️ PART_PTR reads the bank-A base BEFORE any load, so a non-null
	// PART_PTR is not on its own evidence that a project loaded (O7).
	inline constexpr uint32_t g_bankBlob        = 0x400e21e0;
	inline constexpr uint32_t g_bankStride      = 635712;
	inline constexpr uint32_t g_curBank         = 0x80000002;
	inline constexpr uint32_t g_curPattern      = 0x80000004;
	inline constexpr uint32_t g_engineBankWrite = 0x40087d44;	// LOAD PROJECT writes PART_PTR from BANK= here
	inline constexpr uint32_t g_selectBankCase  = 21;			// sys table[20]: "select bank msg[1]"
	inline constexpr uint32_t g_setMainLevelCase = 4;			// sys table[3]: "set main level msg[1]" (O9b)
	inline constexpr uint32_t g_mainGainTable   = 0x80003c60;	// 10 longwords, gain:(-1-gain), read per voice by 0x4000cca4

	inline constexpr uint32_t g_fwTransport   = 0x4009b964;	// (arg) transport start/stop; start posts to the UI queue
	inline constexpr uint32_t g_fwStartTrack  = 0x4009b5c8;	// (track) the trig-key start of a PLAYS FREE track (pattern +0x54 set); returns at 0x4009b634 otherwise (12 Sep 2026)
	inline constexpr uint32_t g_fwSeqSelect   = 0x400a1030;	// sequencer select(bank, pattern): LOAD PROJECT's last step
	inline constexpr uint32_t g_fwSeqBank     = 0x800065bd;	// the sequencer's own playing bank byte
	inline constexpr uint32_t g_fwSeqPattern  = 0x800065be;	// ... and playing pattern
	inline constexpr uint32_t g_fwMidiSettings= 0x80000028;	// project MIDI byte: bit 0 = CLOCK RECEIVE
	inline constexpr uint32_t g_fwLiveNibble  = 0x46104d15;	// per-track byte a fired trig actually changes
	inline constexpr uint32_t g_fwTrigWords   = 0x46104d26;	// per-track word Bryan named; zero in every run so far
	// The sequencer tick: the frame handler's countdown expires and FORCES
	// INTC0 source 32, whose vector is 0x60 -- and the source is never
	// unmasked, because a forced request is not affected by the mask
	// (MCF54455RM rev 5 §17.2.3, and RTOS_FORK.md §8.2). Counting the
	// acknowledgements of that vector is counting ticks.
	inline constexpr uint8_t  g_tickVector    = 0x60;

	inline constexpr uint32_t g_intc0 = 0xfc048000, g_intc1 = 0xfc04c000;
	inline constexpr uint32_t g_pit0  = 0xfc080000, g_pit1  = 0xfc084000;
	inline constexpr uint32_t g_dtim  = 0xfc070000;		// DTIM0..3, 0x4000 apart; INTC0 sources 32..35
	inline constexpr double   g_busClockHz = 132e6;		// the internal bus clock the DMA timers count (CHIP.md)
	inline constexpr uint32_t g_dspi  = 0xfc05c000;
	inline constexpr uint32_t g_uart0 = 0xfc060000;		// MIDI IN (KERNEL.md: vector 0x5a, INTC0 source 26, RX ISR 0x400106ec)
	inline constexpr uint32_t g_uartA = 0xfc064000, g_uartB = 0xfc068000;

	// The tasks, as MEASURED under the real scheduler (route A's
	// EXPECTED_TASKS, 6 Sep 2026): tcb, entry, prio, stack, size, creator.
	// Main is created by the boot before any hook exists. ⚠️ RTOS_FORK §2's
	// table of eight was read from the five `jsr` create sites a literal scan
	// finds; the other five call through a register and were missed. Ten are
	// created.
	struct TaskSpec { uint32_t tcb, entry, prio, stack, size, creator; };
	extern const TaskSpec g_expectedTasks[10];

	const char* taskName(uint32_t _tcb);

	class Rtos
	{
	public:
		// ⚠️ `_frame` is OFF by default, as it is in route A, and the reason
		// is not caution: main's own boot tail unmasks INTC0 source 1
		// unconditionally (0x4001fc2e), so once the clock is modelled it
		// fires every 16 samples in EVERY run whether or not anything needs
		// the sequencer -- about 16x more dispatches, since PIT0's 220-sample
		// period is the coarsest timer otherwise. M6a's gate and the O5
		// serial comparison were both established without it. The register
		// state is real either way; only the model's assertion is gated.
		explicit Rtos(Machine& _m, double _ips = 3990.0, double _pitClockHz = 264e6,
			bool _frame = false);
		~Rtos();		// prints the burst counters on stderr when OT_BURST_STATS=1 (O15a)

		// A DELIBERATE DEPARTURE FROM ROUTE A, for the negative control only.
		// The gate compares the serial byte count, and a gate that has never
		// failed proves nothing (the standing rule, and why
		// `tools/verify/verify_bus.py` carries a selftest). `test_rtos` runs the
		// machine a second time with `clearTransmitInterrupt` false and
		// requires the count to CHANGE, which is what makes the comparison
		// evidence rather than decoration. Nothing but the test sets it.
		// `skipBootLogo` (12 Sep 2026, with the DMA-timer block): the boot-logo
		// animation times itself on DTIM3 and holds the CPU for 2.8 s of bus
		// clock; the all-ones stub it replaced made the logo leave on its
		// first pass, and every measurement in the tree was taken that way.
		// On by default so they stand: DTIM3 reads 2.8 s ahead
		// (DmaTimer::setBias, applied at install). `--boot-logo` runs the logo.
		struct Quirks { bool clearTransmitInterrupt = true; bool skipBootLogo = true; };
		void setQuirks(const Quirks& _q) { m_quirks = _q; }
		const Quirks& quirks() const { return m_quirks; }
		// 560 * 660,000: the logo loop's own units (DTCN3 / 660000.0, i.e. 5 ms
		// of the 132 MHz bus) one past its `cmpil #559` at 0x40055b74.
		static constexpr uint32_t g_bootLogoCounts = 369600000;

		// Install the models over the peripheral window and SEED them by
		// replaying every write the boot made into the stub. Route A's
		// `install()`; it must be called after the boot and before `run`.
		void install();

		enum class Stop { Gate, Time, Fault, Illegal };
		Stop run(double _ms, bool _untilGate = true);
		// The same loop -- idle skip included, which is what makes a frame
		// run cheap -- stopping on a caller's condition instead of the gate.
		// Returns Stop::Gate when the condition came true.
		//
		// O15e: `_changes` says WHAT CAN CHANGE THE CONDITION, and the caller
		// is answerable for it. `Anything`: the condition is asked before
		// every instruction, no bursts (the pre-O15e loop). `OnEvent`: it can
		// only change on an instruction that ends a burst anyway -- the CPU
		// acknowledging a vector (the frame count, the tick count, the ATA
		// count: the ack hook wakes), a peripheral access (touched), or a
		// write the Rtos watches for the purpose (`wakeOnWrite`) -- so it is
		// asked at every burst end and comes true on the same instruction,
		// at the same sample, as it did per instruction. A condition on plain
		// memory nobody watches is NOT an event: pass `Anything` or add the
		// watch first.
		enum class Changes { Anything, OnEvent };
		Stop runUntil(double _ms, const std::function<bool()>& _stop, Changes _changes = Changes::Anything);

		// Run until the PC is parked at main's spin -- what `callAsMain`
		// needs before it can borrow the slot.
		Stop runToMainSpin(double _ms = 5000.0);
		// A mod may DETOUR main's park: CF METER IDLE replaces the `jsr` at
		// g_mainSpin-6 with `jmp m_idle` and spins in its own DRAM loop, never
		// reaching the stock `bras .`. install() reads the site: a `jmp abs.l`
		// there makes [target, target+0x80) count as the park for the idle
		// skip, the burst end and runToMainSpin. A borrowed call still returns
		// to the stock `bras .` (intact behind the detour), where main then
		// parks for good; the meter's own idle accounting stops there.
		std::pair<uint32_t, uint32_t> spinRange() const { return {m_spinLo, m_spinHi}; }
		bool atSpin(const uint32_t _pc) const { return _pc == g_mainSpin || (_pc >= m_spinLo && _pc < m_spinHi); }

		// ---- the card ------------------------------------------------------
		// Interpose on the task-file window so the card raises INTRQ the way
		// ATA does (handler 0x40015304: one sector per interrupt, completion
		// signalled when the count reaches zero): asserted when a command
		// completes or a sector is ready, after each sector consumed with
		// more to come, and after each sector absorbed by a WRITE; cleared by
		// a read of the STATUS register, not the alternate status.
		//
		// ⚠️ This is route A's `cold_hooks=False` path: the kernel's own event
		// wait really blocks and the ATA interrupt really completes the
		// command. `emu_card.attach`'s `on_wait`/`on_nowait` shortcuts are
		// deliberately NOT translated -- they are for the cold detours, not
		// for a machine running its own RTOS.
		void attachCard(AtaCard& _card);
		void mapCardMemory();

		// ---- USB ---------------------------------------------------------
		// The device controller (usb.h), attached BEFORE install like the
		// card so the boot's replayed writes seed it. Without one the
		// window stays the all-ones stub every gate was measured against:
		// the firmware then sees no session and never brings the controller
		// up, which is the stock behaviour of every run to date.
		void attachUsb(UsbDevice& _usb) { m_usb = &_usb; }
		UsbDevice* usb() const { return m_usb; }
		// The firmware's own "USB DISK MODE is active" word (0x460e76a0,
		// set after it unmounted the card, cleared before it remounts),
		// polled so a run can log the attach/detach edges the host would see.
		void setUsbNotify(const std::string& _path) { m_usbNotify = _path; }

		// Borrow main's idle slot to call an OS subroutine the way a UI action
		// would, with the normal trap-dispatch loop still live underneath, so
		// any REAL wait inside the call runs correctly against every other
		// task and interrupt. Convention: retaddr at [sp], args at [sp+4]...
		//
		// ⚠️ ONLY for a call that CANNOT genuinely block. Main is priority 0
		// and never legitimately blocks on hardware, so it is the kernel's de
		// facto idle backstop and main being non-ready is a state the block
		// path never expects -- route A proved it the hard way by borrowing
		// main for a call that waits on a real timer: main blocked, nothing
		// else was ready either, and the scheduler dispatched a garbage TCB.
		// A call that CAN block belongs to a real task: post it a message.
		bool callAsMain(uint32_t _addr, const std::vector<uint32_t>& _args, uint32_t& _d0,
			uint64_t _budget = 4000000);
		bool postMessage(uint32_t _queue, uint32_t _msg, uint32_t& _d0);

		// Post to the SYS task's own queue the message its dispatch table
		// sends to the card case: it checks "card ready" and, if clear, calls
		// the card init FOR REAL from SYS's context (priority 1, safe to
		// block). msg[0]=16 selects the case; msg[1] must be non-zero to
		// reach it (`tstb a2@(1)`, else the handler returns having done
		// nothing).
		bool requestCardMount();

		// -- M6c: the sequencer under the real scheduler ---------------------
		// Turn the DSP frame clock on HERE, after the boot and the load, which
		// is where route A's `--sequencer` turns it on -- not from boot.
		// ✅ Route A cannot be run with it on from boot at all (a bare
		// `Rtos(frame=True)` faults on unmapped memory before anything has
		// primed its auto-map hook), so the from-boot form has no oracle.
		void setFrame(bool _on);
		// O9b: the frame edge comes from the DSP's bank-id word (core 0's
		// host port going non-empty outside a pull) instead of the 16-sample
		// timer. On hardware the frame handler reads that word with no ready
		// check, so the interrupt must be what announces it; a free-running
		// timer read a read-back data word as the bank id at frame 348 of
		// the first run that carried audio, and the firmware HALTED on it.
		void setFrameFromDsp(bool _on);

		// Switch the working bank through sys's own case -- the very message
		// the engine's reset posts with bank 0 (RTOS_FORK.md §7): PART_PTR :=
		// the bank's blob, the blob is copied into SRAM, the bank byte
		// follows. Returns the bank byte.
		uint8_t selectBankLive(uint32_t _bank, double _ms = 500.0);
		// O9b: sys command 4 = SET MAIN LEVEL (msg[1] = 0..127). Its handler
		// (case 0x40061e0a) fills the ten-entry main gain table at
		// 0x80003c60 from the curve at 0x400bcd90 -- the table every voice's
		// level is multiplied by in the frame builder (0x4000cca4), and the
		// one thing NEITHER emulator ever wrote: the load does not post it,
		// so every voice rendered at gain zero. Returns the table's first
		// entry afterwards (0 = the handler did not fill it; it skips the
		// fill when bit 0 of 0x8000004a is clear).
		uint32_t setMainLevelLive(uint32_t _level, double _ms = 200.0);

		// The sequencer's own bank/pattern select, the LOAD PROJECT handler's
		// LAST step. It writes the sequencer's playing bank/pattern -- the
		// bytes FW_START_TRACK and the step handler index the bank blob by.
		// ⚠️ Route A needs this re-issued after the load: by the time the
		// handler reaches its last step, `sys` has applied the engine's own
		// reset-time "select bank 0" in the handler's real card waits, so the
		// sequencer is left on bank A with an empty bank's pattern record.
		// It is COMPENSATION for an emulator ordering defect, not firmware
		// behaviour -- the unit comes up on the saved bank and plays it -- and
		// it goes when the load's timing is made faithful.
		std::pair<uint8_t, uint8_t> seqSelectLive(uint32_t _bank, uint32_t _pattern);

		// Clear the project's CLOCK RECEIVE bit so the sequencer runs on its
		// own clock. With it set -- as Sam's projects save it, the Rytm is
		// master -- the frame handler takes the external-clock path and the
		// countdown never moves: 400 frames, zero ticks, no trig.
		uint8_t internalClock();
		// MIDI IN: bytes onto UART0's receive queue, as the DIN input delivers them.
		void midiIn(const std::vector<uint8_t>& _bytes) { m_uart60.receive(_bytes); }
		// The panel link (UART1, 0xfc064000): bytes as the panel controller
		// sends them. Framing read out of the firmware's parser 0x4009228c
		// (17 Sep 2026): a header byte 0xTn then a payload -- T=2 key row n,
		// one byte = the row's 8 key states (key code = row*8 + bit, the
		// keymap at [0x46c901dc] is the identity); T=3 encoder n, one signed
		// delta byte (A..F = 0..5, LEVEL 6); T=4 the pot, one byte 0..255;
		// T=7 nine bytes, copied to 0x46100b48. The ISR 0x400109bc rings the
		// bytes and forces INTC0 source 37 for the parser.
		void panelIn(const std::vector<uint8_t>& _bytes) { m_uart64.receive(_bytes); }
		size_t panelPending() const { return m_uart64.pending(); }
		uint32_t panelImr() const { return m_uart64.imr(); }
		// Called every `_every` stepped or skipped instructions inside run():
		// where a live input source is read.
		void setPoll(std::function<void()> _fn, uint64_t _every = 4096) { m_poll = std::move(_fn); m_pollEvery = _every; }
		size_t midiPending() const { return m_uart60.pending(); }
		uint32_t midiImr() const { return m_uart60.imr(); }

		// Start the sequencer through the real tasks, the "M5 detour" §5
		// allows for M6c: FW_TRANSPORT(0)'s start case only sets state and
		// posts to the UI queue, and FW_START_TRACK(t) writes a per-track
		// state byte directly. Neither has a wait primitive on its path, so
		// both are safe under callAsMain.
		// ⚠️ 12 Sep 2026 (KEYMAP.md "the trig-row running light"): pattern
		// +0x54 + 2330·t is the per-track PLAYS FREE flag, not an "active"
		// flag. FW_TRANSPORT(0) sets up every track whose byte is ZERO
		// (0x4009bc76; a set byte skips the track), and FW_START_TRACK(t) is
		// the trig-key path that starts a track whose byte is SET (0x4009b630).
		// With the fixture's bytes all clear the eight calls below return at
		// 0x4009b634 having done nothing -- the trigs fire from FW_TRANSPORT
		// alone -- and setting the bytes before PLAY (the panel's
		// activate_tracks) is exactly what stops the sequencer from playing
		// any track: no step handler, no trigs-fired note, no trig LEDs.
		bool startTransportLive();

		// Set a trig on track 1 at `step` (1-64) in whichever bank PART_PTR
		// currently names: byte 7 - (step-1)/8, bit (step-1)%8 -- the layout
		// `ot_project.set_pattern_trig` writes on disk.
		uint8_t pokeTrig(uint32_t _step);

		// Watch the per-track live nibble and the trig words, keyed by this
		// machine's own frame count -- route A's `install_trig_log`.
		// Route A's `--watch-mem ADDR,LEN`: every write into a range, with the
		// sample, the task, the PC and the value. The counterpart instrument
		// to route A's, so a divergence can be diffed line for line instead of
		// reasoned about.
		// Route A's `--watch-pc`: the registers and the top of the stack each
		// time one of these addresses is ABOUT to execute -- so a hit on a
		// callee names its caller and its arguments. ⚠️ The check runs per
		// instruction, so it is guarded on the list being empty; with no
		// address watched it costs one compare.
		void watchPc(const std::vector<uint32_t>& _addrs);

		struct MemWrite { double sample; uint32_t tcb, pc, addr, val; uint8_t size; uint64_t instr; };	// instr: the machine's instruction count, the PC watch's clock (O9b)
		void watchMem(uint32_t _addr, uint32_t _len);
		const std::vector<MemWrite>& memWrites() const { return m_memWrites; }
		// MEMORY's gate (verify_reserve_writes): every write into the range
		// whose PC lies outside `_stock` ([begin, end) pairs, stock's own
		// code), kept to the first 10,000 and counted past that.
		void watchForeign(uint32_t _addr, uint32_t _len, std::vector<std::pair<uint32_t, uint32_t>> _stock);
		const std::vector<MemWrite>& foreignWrites() const { return m_foreignWrites; }
		uint64_t foreignCount() const { return m_foreignCount; }

		void installTrigLog();
		struct TrigWrite { uint64_t frame; uint32_t index, value, pc; };
		const std::vector<TrigWrite>& liveNibbleLog() const { return m_liveNibble; }
		const std::vector<TrigWrite>& trigWordsLog() const { return m_trigWords; }
		// Sequencer ticks: acknowledgements of vector 0x60.
		uint64_t ticks() const;

		// ⚠️ The SET name is an ABSOLUTE path on the card -- the firmware's
		// own default is "/PRESETS". Without the leading slash the project
		// loads (relative to the root) and then every bank is "missing",
		// because the loader has already changed into the project directory.
		void setNames(const std::string& _set, const std::string& _project);

		// The whole M6b sequence: park, ask SYS to mount, wait for the card
		// to come ready, set the names, and post LOAD PROJECT the way the UI
		// does. ⚠️ Deliberately does NOT call the "does SET/PROJECT exist"
		// helper: with no card it short-circuits, but once a card IS present
		// it does real FAT lookups and BLOCKS -- and borrowing main for a
		// call that blocks is the crash `callAsMain` warns about.
		// `savedBank` is the bank the engine parsed from the project file's
		// BANK= key and wrote to PART_PTR (-1 if that write never happened --
		// the load did not get that far); `finalBank` is the current bank at
		// the end of the run. ⚠️ THE TWO CAN DIFFER, and that is a real
		// cross-task ordering rather than a load failure: SYS consumes the
		// engine reset's queued "select bank 0" whenever the scheduler next
		// gives it the CPU, and if that is AFTER the BANK= parse it switches
		// the working bank back to A (RTOS_FORK.md §7).
		struct LoadResult { uint32_t ready = 0, partPtr = 0; bool posted = false; double ms = 0;
			int savedBank = -1; uint32_t finalBank = 0;
			// Did `sys`'s media case run before the name was written? If it
			// did not, the mount may have triggered a second load.
			bool mediaCaseSeen = false;
			std::string postWhy;
			// How the load's own run ENDED. Time is the ordinary case (the
			// budget ran out); Fault/Illegal say the machine stopped, which
			// the ATA counts alone cannot distinguish from a stall.
			// Gate = the LOAD PROJECT handler was entered and the engine is back
			// at its queue receive (the load is complete); Time = the budget ran
			// out first (`handlerEntered` says how far it got).
			Stop stop = Stop::Time; std::string stopWhy;
			bool handlerEntered = false; double handledMs = 0; uint64_t handledInstr = 0; };
		// ⚠️ `_namesEarly` DECIDES WHETHER THE PROJECT LOADS ONCE OR TWICE, and
		// it is a property of the HARNESS, not of the firmware. See
		// `g_mediaCaseJoin`: with the name already written when `sys` runs its
		// media case, the firmware reloads the project and the run issues
		// 12,373 ATA commands instead of 6,189. Both orders are real -- on the
		// unit the name is set long before a card goes in, so the reload IS
		// what hardware does -- but only one of them is comparable with route
		// A's own numbers, so `false` (the name written after the media case)
		// is the default and is what the O7 gate measures.
		LoadResult loadProjectLive(const std::string& _set, const std::string& _project,
			double _runMs = 6000.0, double _mountMs = 3000.0, bool _namesEarly = false);
		// Run until the PC reaches an address, or the budget runs out.
		Stop runToPc(uint32_t _pc, double _ms);

		// -- what the oracle compares ---------------------------------------
		struct Created { double sample; uint32_t tcb, entry, prio, stack, size, creator; };
		struct Dispatch { double sample; uint32_t tcb, pc; };

		// O18: THE DISPATCH RECORD, BOUNDED. One record per scheduler `rte`
		// (~1,000-2,500 per emulated second of play, 24 bytes each) used to be
		// kept for the life of the process -- the panel's child runs for hours.
		// Everything that is ever printed from it survives: the COUNT
		// (`size()`, the batch's "N dispatches" and the load's delta), the
		// FIRST 200 (the goldens' "dispatches" array, `writeGoldenJson`), the
		// LAST 14 (the batch's "dispatch tail") and the set of TCBs that ran
		// (`ran()`, the M6a gate). The first `g_head` records are kept whole
		// (a batch run never gets past them: boot 51, load ~24,400, a 3,000
		// frame render ~10,000 more), then a ring of the last `g_tail`; an
		// index that fell between answers a zero record, which no reader asks
		// for. `kept()` is the number actually held.
		class DispatchLog
		{
		public:
			static constexpr size_t g_head = 65536, g_tail = 4096;
			void push(const Dispatch& _d)
			{
				++m_count;
				m_ran.insert(_d.tcb);
				if(m_head.size() < g_head)
				{
					m_head.push_back(_d);
					return;
				}
				if(m_tail.empty())
					m_tail.resize(g_tail);
				m_tail[(m_count - 1 - g_head) % g_tail] = _d;
			}
			size_t size() const { return m_count; }
			bool empty() const { return m_count == 0; }
			size_t kept() const { return m_head.size() + std::min(m_count - m_head.size(), g_tail); }
			const Dispatch& operator[](const size_t _i) const
			{
				if(_i < m_head.size())
					return m_head[_i];
				if(_i < m_count && m_count - _i <= g_tail && !m_tail.empty())
					return m_tail[(_i - g_head) % g_tail];
				static const Dispatch s_none{};
				return s_none;
			}
			const std::unordered_set<uint32_t>& ran() const { return m_ran; }
		private:
			std::vector<Dispatch> m_head, m_tail;
			size_t m_count = 0;
			std::unordered_set<uint32_t> m_ran;
		};

		const std::vector<Created>& created() const { return m_created; }
		const DispatchLog& dispatches() const { return m_dispatches; }
		std::unordered_set<uint32_t> ran() const;
		std::pair<uint32_t, uint32_t> firstSwitch() const { return m_firstSwitch; }
		double sample() const { return m_sample; }
		double ms() const { return m_sample / g_sampleHz * 1000.0; }
		uint64_t pit0Fired() const { return m_pit0.fired(); }
		// DTIM1 is the LED countdown's 120 Hz clock, DTIM2 the soft-timer
		// dispatcher's one-second delay (periph.h, DmaTimer).
		const DmaTimer& dtim(size_t _n) const { return m_dtim[_n & 3]; }
		uint64_t dtimFired(size_t _n) const { return m_dtim[_n & 3].fired(); }
		uint64_t dtim1Fired() const { return m_dtim[1].fired(); }	// the UI tick (#424)
		uint64_t frameCount() const { return m_frameCount; }
		// Called as the CPU takes each frame interrupt (vector 0x41), with the new frame count: --frame-profile's rows
		// and --coverage-frames' window are cut here.
		void setFrameHook(std::function<void(uint64_t)> _fn) { m_frameHook = std::move(_fn); }
		bool framePending() const { return m_framePending; }
		const Intc& intc0() const { return m_intc0; }
		const Intc& intc1() const { return m_intc1; }
		uint64_t edmaStarted() const { return m_edma.started(); }
		Edma& edma() { return m_edma; }
		// O8 step 4: blocks the eDMA carried over the host port, and words a
		// read-back could not get from the DSP in time.
		uint64_t hostBlocksOut() const { return m_hostBlocksOut; }
		uint64_t hostBlocksIn() const { return m_hostBlocksIn; }
		uint64_t hostWordsOut() const { return m_hostWordsOut; }
		uint64_t hostWordsIn() const { return m_hostWordsIn; }
		uint64_t hostWordsShort() const { return m_hostWordsShort; }
		// O20: memory-to-memory eDMA copies made (channels with neither end in
		// the host-port window: the Echo Freeze Delay's ring fetches and writes).
		uint64_t memToMemBlocks() const { return m_m2mBlocks; }
		uint64_t memToMemBytes() const { return m_m2mBytes; }
		// ⚠️ THE COUNT THAT DECIDES WHETHER ANY OF IT MEANS ANYTHING. Blocks and
		// words moved say the plumbing runs; only a non-zero count says the
		// frames carry content. An end-of-run peek of the DSP's record buffer
		// cannot tell "the port sent zeros" from "the DSP consumed and cleared
		// it" -- these are counted at the moment of the move.
		uint64_t hostNonZeroOut() const { return m_hostNonZeroOut; }
		uint64_t hostNonZeroIn() const { return m_hostNonZeroIn; }
		void setDspDrainPacing(bool _on) { m_edma.setDrainPaced(_on); m_edma.setBusPaced(!_on); }
		void setBlockLog(bool _on) { m_blockLogOn = _on; }
		uint32_t tcdWords(uint32_t _ch) const;		// O17c: a host-port TCD's block in DSP words
		// O9d: every host-port block's CONTENT, binary, taken at the move
		// (a later peek cannot tell "nothing sent" from "consumed"). Record:
		// u8 dir('>'/'<'), u32 frame, u16 ch, u8 core, u32 ram, u32 nwords, u16[nwords].
		void setBlockDump(const std::string& _path) { m_blockDump.open(_path, std::ios::binary); }
		void flushBlockDump() { if(m_blockDump.is_open()) m_blockDump.flush(); }
		void closeBlockDump() { if(m_blockDump.is_open()) m_blockDump.close(); }
		const std::vector<std::string>& blockLog() const { return m_blockLog; }
		uint64_t ataInterrupts() const { return m_ataInterrupts; }
		bool ataLineAsserted() const { return m_ataIrq; }
		// Every access to the task-file window, in order, for diffing against
		// route A's: "R|W off size value pc". The first divergence names the
		// defect; reasoning about it does not.
		void setAtaTrace(bool _on) { m_ataTraceOn = _on; }
		// --no-post: the load is the firmware's own power-up one (the current bank
		// from CS1, the rest from the card); LOAD PROJECT is not posted.
		void setNoPost(bool _on) { m_noPost = _on; }
		// 4 Oct 2026: end the load at LOAD PROJECT's first handling, with the
		// engine's queued work (the other banks' background loads) still to
		// run -- the unit's state while the user starts working.
		void setLoadEarly(bool _on) { m_loadEarly = _on; }
		const std::vector<std::string>& ataTrace() const { return m_ataTrace; }

		uint64_t idleSkips() const { return m_idleSkips; }
		// O15a: the burst loop's own bookkeeping (a mechanism count like the
		// idle skips, never firmware behaviour). `bursts` bursts ran
		// `burstInstr` instructions between them; `exactInstr` went through
		// stepOnce (the entry step, the horizon tails, the gated/untilGate
		// runs); a burst ended on a peripheral access, a wake (ack, host word),
		// the horizon, or the PC landing on main's spin.
		// O15e adds two ends: the M6a gate went dirty (a create or a dispatch
		// under `run(_ms, true)`), and the PC reached a caller's address
		// (`runToPc`, `runToMainSpin`, `callAsMain`'s return).
		struct BurstStats { uint64_t bursts = 0, burstInstr = 0, exactInstr = 0,
			endPeriph = 0, endWake = 0, endHorizon = 0, endSpin = 0, endGate = 0, endPc = 0,
			exactWake = 0, exactBySrc[8] = {}; };	// O17 diagnostic: exact steps by cause (a wake, or the horizon source: frame/ata/pit/dtim/edma)
		const BurstStats& burstStats() const { return m_burstStats; }
		// O18: the sizes of every record the Rtos, its machine, its card and
		// its co-processor keep -- one line. OT_MEMSTAT=1 prints it on stderr
		// at the end of every `run()` and when the Rtos is destroyed; the
		// memory instrument that found the panel child's growth.
		std::string memStat() const;
		static bool memStatOn();
		// The knobs, read once from the environment: OT_BURST = the quantum
		// (default 4096; 0 = every instruction exact, the pre-O15a loop),
		// OT_STEPFAST=0 = Machine::step inside bursts (diagnosis only).
		static int burstQuantum();
		static double midiOutByte();
		static bool burstStepFast();
		static bool dspSyncAtTick();		// O16c: OT_DSP_SYNC=0 = no per-burst sync of a lazy pair (a measurement knob)
		uint64_t forces() const { return m_forces; }
		uint32_t currentTcb() { return curTcb(); }
		void setAtaLatency(double _samples) { m_ataLatency = _samples; }
		void armPcRing(size_t _size, uint64_t _budget) { m_pcRing.assign(_size, 0); m_pcRingBudget = _budget; }
		// Arm the ring HERE rather than at the first ATA command: the frame
		// handler runs long after the load, and "what did the one frame we
		// took actually do" is a different question from "what did the ISR do".
		void armPcRingNow(size_t _size) { m_pcRing.assign(_size, 0); m_pcRingPos = 0; m_pcRingArmed = true; }
		const std::vector<uint32_t>& pcRing() const { return m_pcRing; }
		size_t pcRingPos() const { return m_pcRingPos; }
		bool pcRingArmed() const { return m_pcRingArmed; }
		// Every vector the CPU acknowledged: (sample, vector, level, tcb, pc it
		// interrupted, slot contents). Which handler an interrupt actually
		// went to is a measurement, not a table lookup.
		struct Ack { double sample; uint8_t vector, level; uint32_t tcb, pc, slot; };
		const std::vector<Ack>& acks() const { return m_acks; }
		size_t seeded() const { return m_seeded; }
		size_t serialSent() const { return m_uart64.tx().size() + m_uart68.tx().size(); }
		const std::vector<uint8_t>& serialTxA() const { return m_uart64.tx(); }
		// The panel's own wire, both ways, for a driver outside the run loop
		// (main.cpp's --interactive): `uartA().rxPush(row); rxPush(mask)` is a
		// matrix report, `serialTxA()` past a cursor is what the panel would
		// have drawn. And the DSPI, for its RTC.
		Uart& uartA() { return m_uart64; }
		Dspi& dspi() { return m_dspi; }
		bool frameOn() const { return m_frame; }
		const std::vector<uint8_t>& serialTxB() const { return m_uart68.tx(); }
		const std::vector<uint8_t>& serialTx0() const { return m_uart60.tx(); }	// MIDI OUT: every byte the firmware wrote to UART0's transmitter
		size_t serialA() const { return m_uart64.tx().size(); }
		size_t serialB() const { return m_uart68.tx().size(); }
		const std::string& why() const { return m_why; }

		// Route A's `gate_m6a`: every expected task created with its fields,
		// every TCB dispatched at least once, and the first switch boot->main.
		bool gate(std::vector<std::string>* _problems = nullptr) const;

		void writeGoldenJson(const std::string& _path) const;

		// The M6c facts as JSON (oracle.sh byte-compares them): the trig log with frame
		// numbers relative to the transport start, the tick count, the frames
		// run, and the four bank/pattern bytes.
		struct M6c { uint64_t frame0 = 0, ticks0 = 0, frames = 0, ticks = 0;
			int savedBank = -1; uint32_t finalBank = 0, seqBank = 0, seqPattern = 0; };
		void writeM6cJson(const std::string& _path, const M6c& _m) const;

	private:
		uint32_t curTcb();
		bool peripheralRead(uint32_t _addr, uint8_t _size, uint32_t& _out);
		void peripheralWrite(uint32_t _addr, uint8_t _size, uint32_t _val, bool _replay);
		// O15e: ONE loop for every way the machine is run. Before it, the
		// plain run had the bursts (O15a) and the five other loops -- the
		// gated run, runUntil, runToMainSpin, callAsMain, and the waits in
		// loadProjectLive / selectBankLive / setMainLevelLive -- each stepped
		// exactly, one stepOnce per instruction. They differ only in WHEN THEY
		// STOP, which a RunSpec spells out; the stepping, the idle skip and
		// the bursts are the same code, so what O15a proved for the plain run
		// holds for all of them. Stop::Gate = a condition came true, Stop::
		// Time = the sample or instruction budget ran out, Illegal/Fault as
		// before. `m_why` is set only where the old loop set it (`whyGate`,
		// `whyTime`; null = leave it).
		struct RunSpec
		{
			double ms = 0.0;						// the sample budget from entry (hasEnd)
			bool hasEnd = true;
			uint64_t budget = 0;					// an instruction budget (0 = none): callAsMain
			bool untilGate = false;					// the M6a gate, asked when m_gateDirty
			uint32_t pc = 0;						// stop BEFORE executing this address (pcArmed)
			bool pcArmed = false;
			uint32_t pcLo = 0, pcHi = 0;			// ... or any address in [pcLo, pcHi) (the detoured park)
			const std::function<bool()>* stop = nullptr;	// the caller's condition, asked before each instruction
			bool stopOnEvent = false;				// ... and it can only change on a burst-ending instruction: bursts stay on
			bool idleSkip = true;					// advance the clock over main's idle park
			bool needInstall = true;				// the public entry points refuse an uninstalled Rtos
			const char* whyGate = nullptr;
			const char* whyTime = nullptr;
		};
		Stop runLoop(const RunSpec& _s);
		// Arm a write watch that wakes the burst loop (`m_wake`) on any store
		// into [addr, addr+len): a memory condition then changes only on an
		// instruction that ends its burst, and `Changes::OnEvent` is honest
		// for it. Once, per range (`_armed`); watches are never removed.
		void wakeOnWrite(uint32_t _addr, uint32_t _len, bool& _armed);
		void tickTimers();
		// One instruction plus everything the run loop does around it, so a
		// borrowed call runs against the same live machine the loop does.
		bool stepOnce();
		bool deliver();
		bool anyPending() const;
		bool nextExpiry(double& _out) const;
		double nextEvent() const;
		mutable uint8_t m_horizonSrc = 0;	// O17 diagnostic: which source nextEvent() answered with (0 frame, 1 ata, 2 pit, 3 dtim, 4 edma)
		void recordCreate();

		Machine& m_machine;
		double m_ips;
		double m_sample = 0.0;

		Pit m_pit0, m_pit1;
		DmaTimer m_dtim[4] = {{"DTIM0", g_busClockHz, 256.0 * g_sampleHz}, {"DTIM1", g_busClockHz}, {"DTIM2", g_busClockHz}, {"DTIM3", g_busClockHz}};
		Edma m_edma;
		Intc m_intc0, m_intc1;
		Uart m_uart60{"UART@fc060000", g_uart0}, m_uart64{"UART@fc064000", g_uartA}, m_uart68{"UART@fc068000", g_uartB};
		Dspi m_dspi;
		std::array<int, 16> m_kickSel = {};		// which core each channel was kicked against
		uint64_t m_hostBlocksOut = 0, m_hostBlocksIn = 0, m_hostWordsOut = 0, m_hostWordsIn = 0, m_hostWordsShort = 0;
		uint64_t m_hostNonZeroOut = 0, m_hostNonZeroIn = 0;
		struct PendingOut { uint32_t saddr = 0; std::vector<uint16_t> hw; uint64_t nonZero = 0; double kicked = 0.0; };
		std::array<PendingOut, 16> m_pendingOut;
		bool m_blockLogOn = false;
		std::vector<std::string> m_blockLog;
		std::ofstream m_blockDump;
		void noteBlock(char _dir, uint32_t _ch, uint32_t _ramAddr, const std::vector<uint16_t>& _hw,
			uint64_t _nonZero, const std::string& _note);
		void installHostPortMover();
		// O20: a memory-to-memory eDMA channel's copy (the delay's ring taps).
		void copyMemToMem(uint32_t _ch, uint32_t _saddr, uint32_t _daddr);
		uint64_t m_m2mBlocks = 0, m_m2mBytes = 0;
		AtaCard* m_card = nullptr;
		UsbDevice* m_usb = nullptr;
		std::string m_usbNotify;
		bool m_usbActive = false;
		uint64_t m_nextUsbPoll = 0;
		double m_usbNextSof = 0.0;
		double m_usbNextIso = 0.0;
		unsigned m_usbMissRun = 0;
		// ⚠️ INTRQ IS NOT INSTANTANEOUS, and the firmware depends on it. The
		// driver writes the command and THEN calls the RTOS event wait; a
		// drive that asserted INTRQ on the same instruction would run the ISR,
		// signal the event, and finish before the waiter ever waits -- and the
		// wait then blocks forever on a signal that already happened.
		// Measured 8 Sep 2026: that is exactly what this port did (1 IDENTIFY,
		// card-ready never set). Route A survives it only by accident of
		// granularity -- it delivers interrupts at burst boundaries, which
		// gives the caller time to reach the wait. A real CF card takes tens
		// of microseconds to fetch a sector, so the latency below is the
		// PHYSICAL behaviour and route A's is the artefact.
		bool m_ataIrq = false;
		double m_ataIrqDue = 0.0;			// 0 = nothing pending
		double m_midiTxDue = 0.0;	// MIDI OUT's transmitter is ready again (OT_MIDI_OUT_BAUD), 0 = is ready
		// Samples between an ATA data sector and its interrupt. 8 (~180 us)
		// since 27 Sep 2026: at 1 the engine raced through the load's card
		// reads and `sys` consumed the engine's own reset-time "select bank
		// 0" AFTER the BANK= parse (RTOS_FORK section 7: the unit does not,
		// measured 6 Sep 2026), so the load ended on bank A instead of the
		// saved bank and, with Octakit's lifecycle checks in the image
		// (mods, ok-ms, rig-mods), halted at gk_lifecycle_activation
		// (engine part 1 vs UI part 0). At 8 sys drains its queue inside the
		// engine's card waits, the load ends on the saved bank unaided and
		// those remixes load. --ata-latency overrides it.
		double m_ataLatency = 8.0;
		uint64_t m_ataInterrupts = 0;
		std::vector<std::string> m_ataTrace;
		bool m_ataTraceOn = false;
		std::vector<Ack> m_acks;
		// A PC ring armed by the first ATA command: what the ISR does and
		// where the machine goes afterwards, which is the whole question.
		std::vector<uint32_t> m_pcRing;
		size_t m_pcRingPos = 0;
		bool m_pcRingArmed = false;
		uint64_t m_pcRingBudget = 0;

		std::vector<Created> m_created;
		DispatchLog m_dispatches;
		std::pair<uint32_t, uint32_t> m_firstSwitch{0, 0};
		uint64_t m_idleSkips = 0, m_forces = 0;
		std::function<void()> m_poll;
		uint64_t m_pollEvery = 4096, m_nextPoll = 0;
		BurstStats m_burstStats;
		// Something the burst loop cannot see from the horizon happened: an
		// interrupt was acknowledged, the DSP raised its host word, or the run
		// is being entered (keys pushed, memory poked, the frame switched in
		// between). The next instruction goes through stepOnce.
		bool m_wake = true;
		// ⚠️ A LATCH, NOT A COUNT. While the source is masked -- through the
		// boot, and through the handler's own self-mask for the whole DSP
		// exchange -- a real edge source remembers ONE edge, not how many it
		// missed. Route A counted them once and delivered ~540 phantom frames
		// back to back the moment main unmasked (measured 6 Sep 2026). The
		// handler re-arms itself only through the eDMA exchange; the ISR's
		// `rte` is not the ack.
		std::vector<TrigWrite> m_liveNibble, m_trigWords;
		std::vector<MemWrite> m_memWrites;
		std::vector<MemWrite> m_foreignWrites;
		uint64_t m_foreignCount = 0;
		bool m_trigLogInstalled = false;
		bool m_partPtrWatched = false;
		bool m_noPost = false;
		bool m_loadEarly = false;
		// O15e: the wake watches behind the memory conditions (card ready,
		// the bank byte, the main gain table); armed once, at first use.
		bool m_cardReadyWatched = false, m_curBankWatched = false, m_gainTableWatched = false;
		int m_savedBank = -1;
		uint32_t m_spinLo = 0, m_spinHi = 0;	// the detoured park's range (spinRange), 0:0 when the site is stock
		bool m_frame = false;
		bool m_framePending = false;
		bool m_frameFromDsp = false;
		bool m_dspEdgeLatched = false;	// the DSP wrote its bank id while the frame clock was off (it waits at P:0x97 for the host to take it)
		double m_nextFrame = g_framePeriod;
		// OT_FRAME_DELAY=frame:us postpones one DSP interrupt, never the DSP or DMA clock.
		uint64_t m_delayFrame = 0;
		double m_delaySamples = 0, m_delayedEdge = 0;
		uint64_t m_frameCount = 0;
		std::function<void(uint64_t)> m_frameHook;
		size_t m_seeded = 0;
		std::string m_why;
		Quirks m_quirks;
		bool m_installed = false;
		bool m_fenceTrace = false;		// O17b diagnostic (OT_FENCE_TRACE=1): the frame source's mask changes and the INTC0 acks on stderr
		bool m_gateDirty = true;
		uint32_t m_injectedLevel = 0, m_injectedVector = 0;   // the line currently offered
	};
}
