// The Octatrack as a machine, headless: one ColdFire MCF54454 and (later) two
// DSP56300 cores, driven from a script and open to interception.
//
// WHY THIS EXISTS. `tools/emu/emu_rtos.py` (route A) already runs the firmware's
// own scheduler on Unicorn + Python, and it is the ORACLE this port is
// measured against -- but it costs ~120x real time, models no audio, and
// stops at the DSP host port. `tools/harness/dsp_host` runs both DSP cores at about
// real time but knows nothing of the ColdFire. This is the join: the same
// machine, in one process, fast enough to play with.
//
// It is deliberately NOT a plugin. No JUCE, no UI, no audio device. The
// deliverable is a library plus a CLI you can drive and intercept -- the
// C++ counterpart of route A's Python API.
//
// MILESTONE O1 (this file's only job so far): boot the OS image to the RTOS
// handoff -- the `trap #0` at 0x4000ff9a that hands control to the kernel --
// with the same registers route A reaches. Everything below is the minimum
// that boot touches, taken FIELD FOR FIELD from `tools/emu/emu_bringup.py` so the
// two can be diffed rather than argued about:
//
//   * the RAM map (six regions, `emu_bringup.boot`)
//   * SR = 0x2700 and A7 = 0x48000000 before the first instruction, SR FIRST
//     (the supervisor/user stack banks swap on the SR write, so writing A7
//     first lands it in the wrong bank -- route A's comment, kept because the
//     failure is silent)
//   * peripheral reads default to ALL-ONES, which satisfies every
//     wait-until-set spin in the boot path
//   * the PLL at 0xfc0c4000 must read (reg >> 24) * 12 MHz == 264 MHz or the
//     firmware halts at 0x4000fa8c -- so the top byte is 22
//
// ⚠️ WHAT IS KNOWN MISSING, and why it is fine for O1: the vendored Musashi
// implements ColdFire V2 (MCF5206E, ISA_A) and this chip is V4e. Every
// `mvs`/`mvz`/`mov3q`/`byterev`/`ff1` and the whole EMAC are absent, so the
// boot will stop at the first one. That is the point: the illegal-instruction
// report below names the opcode and the PC, which is a work list, not a bug.
#pragma once

#include <algorithm>
#include "cfcost.h"
// CF COST's hooks exist only in the ot_emu_cost build (CMake target ot_emu_cost, OT_CF_COST): off, a test per
// access cost the port about 10 % of its speed, so the ordinary port carries none.
#ifdef OT_CF_COST
#define OT_COST_DATA(_a, _w) do { if(__builtin_expect(m_costCpu, 0)) m_cost->data((_a), (_w)); } while(0)
#else
#define OT_COST_DATA(_a, _w) do {} while(0)
#endif
#ifdef OT_CF_COST
#define OT_COST_PAUSE const CostPause cp(m_costCpu)
#else
#define OT_COST_PAUSE do {} while(0)
#endif
#include <array>
#include <cassert>
#include <cstdint>
#include <cstring>
#include <functional>
#include <iterator>
#include <string>
#include <unordered_map>
#include <vector>

#include "mc68k/mc68k.h"

namespace ot
{
	// One mapped span of plain read/write memory.
	struct Region
	{
		uint32_t base = 0;
		std::vector<uint8_t> data;

		bool contains(const uint32_t _a, const uint32_t _size) const
		{
			// ⚠️ `(_a - base) + _size <= data.size()` OVERFLOWS. With the
			// region at 0x00000000, an access at 0xffffffff gives offset
			// 0xffffffff and 0xffffffff + 1 == 0, so the region claimed the
			// address and the write went 4 GB past its buffer. ✅ Measured
			// 8 Sep 2026 (O6): the frame handler's `moveb %d0,%a0@-` with a0
			// = 0 writes 0xffffffff, and the emulator died there with a bare
			// SIGSEGV inside Musashi. Subtract instead of add.
			if(_a < base)
				return false;
			const auto off = _a - base;
			return off < data.size() && data.size() - off >= _size;
		}
	};

	// A co-processor behind a peripheral window: the two DSP cores (O8). It is
	// asked FIRST, before the models and the boot's override table, so the
	// stand-in replies for the host port (below) are bypassed the moment a
	// real one is attached -- and stay in force when none is, which keeps
	// every gate that was measured against them bit-identical. It is also
	// clocked from both run loops: per ColdFire instruction during the boot
	// (no sample clock exists yet) and per sample once the RTOS runs.
	class Coprocessor
	{
	public:
		// O18: the sizes of the records the co-processor keeps, one line, for
		// the memory instrument (OT_MEMSTAT=1). Default: nothing to report.
		virtual std::string memStat() const { return {}; }
		virtual ~Coprocessor() = default;
		virtual bool read(uint32_t _addr, uint8_t _size, uint32_t& _out) = 0;
		virtual bool write(uint32_t _addr, uint8_t _size, uint32_t _val) = 0;
		virtual void tickInstructions(uint64_t _n) = 0;
		// Returns the samples actually advanced: fewer than `_n` when the
		// co-processor raised a host word the machine should take NOW (O9b).
		virtual double tickSamples(double _n) = 0;
		// O16c: bring the co-processor up to everything booked so far. A
		// co-processor that runs on every tick has nothing to do here; a
		// LAZY one (DspPair::setLazy) runs its backlog. The run loop calls it
		// before tickTimers()/deliver() -- the point where the co-processor's
		// state becomes observable to the CPU -- at every burst end and exact
		// step; the co-processor calls it itself before any host-port access.
		virtual void sync() {}
		// O17: a co-processor running on its own threads (DspPair --dsp-rt).
		// `edgePending` is its bank-word edge, raised from a DSP thread as an
		// atomic count; the burst loop ends on it and sync() applies it (the
		// host-word hook) on the CPU's thread. Both false for every other mode.
		virtual bool realtime() const { return false; }
		virtual bool edgePending() const { return false; }
		// O17b: the CPU has finished handling a frame -- the frame handler
		// re-enabled its own interrupt source (INTC0 source 1 unmasked after
		// the whole host-port exchange). The fence in the real-time mode opens
		// on it (dsp.cpp, THE FENCE); every other mode ignores it.
		virtual void frameHandled() {}
		virtual void frameHandling() {}		// ... and the mark of its start (the source masked by the handler)
		// O17b: the CPU's frame clock switched on or off (Rtos::setFrame). The
		// fence only means something while the CPU takes frames.
		virtual void setFrameClock(bool) {}
		// O17b: a mark from the CPU's side for the co-processor's protocol
		// record (an interrupt acknowledged: kind 'a', the vector). Diagnostic.
		virtual void cpuNote(char, uint32_t) {}
		// O9b: called when core `_core` puts a word in its host port OUTSIDE a
		// read-back pull -- the DSP's bank id, which on hardware is what the
		// frame interrupt announces (the frame handler reads it with no ready
		// check). Default: nobody listens.
		virtual void setHostWordHook(std::function<bool(int)>) {}		// returns whether the edge was taken; if not, it is offered again
		// The eDMA's side of the host port (O8 step 4). A block going TO the
		// co-processor is pushed whole at the kick, halfword by halfword, as
		// the bus cycles the eDMA would make; a block coming FROM it is pulled
		// at completion from the core the kick was made against, running that
		// core until each word is there. Returns the words it could not get.
		virtual int selected() const = 0;
		virtual bool hostRingEmpty(int _core) const = 0;	// the DSP has taken every word pushed so far
		virtual void pushHalfwords(uint32_t _addr, const std::vector<uint16_t>& _hw) = 0;
		virtual size_t pullHalfwords(uint32_t _addr, int _core, std::vector<uint16_t>& _out, size_t _n) = 0;
		// What the co-processor was told about the block just moved, for the
		// block log: where its own DMA is putting it and how much is left.
		virtual std::string blockNote(int _core) = 0;
		virtual uint32_t peekWord(int _core, char _space, uint32_t _addr) const = 0;
	};

	// A peripheral window: reads answer from `overrides` if the address has
	// one, else all-ones; writes are logged. This is route A's model, and the
	// boot never needs more than it (`emu_bringup.boot`).
	class Machine final : public mc68k::Mc68k
	{
	public:
		static constexpr uint32_t g_imageBase = 0x40000400;	// 0x40000000 + the 0x400 header
		static constexpr uint32_t g_resetSp   = 0x48000000;
		static constexpr uint16_t g_trap0     = 0x4e40;		// the RTOS handoff instruction

		explicit Machine(const std::vector<uint8_t>& _image);

		// -- the memory interface Musashi calls through ----------------------
		// O15c (12 Sep 2026, plan step 3): THE PAGE-TABLE FAST PATH. Before
		// it every access walked the region list (`find`: a peripheral test
		// over three windows, the alias fold, then up to twelve `contains`
		// checks) -- measured at 2.6 ns per opcode fetch and 15-31 ns per
		// data access, 28 % of the burst loop (speed-mem). Now `m_pages` holds
		// one host pointer per 4 KB page of the 4 GB address space (1 << 20
		// entries, rebuilt by the constructor and by `mapRegion`), and an
		// access whose page has one goes straight to the bytes. A page has
		// an entry ONLY when the first Region in list order that touches it
		// covers ALL of it -- so within the page `find` could answer nothing
		// else -- and NEVER when it is a peripheral window (asserted), a page
		// this machine grew on its own (every access to one is counted by
		// `noteUnmapped`, and that count is in the boot log), or unmapped. The
		// alias window 0x48000000-0x4fffffff carries its target's entries,
		// folded exactly as `alias()` folds the address, so the two regions
		// mapped inside it stay as unreachable as they were. Everything the
		// table does not hold -- and an access that straddles a page, and a
		// write while a write watch is armed -- takes the ORIGINAL body,
		// renamed `*Slow`: the peripheral dispatch, the counters, the logs
		// and the auto-map are byte for byte what they were, and a page that
		// IS in the table answers the same bytes `find` would have. Measured
		// on the bursts+LTO binary, see git show 666b6154:docs/firmware/COLDFIRE_PORT.md O15c.
		static constexpr uint32_t g_pageBits = 12;
		static constexpr uint32_t g_pageMask = (1u << g_pageBits) - 1;
		uint8_t read8(const uint32_t _a) override
		{
			OT_COST_DATA(_a, false);
			if(const uint8_t* const p = m_pages[_a >> g_pageBits]; p != nullptr && !m_readSlow)
				return p[_a & g_pageMask];
			return read8Slow(_a);
		}
		uint16_t read16(const uint32_t _a) override
		{
			OT_COST_DATA(_a, false);
			const uint8_t* const p = m_pages[_a >> g_pageBits];
			if(__builtin_expect(p != nullptr && !m_readSlow && (_a & g_pageMask) <= g_pageMask - 1, 1))
			{
				uint16_t v;
				std::memcpy(&v, p + (_a & g_pageMask), 2);
				return __builtin_bswap16(v);
			}
			return read16Slow(_a);
		}
		// An instruction fetch: not a data access, so CF COST does not count it (it prices the fetch per instruction).
#ifdef OT_CF_COST
		uint16_t readImm16(const uint32_t _a) override { const bool c = m_costCpu; m_costCpu = false; const auto v = read16(_a); m_costCpu = c; return v; }
#else
		uint16_t readImm16(const uint32_t _a) override { return read16(_a); }
#endif
		// ⚠️ 32-BIT ACCESSES MUST ARRIVE WHOLE. Musashi's memoryOps compose a
		// longword from two 16-bit halves unless the machine provides these,
		// and a peripheral register is not two halves: the DSPI's status word
		// (0xfc05c02c) came back as 0x0000ffff instead of its real value, so
		// the firmware's `(SR >> 4) & 15 == 2` wait at 0x4001c504 could never
		// match and main parked there forever -- no task was ever created
		// (measured 7 Sep 2026, the second run of the O4 loop). The same class
		// as the PLL truncation that stalled the boot in O1.
		uint32_t read32(const uint32_t _a)
		{
			OT_COST_DATA(_a, false);
			const uint8_t* const p = m_pages[_a >> g_pageBits];
			if(__builtin_expect(p != nullptr && !m_readSlow && (_a & g_pageMask) <= g_pageMask - 3, 1))
			{
				uint32_t v;
				std::memcpy(&v, p + (_a & g_pageMask), 4);
				return __builtin_bswap32(v);
			}
			return read32Slow(_a);
		}
		void write8(const uint32_t _a, const uint8_t _v) override
		{
			++m_writes;
			OT_COST_DATA(_a, true);
			if(uint8_t* const p = m_pages[_a >> g_pageBits]; p != nullptr && !m_writeSlow)
			{
				p[_a & g_pageMask] = _v;
				return;
			}
			write8Slow(_a, _v);
		}
		void write16(const uint32_t _a, const uint16_t _v) override
		{
			++m_writes;
			OT_COST_DATA(_a, true);
			uint8_t* const p = m_pages[_a >> g_pageBits];
			if(__builtin_expect(p != nullptr && !m_writeSlow && (_a & g_pageMask) <= g_pageMask - 1, 1))
			{
				const uint16_t s = __builtin_bswap16(_v);
				std::memcpy(p + (_a & g_pageMask), &s, 2);
				return;
			}
			write16Slow(_a, _v);
		}
		void write32(const uint32_t _a, const uint32_t _v)
		{
			++m_writes;
			OT_COST_DATA(_a, true);
			uint8_t* const p = m_pages[_a >> g_pageBits];
			if(__builtin_expect(p != nullptr && !m_writeSlow && (_a & g_pageMask) <= g_pageMask - 3, 1))
			{
				const uint32_t s = __builtin_bswap32(_v);
				std::memcpy(p + (_a & g_pageMask), &s, 4);
				return;
			}
			write32Slow(_a, _v);
		}
		// The pre-O15c bodies, unchanged except that `++m_writes` moved into
		// the inline wrappers above (their only callers).
		uint8_t  read8Slow (uint32_t _addr);
		uint16_t read16Slow(uint32_t _addr);
		uint32_t read32Slow(uint32_t _addr);
		void     write8Slow (uint32_t _addr, uint8_t  _val);
		void     write16Slow(uint32_t _addr, uint16_t _val);
		void     write32Slow(uint32_t _addr, uint32_t _val);
		// How many 4 KB pages the fast path covers (the alias window's copies
		// included). Diagnostics only: no log or reply prints it.
		uint32_t fastPages() const { return m_fastPages; }

		uint32_t getResetPC() override { return g_imageBase; }
		uint32_t getResetSP() override { return g_resetSp; }

		uint32_t onIllegalInstruction(uint32_t _opcode) override;

		// The interrupt ACKNOWLEDGE: the core calls this when it actually
		// takes a queued vector. Offering a line and having it taken are
		// different events here, because Musashi dispatches the exception
		// itself, so anything that has to happen "when the interrupt is
		// delivered" hangs off this -- including the frame latch, which route A
		// clears as it pushes the frame (`_deliver` clears `frame_pending`), so
		// it must be cleared from the ack and not from the offer.
		uint32_t readIrqUserVector(uint8_t _level) override;
		using AckHook = std::function<void(uint8_t _vector, uint8_t _level)>;
		void setAckHook(AckHook _h) { m_ack = std::move(_h); }

		// -- driving it ------------------------------------------------------
		// Run until `trap #0` (the handoff), an illegal instruction, or the
		// budget. Returns why it stopped. This is the BOOT: it carries the
		// stall detector and the auto-poke, and it stops AT the handoff
		// without dispatching it, the way route A's `boot()` does.
		enum class Stop { Handoff, Illegal, Budget, Fault };
		Stop run(uint64_t _maxInstructions);

		// One instruction, with the V4e layer and the A-line dispatch, and
		// nothing else -- no stall detector, no handoff check. This is what
		// `Rtos` drives once the boot has handed over; it returns false if an
		// opcode was genuinely unknown (`why()` says which).
		bool step();
		// O15a (12 Sep 2026): `step()` for the burst loop. The same work in the
		// same order -- the instruction count, the PC watch, the profile, the
		// A-line pre-decode into the V4e layer, the co-processor's one tick --
		// minus three things that cost more than the instruction: the PC read
		// through `m68k_get_reg` (it is a field of the CPU state), the opcode
		// fetch through the region walk (O15a read the SDRAM region's bytes
		// directly while the PC was inside it; since O15c the inline `read16`
		// is that direct read for every page in the table, and the slow body
		// for the rest, so a PC in a grown page or a peripheral behaves as
		// `step()` has it), and
		// `Mc68k::exec()`'s legacy on-chip peripheral pass (`execInstruction`
		// runs the core alone). ⚠️ THAT LAST ONE IS EXACT ONLY BECAUSE THE
		// LEGACY MODELS ARE UNREACHABLE HERE: the vendored GPT/SIM/QSM are
		// addressed through `Mc68k::read*/write*`, which this class overrides
		// wholesale and never forwards to, so their registers hold their reset
		// values for the life of the machine (TMSK1 = 0, PITR never written,
		// no SCI/QSPI traffic) and none of them can ever inject an interrupt.
		// `step()` is kept for the exact path, so a run mixes the two freely.
		bool stepFast();
		void setCost(CfCost* _c) { m_cost = _c; }
		// REG_PC itself, through a pointer taken once at construction (the
		// CPU state lives in a fixed buffer inside Mc68k). `pc()` goes through
		// two out-of-line calls; measured 12 Sep 2026 at ~12 % of the burst
		// loop's samples when called three times per instruction.
		uint32_t pcFast() const { return *m_pcField; }
		// Did any instruction since the last call touch a peripheral window
		// (a model, the boot's override table, the card, the co-processor)?
		// Set inside `peripheralRead`/`peripheralWrite`, i.e. by EVERY access
		// that can change a model's state or an interrupt line; the burst
		// loop ends its burst on it (Rtos::runInternal).
		bool takePeriphTouched() { const bool t = m_periphTouched; m_periphTouched = false; return t; }

		// The vector base register. The firmware sets it itself with a
		// `movec %a0,%vbr` at 0x40000db6, so after a boot this reads
		// 0x40000000 -- ✅ checked rather than assumed, because Musashi's
		// ColdFire support for that register is what makes native exception
		// dispatch possible at all (route A had to hand-roll it: Unicorn's
		// CFV4E treats VBR as a no-op).
		uint32_t vbr() const;

		uint64_t instructions() const { return m_instructions; }
		uint64_t v4eExecuted() const { return m_v4e; }
		uint32_t pc() const;
		std::string why() const { return m_why; }

		// -- the peripheral window -------------------------------------------
		// A handler that answers reads and takes writes for 0xfc000000 and the
		// other windows. Returning false from the reader falls through to the
		// boot's override table (and to all-ones), which is how the models can
		// be installed for the addresses they own and no others.
		//
		// Route A's shape, deliberately: the BOOT runs against the all-ones
		// stub with no models at all, and the models are installed afterwards
		// and seeded by REPLAYING the writes the boot made. Modelling during
		// the boot would answer its wait-until-set spins differently and the
		// two emulators would stop being comparable.
		using PeriphRead  = std::function<bool(uint32_t _addr, uint8_t _size, uint32_t& _out)>;
		using PeriphWrite = std::function<void(uint32_t _addr, uint8_t _size, uint32_t _val)>;
		void setPeripheralHandlers(PeriphRead _r, PeriphWrite _w)
		{
			m_periphReadFn = std::move(_r);
			m_periphWriteFn = std::move(_w);
		}

		// Every write the run made into a peripheral window, in order: what
		// `Rtos` replays to seed its models (route A logs 7,886 of them on the
		// stock image).
		struct PeriphWriteRec { uint32_t addr; uint8_t size; uint32_t val; };
		const std::vector<PeriphWriteRec>& peripheralWrites() const { return m_periphWrites; }
		// O18: the record has ONE reader, `Rtos::install`'s seed replay, and
		// nothing after it -- yet it kept growing at every peripheral write
		// the models took (~1 M/s of play, 12 bytes each: THE memory leak of
		// the panel's child, 8-13 MB per emulated second). The Rtos ends it
		// once the seed is taken; the count it reports is captured before.
		void endPeripheralWriteLog();
		// O18: the sizes of every record this object keeps (OT_MEMSTAT=1).
		std::string memStat() const;

		// A stateful peripheral reply, for the handful the boot needs that are
		// not constants (the DSP host port's ping index toggles 0/1).
		void setOverrideFn(uint32_t _addr, std::function<uint32_t()> _fn) { m_overrideFns[_addr] = std::move(_fn); }

		// A single peripheral BYTE that must not read all-ones. Route A keeps
		// these in `EXTRA_OVERRIDES`; the boot needs only the PLL, the card
		// needs one more (see `Rtos::attachCard`).
		void setOverride8(uint32_t _addr, uint8_t _val) { m_overrides[_addr] = _val; }

		void setCoprocessor(Coprocessor* _c) { m_coproc = _c; }
		Coprocessor* coprocessor() const { return m_coproc; }

		// Interception, the whole point of a headless build: a callback per
		// instruction (nullptr = off), and direct memory access for probes.
		void setStepHook(std::function<void(Machine&, uint32_t _pc)> _h) { m_step = std::move(_h); }

		// Sample the PC every `_every` instructions. A boot that does not
		// reach the handoff is almost always spinning on a flag no peripheral
		// model answers, and the hot address names it -- route A grew the same
		// thing (its stall detector) for the same reason.
		// ⚠️ THE PC WATCH LIVES HERE, NOT IN `Rtos`, AND THAT IS THE POINT.
		// It was in `Rtos::stepOnce` first, which runs only AFTER the handoff
		// -- so a watch on an address in the BOOT's own range reported "0
		// hits" whether it ran or not. That is the silent-instrument trap
		// again (RTOS_FORK §10.3b), and it nearly produced a wrong finding
		// about the DSP program loader on 8 Sep 2026 (O8): `0x4000050c`, the
		// only caller of the DSP start, is at a boot address. Consulted from
		// BOTH `run()` and `step()`, the answer covers the whole run.
		//
		// The timestamp is the INSTRUCTION COUNT rather than the sample clock,
		// because the boot has no sample clock -- `Rtos` prints its own sample
		// beside it for hits it saw.
		struct PcHit { uint64_t instruction; uint32_t pc, d0, d1, a0, a1, sp, stack[5]; uint32_t d[8], a[7]; };	// d/a: every register (O9b: a watch that showed four of them could not say which record a routine read)
		void watchPc(std::vector<uint32_t> _addrs) { m_watchPc = std::move(_addrs); }
		// One counted address, compared before every instruction on every step
		// path (an odd address never matches): the Rtos counts the engine's
		// LOAD PROJECT entry across a load it did not watch instruction by
		// instruction. Separate from watchPc so --watch-pc's hit list is untouched.
		void countPc(const uint32_t _addr) { m_pcCountAddr = _addr; m_pcCount = 0; }
		uint64_t pcCount() const { return m_pcCount; }

		// ✅ THE DSP HOST PORT, RECORDED. The firmware programs the DSPs
		// ITSELF -- `0x40001e50` (called once, from the boot at `0x4000050c`)
		// uploads through `0x20000014/18/1c`, three halfwords per 24-bit word,
		// with a ready handshake on `0x20000008` (measured 8 Sep 2026, O8).
		// So the words it sends ARE the payload, and capturing them is how the
		// protocol decode gets checked against `out/dsp/mem_*.mem` before a
		// single line of DSP emulation exists.
		//
		// ⚠️ This is a SEPARATE log from `peripheralLog`, which is capped at
		// 4096 accesses and therefore full long before the DSP init runs at
		// instruction ~4.27M -- reading "0 host-port touches" out of it was a
		// false negative that cost a measurement.
		struct HostPortWrite { uint64_t instruction; uint32_t pc, addr, val; uint8_t size; };
		void setHostPortLog(bool _on) { m_hostPortLogOn = _on; }
		const std::vector<HostPortWrite>& hostPortLog() const { return m_hostPortLog; }
		const std::vector<PcHit>& pcHits() const { return m_pcHits; }
		void notePcWatch(uint32_t _pc);

		void setProfile(uint32_t _every) { m_profileEvery = _every; }
		const std::unordered_map<uint32_t, uint64_t>& profile() const { return m_profile; }
		void clearProfile() { m_profile.clear(); m_profileLevel.clear(); }
		// OT_PROFILE_LEVELS: each profile sample also counted under its SR interrupt
		// mask (SR[10:8]), keyed (mask << 32) | pc. Off unless set; the plain
		// profile is the same either way.
		void setProfileLevels(bool _on) { m_profileLevels = _on; }
		const std::unordered_map<uint64_t, uint64_t>& profileLevel() const { return m_profileLevel; }
		// --frame-profile: every instruction counted under its SR interrupt mask (SR[10:8]) while on;
		// frameMark() closes one row per frame interrupt taken (the counts since the last mark) and
		// starts the next. Mask 5 and up is the frame interrupt and what it calls (and the higher
		// interrupts that preempt it), mask 0 the tasks. Off unless set; nothing else changes.
		struct FrameRow { uint64_t frame; double sample; uint64_t byMask[8]; };
		// OT_COVERAGE_DIR: one bit per halfword of 0x40000000..0x42000000, set when an instruction starts there.
		static constexpr uint32_t g_covBase = 0x40000000, g_covSpan = 0x2000000;
		// The coverage bitmap: g_covSpan / 16 bytes the caller owns for the life of the process (see main.cpp).
		void setCoverageMap(uint8_t* _map) { m_cov = _map; m_instr = m_frameProf || m_cov; }
		void setFrameProfile(bool _on, uint64_t _frame = 0, double _sample = 0.0)
		{
			m_frameProf = _on;
			m_instr = m_frameProf || m_cov;
			m_rowFrame = _frame;
			m_rowSample = _sample;
			std::fill(std::begin(m_maskCount), std::end(m_maskCount), 0);
		}
		bool frameProfile() const { return m_frameProf; }
		// The row closed is the frame that started at the previous mark; _frame/_sample start the next.
		void frameMark(uint64_t _frame, double _sample)
		{
			FrameRow r{m_rowFrame, m_rowSample, {}};
			std::copy(std::begin(m_maskCount), std::end(m_maskCount), std::begin(r.byMask));
			std::fill(std::begin(m_maskCount), std::end(m_maskCount), 0);
			m_frameRows.push_back(r);
			m_rowFrame = _frame;
			m_rowSample = _sample;
		}
		const std::vector<FrameRow>& frameRows() const { return m_frameRows; }
		// Registers a borrowed call needs: main's stack pointer to push the
		// frame onto, and D0 for the return value.
		uint32_t getA7() const;
		void     setA7(uint32_t _v);
		uint32_t getD0() const;
		uint32_t getD(int _n) const;
		uint32_t getA(int _n) const;

		uint32_t peek32(uint32_t _addr);
		void     poke32(uint32_t _addr, uint32_t _val);
		// Is every byte of [_addr, _addr + _len) backed by something -- a
		// region, a page this machine grew, or a peripheral window? A peek
		// through the interactive protocol asks BEFORE reading, because a
		// read8 of unmapped memory grows a zero page as a side effect and the
		// answer would be indistinguishable from a real zero (11 Sep 2026).
		bool mapped(uint32_t _addr, uint32_t _len);

		// Route A's `watch_mem`: every write into a small range, with the PC
		// of the instruction making it. Used by the M6c trig log (the
		// per-track live nibble at 0x46104d15) and by the load's own watch on
		// PART_PTR, which is how the engine's BANK= parse is told apart from
		// every other writer of that word.
		//
		// ⚠️ THE PC IS `M68K_REG_PPC`, NOT `pc()`. Musashi's PC is the fetch
		// pointer -- already past the instruction and its extension words by
		// the time the write executes -- so a watch that reported `pc()` would
		// name the NEXT instruction, and route A's site addresses would never
		// match. PPC is the address of the instruction being executed.
		using WriteWatch = std::function<void(uint32_t _addr, uint8_t _size, uint32_t _val, uint32_t _pc)>;
		void addWriteWatch(uint32_t _begin, uint32_t _end, WriteWatch _cb);
		// A READ watch: data reads only (the fetch path does not come here),
		// PPC-attributed like the write watch. Added 14 Sep 2026 to find who
		// reads an OS zero-run a mod placed code into.
		void addReadWatch(uint32_t _begin, uint32_t _end, WriteWatch _cb);
		uint32_t currentPc() const;
		uint32_t sr() const;		// diagnostic (main.cpp OT_STALL_CPU)

		// Map a span of plain memory after construction. Route A's `install`
		// adds two of these over the boot map (`Rtos::install`), and an
		// overlap with something already mapped is IGNORED, not an error --
		// route A wraps each `mem_map` in a bare `except UcError: pass`.
		void mapRegion(uint32_t _base, uint32_t _size);

		// ⚠️ THIS MACHINE NEVER FAULTS ON UNMAPPED MEMORY AND ROUTE A ALWAYS
		// DOES, so the two emulators are least comparable exactly where a
		// model is missing. Unicorn raises UC_ERR_READ_UNMAPPED, which is why
		// route A's own note says it "faults reading 0x100fff04 in main's
		// settings path" without a card attached; here the same read answers
		// all-ones and the firmware carries on down a path nobody chose. So
		// every access outside every region and every peripheral window is
		// COUNTED and the first few thousand are kept, because a silent
		// all-ones is the port's version of route A's crash and it has to be
		// visible to be compared at all.
		// ✅ WHAT ROUTE A ACTUALLY DOES, measured 8 Sep 2026 and NOT what its
		// source reads like: `_prime_menu` (emu_bringup) installs an
		// unmapped-access hook that maps a zero page and returns True -- a
		// workaround for a stale formatter pointer in the menu render -- and
		// it stays installed for the rest of the run. So in the golden
		// configuration route A does not fault on unmapped memory at all: it
		// GROWS. Its region list goes from 11 after `install` to 15 by the
		// M6a gate, and the four it adds are
		//     0x10000000-0x100affff  0x100c0000-0x100fffff
		//     0x42000000-0x45ffffff  0x48100000-0x4fffffff
		// which are, page for page, the four spans this port was answering
		// all-ones for (20,348,069 accesses: a 64 MB clear at 0x42000000 from
		// the bzero at 0x400209a4, a 10.8 MB clear at 0x4f502c10 from the
		// literal loop at 0x40002fb4, and main's settings window). So the
		// port grows the same way, at route A's own 4 KB granularity: a first
		// touch allocates a ZEROED page and the access proceeds.
		//
		// ⚠️ Without a project route A DOES fault (measured: "unmapped read
		// 0x100fff04 at pc 0x4001fa4e"), because nothing primed the menu. The
		// oracle is the golden configuration, so growing is the faithful
		// behaviour; `setAutoMap(false)` restores the all-ones stub for
		// diagnosis, and then this counter is the work list again.
		void setAutoMap(bool _on) { m_autoMap = _on; }
		// THE UNCACHED SDRAM ALIAS. The MCF5445x decodes the same SDRAM at
		// 0x40000000 (cached) and 0x48000000 (cache-inhibited): every
		// firmware mod that writes code into DRAM writes it through the
		// alias (Em's Octakit loader, octabam's loader -- `alias_delta`
		// 0x08000000 in her recipe's memory ranges) and the OS's own 10.8 MB
		// delay-ring clear runs at 0x4f502c10. Until 9 Sep 2026 this port,
		// like route A, grew 0x48100000-0x4fffffff as SEPARATE pages, so a
		// write through the alias never reached the cached address: a
		// loader depacked into nowhere, and a write-watch on 0x477xxxxx
		// reported the delay ring "never written". Measured, then folded:
		// an access in the alias window is the cached address's.
		static uint32_t alias(const uint32_t _a)
		{
			return (_a >= 0x48000000u && _a < 0x50000000u) ? _a - 0x08000000u : _a;
		}
		// ⚠️ A RUNAWAY AUTO-MAP IS A BUG, AND WITHOUT A CEILING IT PRESENTS AS
		// A CRASH IN THE EMULATOR RATHER THAN AS A FINDING ABOUT THE FIRMWARE.
		// Measured 8 Sep 2026 (O6): a `moveb %d0,%a0@-` loop walking down
		// through unmapped memory grew a 4 KB page per 4 KB of address space
		// until the process died -- SIGSEGV bare, SIGBUS under ASan, no report
		// printed either way, because the port's own stdout never flushed. The
		// limit turns that into "stopped: auto-map limit, N pages, top pc X",
		// which names the loop. Route A's own growth on the golden path is 4
		// spans / ~200 MB before the card maps them explicitly, so the default
		// is well clear of anything faithful.
		void setAutoMapLimit(uint64_t _pages) { m_autoMapLimit = _pages; }
		uint64_t autoMappedPages() const { return m_autoPages.size(); }

		struct Unmapped { char kind; uint32_t pc, addr; uint8_t size; uint32_t val; };
		const std::vector<Unmapped>& unmapped() const { return m_unmapped; }
		uint64_t unmappedCount() const { return m_unmappedCount; }
		// A dropped WRITE and an all-ones READ are different problems: the
		// write is lost only if something reads it back, the read is a value
		// the firmware acts on. Counted apart for that reason.
		uint64_t unmappedReads() const { return m_unmappedReads; }
		uint64_t unmappedWrites() const { return m_unmappedCount - m_unmappedReads; }
		// The detail log is capped; these two are not. A page is 64 KB.
		const std::unordered_map<uint32_t, uint64_t>& unmappedPages() const { return m_unmappedPages; }
		const std::unordered_map<uint32_t, uint64_t>& unmappedPcs() const { return m_unmappedPcs; }
		// Reads only: the accesses that feed the firmware a value it acts on.
		const std::unordered_map<uint32_t, uint64_t>& unmappedReadPcs() const { return m_unmappedReadPcs; }

		// Every distinct peripheral address the run touched, in first-touch
		// order: route A logs the same thing (`BootResult.boot_map`), so the
		// two boots can be compared without a full instruction trace.
		struct Access { char kind; uint32_t pc, addr; uint8_t size; uint32_t val; };
		const std::vector<Access>& peripheralLog() const { return m_periphLog; }

		// EVERY peripheral access in order, not just first touches, while
		// switched on: for diffing a window of the run against route A's.
		void setPeriphTrace(bool _on) { m_periphTraceOn = _on; }
		const std::vector<Access>& periphTrace() const { return m_periphTrace; }

		// Every completion flag the stall detector had to satisfy, as
		// (loop pc, flag address, value): route A keeps the same list and it
		// is the honest record of where this emulator is standing in for
		// hardware nobody has modelled yet.
		struct AutoPoke { uint32_t pc, addr, value; };
		const std::vector<AutoPoke>& autoPokes() const { return m_autoPokes; }

	private:
		Region* find(uint32_t _addr, uint32_t _size);
		bool isPeripheral(uint32_t _addr) const;
		uint32_t peripheralRead(uint32_t _addr, uint8_t _size);
		void peripheralWrite(uint32_t _addr, uint8_t _size, uint32_t _val);

		std::vector<Region> m_regions;
		// Region index by the top address byte, -1 = not one region alone
		// (scan): `find`, i.e. the slow bodies. A last-hit cache lost on the
		// play phase, whose accesses alternate between code, data and the
		// fast RAM every few instructions (17 Sep 2026); a table has no state
		// to miss.
		std::array<int16_t, 256> m_regionByTop;
		void rebuildRegionIndex();
		// O15c: one host pointer per 4 KB page, or null for "take the slow
		// body" (see the memory interface above). 1 << 20 entries, 8 MB.
		std::vector<uint8_t*> m_pages;
		uint32_t m_fastPages = 0;
		bool m_writeSlow = false;				// a write watch is armed: every write takes the slow body
		bool m_readSlow = false;				// a read watch is armed: every data read takes the slow body
		void rebuildPageTable();
		// BYTE-addressable, not word: Musashi composes a 32-bit peripheral read
		// from two 16-bit reads, so a value stored whole and returned per
		// access is truncated to the access width. That cost the first boot --
		// the PLL register read back 0x0000ffff instead of 0x16000000 and the
		// firmware spun forever in its clock check at 0x4000f9e8.
		std::unordered_map<uint32_t, uint8_t> m_overrides;
		std::unordered_map<uint32_t, std::function<uint32_t()>> m_overrideFns;
		void override32(uint32_t _addr, uint32_t _val);
		Coprocessor* m_coproc = nullptr;
		PeriphRead m_periphReadFn;
		PeriphWrite m_periphWriteFn;
		std::vector<PeriphWriteRec> m_periphWrites;
		bool m_periphWriteLogOn = true;		// O18: until the Rtos has seeded its models from the record
		std::vector<Access> m_periphLog;
		std::vector<Access> m_periphTrace;
		bool m_periphTraceOn = false;
		void noteUnmapped(char _kind, uint32_t _addr, uint8_t _size, uint32_t _val);
		struct Watch { uint32_t begin, end; WriteWatch cb; };
		std::vector<Watch> m_writeWatches;
		std::vector<Watch> m_readWatches;
		void noteWatchedRead(uint32_t _addr, uint8_t _size, uint32_t _val);
		void noteWatchedWrite(uint32_t _addr, uint8_t _size, uint32_t _val);
		std::vector<Unmapped> m_unmapped;
		uint64_t m_unmappedCount = 0, m_unmappedReads = 0;
		std::unordered_map<uint32_t, uint64_t> m_unmappedPages, m_unmappedPcs, m_unmappedReadPcs;

		// Route A's granularity: `mem_map(addr & ~0xFFF, 0x1000)`.
		static constexpr uint32_t g_autoPageBits = 12;
		static constexpr uint32_t g_autoPageSize = 1u << g_autoPageBits;
		bool m_autoMap = true;
		std::unordered_map<uint32_t, std::vector<uint8_t>> m_autoPages;
		uint32_t m_lastAutoPage = ~0u;			// a one-entry cache: these loops are sequential
		std::vector<uint8_t>* m_lastAutoData = nullptr;
		uint8_t* autoByte(uint32_t _addr, bool _create);
		void badWrite(const char* _what, uint32_t _addr, uint8_t _size);
		uint64_t m_autoMapLimit = 65536;		// 4 KB pages: 256 MB
		std::vector<uint8_t> m_autoScrap;		// where a write goes once the limit is hit
		std::function<void(Machine&, uint32_t)> m_step;
		bool m_periphTouched = false;
		const uint32_t* m_pcField = nullptr;
		AckHook m_ack;
		uint64_t m_instructions = 0;
		// CF COST (--cf-cost): the model, and true only while the CPU executes an instruction, so device models'
		// accesses through the same interface are not counted as the CPU's.
		CfCost* m_cost = nullptr;
		bool m_costCpu = false;
		void costBefore(uint32_t _pc, uint16_t _op);
		// A peripheral access runs the device model (an eDMA start moves its whole block there and then): what the
		// model touches is not the CPU's, so CF COST stops counting until the access returns.
		struct CostPause { bool& f; bool was; explicit CostPause(bool& _f) : f(_f), was(_f) { f = false; } ~CostPause() { f = was; } };
		void costAfter(uint32_t _pc, uint16_t _op);
		uint64_t m_v4e = 0;			// instructions the V4e layer supplied
		bool m_hostPortLogOn = false;
		std::vector<HostPortWrite> m_hostPortLog;
		std::vector<uint32_t> m_watchPc;
		uint32_t m_pcCountAddr = 1;
		uint64_t m_pcCount = 0;
		std::vector<PcHit> m_pcHits;
		uint32_t m_profileEvery = 0;
		std::unordered_map<uint32_t, uint64_t> m_profile;
		bool m_profileLevels = false;
		std::unordered_map<uint64_t, uint64_t> m_profileLevel;
		bool m_frameProf = false;
		uint64_t m_rowFrame = 0;
		double m_rowSample = 0.0;
		uint64_t m_maskCount[8] = {};
		std::vector<FrameRow> m_frameRows;
		uint8_t* m_cov = nullptr;
		bool m_instr = false;
		void frameProfCount(const uint32_t _pc)
		{
			if(!m_instr)
				return;
			if(m_frameProf)
				++m_maskCount[(sr() >> 8) & 7];
			if(m_cov)
			{
				const uint32_t o = _pc - g_covBase;
				if(o < g_covSpan)
					m_cov[o >> 4] |= static_cast<uint8_t>(1u << ((o >> 1) & 7));
			}
		}
		void profileSample(uint32_t _pc)
		{
			++m_profile[_pc];
			if(m_profileLevels)
				++m_profileLevel[(static_cast<uint64_t>((sr() >> 8) & 7) << 32) | _pc];
		}
		std::string m_why;
		bool m_illegal = false;

		// -- the stall detector, ported field for field from route A ---------
		// A PC confined to a 64-byte window across four 500k bursts with fewer
		// than 2,000 stores in between is a poll, not a memset. When one is
		// found, `tryAutoPoke` looks for the `move.w (abs),d0 ... cmpi #imm,d0`
		// pair around it and writes imm at the LOAD width -- two bytes, NOT the
		// compare's width, or the low word reads back wrong (route A's comment,
		// and it is a measured trap).
		static constexpr uint64_t g_burst = 500000;
		static constexpr uint32_t g_stallBursts = 4;
		bool tryAutoPoke(uint32_t _pcInLoop);
		std::vector<uint32_t> m_window;
		std::vector<uint64_t> m_windowWrites;
		// A0-A6 at each burst: a loop whose pointer WALKS (a read-only hash
		// over a staged image, modules/remix-switch's chainloader: ~8 M
		// instructions in 14 bytes, no stores) makes progress too; a poll
		// re-reads one place.
		std::vector<std::array<uint32_t, 7>> m_windowAregs;
		std::vector<AutoPoke> m_autoPokes;
		uint64_t m_writes = 0;
	};
}
