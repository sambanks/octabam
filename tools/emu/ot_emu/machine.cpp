#include "machine.h"

#include "v4e.h"

#include <cstdio>
#include <cstring>
#include <algorithm>

// Musashi reaches the machine through these free functions; the header wants
// MC68K_CLASS defined to the concrete class and must be included EXACTLY ONCE
// in the whole program (it defines them, it does not declare them).
#define MC68K_CLASS ot::Machine
#include "mc68k/musashiEntry.h"

#include "mc68k/Musashi/m68k.h"
#include "mc68k/cpuState.h"

namespace ot
{
	namespace
	{
		// The RAM map, verbatim from tools/emu/emu_bringup.py's boot(). Sizes are
		// what route A maps, not what the hardware has: the point is that a
		// divergence between the two emulators can never be a map difference.
		constexpr struct { uint32_t base, size; } g_map[] = {
			{0x00000000, 0x00010000},	// the vector page / low scratch
			{0x40000000, 0x02000000},	// SDRAM: the OS image at +0x400
			{0x46000000, 0x02000000},	// SDRAM: data, BSS, app objects
			{0x48000000, 0x00100000},	// the reset stack lives at the base
			{0x80000000, 0x01000000},	// fast/shared RAM: voice state, TCBs, DSP frames
			{0x100b0000, 0x00010000},	// the settings/mirror page the boot touches
		};

		// Peripheral windows. Reads that have no override answer ALL-ONES,
		// which is what satisfies the boot's wait-until-set spins.
		constexpr struct { uint32_t base, size; } g_periph[] = {
			{0xfc000000, 0x00100000},	// the on-chip peripheral space
			{0x20000000, 0x00001000},	// the DSP host port
			{0x90000000, 0x00001000},	// the ATA task file (CompactFlash) over FlexBus
		};
	}

	Machine::Machine(const std::vector<uint8_t>& _image)
		: Mc68k(M68K_CPU_TYPE_MCF5206E)		// the closest type this Musashi has;
											// V4e is the port's first job
	{
		for(const auto& r : g_map)
		{
			Region reg;
			reg.base = r.base;
			reg.data.assign(r.size, 0);
			m_regions.push_back(std::move(reg));
		}
		rebuildRegionIndex();
		if(auto* const r = find(g_imageBase, static_cast<uint32_t>(_image.size())))
			std::memcpy(r->data.data() + (g_imageBase - r->base), _image.data(), _image.size());
		rebuildPageTable();

		// The PLL gate: the firmware halts at 0x4000fa8c unless the top byte
		// of 0xfc0c4000 times 12 MHz is 264 MHz, so the byte is 22 (0x16).
		// Measured by route A (emu_bringup), kept identical here.
		override32(0xfc0c4000, 0x16000000);

		// ✅ THE DSP HOST PORT AS ROUTE A FAKES IT -- and without it the frame
		// handler never returns. Route A carries exactly two replies in its
		// EXTRA_OVERRIDES (`emu_rtos.attach`, "the DSP host port as M5 faked
		// it"), and both are stand-ins for the DSP. Since O8 (8 Sep 2026) the
		// real cores can sit behind this window (`--dsp`, dsp.h); a
		// co-processor is consulted BEFORE these, so with it attached both
		// stand-ins are bypassed and without it every gate stays as measured.
		// In HI08 terms 0x20000004 is the CVR (bit 7 = HC, cleared when the
		// DSP takes the host command) and 0x2000001c is RXL, the low byte of
		// the word the DSP sent back.
		//
		//   0x20000004 reads 0x0000. The frame handler at 0x4000ab1a writes
		//   140 there and then polls `movew 0x20000004,%d0 / tstb %d0 / blts`
		//   -- it waits for BIT 7 OF THE LOW BYTE TO CLEAR, the DSP's
		//   handshake. An unmodelled window answers all-ones, the bit never
		//   clears, and the handler spins there forever. ✅ Measured 8 Sep
		//   2026 (O6): the port took exactly ONE frame interrupt, entered
		//   0x4000aad0, and burned 352 M instructions in that three-
		//   instruction loop -- 0 eDMA transfers, 0 ticks, 0 trigs. It reads
		//   as "the frame model is wrong"; it is a missing peripheral reply.
		//
		//   0x2000001c is the ping index, read one instruction earlier at
		//   0x4000aafa; route A toggles it 0/1 on every read.
		m_overrides[0x20000004] = 0x00;
		m_overrides[0x20000005] = 0x00;
		setOverrideFn(0x2000001c, [ping = uint32_t(0)]() mutable { return ping ^= 1; });

		// SR BEFORE A7: writing the status register swaps the supervisor and
		// user stack banks, so setting A7 first puts the reset stack in the
		// bank the machine is about to leave. Route A's lesson, and it fails
		// silently -- the boot simply wanders.
		m68k_set_reg(getCpuState(), M68K_REG_SR, 0x2700);
		m68k_set_reg(getCpuState(), M68K_REG_SP, g_resetSp);
		setPC(g_imageBase);
		static_assert(sizeof(getCpuState()->pc) == sizeof(uint32_t), "REG_PC is the 32-bit pc field");
		m_pcField = &getCpuState()->pc;
	}

	void Machine::override32(const uint32_t _addr, const uint32_t _val)
	{
		for(uint32_t i = 0; i < 4; ++i)
			m_overrides[_addr + i] = static_cast<uint8_t>(_val >> (8 * (3 - i)));
	}

	Region* Machine::find(const uint32_t _addr, const uint32_t _size)
	{
		if(const auto i = m_regionByTop[_addr >> 24]; i >= 0)
		{
			auto& r = m_regions[static_cast<size_t>(i)];
			return r.contains(_addr, _size) ? &r : nullptr;
		}
		for(auto& r : m_regions)
			if(r.contains(_addr, _size))
				return &r;
		return nullptr;
	}

	void Machine::rebuildRegionIndex()
	{
		// A bucket owned by ONE region maps to it (a miss inside the bucket
		// is then a miss, exactly as the scan would answer); a bucket two
		// regions touch, or none, scans.
		std::array<int, 256> owners = {};
		m_regionByTop.fill(-1);
		for(size_t i = 0; i < m_regions.size(); ++i)
		{
			const auto& r = m_regions[i];
			if(r.data.empty())
				continue;
			const uint64_t lo = r.base, hi = static_cast<uint64_t>(r.base) + r.data.size() - 1;
			for(uint64_t b = lo >> 24; b <= (hi >> 24); ++b)
			{
				++owners[b];
				m_regionByTop[b] = owners[b] == 1 ? static_cast<int16_t>(i) : int16_t(-1);
			}
		}
	}

	void Machine::mapRegion(const uint32_t _base, const uint32_t _size)
	{
		// Route A's `except UcError: pass`: a span that is already there is
		// left alone rather than remapped, so the boot map always wins.
		for(const auto& r : m_regions)
			if(_base >= r.base && _base - r.base < r.data.size())
				return;
		Region reg;
		reg.base = _base;
		reg.data.assign(_size, 0);
		// A real map WINS over pages this machine grew on its own: carry the
		// bytes across and drop them, so a later access cannot see stale ones.
		for(uint32_t a = _base; a < _base + _size; ++a)
			if(const uint8_t* const b = autoByte(a, false))
				reg.data[a - _base] = *b;
		for(uint32_t p = _base >> g_autoPageBits; p <= (_base + _size - 1) >> g_autoPageBits; ++p)
			m_autoPages.erase(p);
		m_lastAutoPage = ~0u;
		m_lastAutoData = nullptr;
		m_regions.push_back(std::move(reg));
		rebuildRegionIndex();
		rebuildPageTable();
	}

	// O15c: the page table (machine.h, the memory interface). The rule is
	// `find`'s, page by page: the FIRST region in list order that touches a
	// page claims it, and the page gets an entry only if that region covers
	// all of it -- then no access inside the page (a straddling one takes the
	// slow body) can resolve to any other region. A region that only partly
	// covers the page claims it with NO entry, so a later region that would
	// cover it whole cannot take it either: `find` would have answered the
	// earlier one for the bytes both hold. The alias window is skipped on the
	// first pass (a region mapped there is unreachable: `alias()` folds every
	// access out of it before `find` runs) and filled on the second from the
	// folded pages. A peripheral window can never be a region page; the
	// assert says so, and the guard keeps the entry null regardless.
	void Machine::rebuildPageTable()
	{
		constexpr uint32_t pageCount = 1u << (32 - g_pageBits);
		constexpr uint32_t aliasLo = 0x48000000u >> g_pageBits, aliasHi = 0x50000000u >> g_pageBits;
		constexpr uint32_t aliasDelta = 0x08000000u >> g_pageBits;
		m_pages.assign(pageCount, nullptr);
		std::vector<uint8_t> claimed(pageCount, 0);
		for(auto& r : m_regions)
		{
			if(r.data.empty())
				continue;
			const uint64_t end = uint64_t(r.base) + r.data.size();				// exclusive
			for(uint64_t p = r.base >> g_pageBits; (p << g_pageBits) < end; ++p)
			{
				if(claimed[p])
					continue;
				claimed[p] = 1;
				const uint64_t pa = p << g_pageBits;
				if(pa < r.base || pa + (g_pageMask + 1) > end)
					continue;										// partly covered: no entry
				if(p >= aliasLo && p < aliasHi)
					continue;										// unreachable through alias()
				if(isPeripheral(static_cast<uint32_t>(pa)))
				{
					assert(!"a peripheral window inside a region");
					continue;
				}
				m_pages[p] = r.data.data() + (pa - r.base);
			}
		}
		for(uint32_t p = aliasLo; p < aliasHi; ++p)
			m_pages[p] = m_pages[p - aliasDelta];
		m_fastPages = 0;
		for(const auto* const e : m_pages)
			m_fastPages += e != nullptr;
	}

	// One byte of auto-mapped memory, allocating its page on first touch.
	// The one-entry cache matters: the loops that need this are `bzero` and
	// `memcpy` walking tens of megabytes in order, so the page almost never
	// changes between accesses.
	uint8_t* Machine::autoByte(const uint32_t _addr, const bool _create)
	{
		const uint32_t page = _addr >> g_autoPageBits;
		if(page != m_lastAutoPage || !m_lastAutoData)
		{
			auto it = m_autoPages.find(page);
			if(it == m_autoPages.end())
			{
				if(!_create)
					return nullptr;
				if(m_autoPages.size() >= m_autoMapLimit)
				{
					// Stop the machine rather than the process. `step()`
					// reports `m_illegal`, so the run ends with a reason and
					// the whole report -- counts, PCs, spans -- still prints.
					if(!m_illegal)
					{
						uint32_t worst = 0; uint64_t n = 0;
						for(const auto& [pcv, cnt] : m_unmappedPcs)
							if(cnt > n) { n = cnt; worst = pcv; }
						char msg[192];
						std::snprintf(msg, sizeof msg,
							"auto-map limit: %llu pages grown (%llu KB); the address is %#x "
							"and the busiest unmapped-access pc is %#x x%llu",
							static_cast<unsigned long long>(m_autoPages.size()),
							static_cast<unsigned long long>(m_autoPages.size() * 4),
							_addr, worst, static_cast<unsigned long long>(n));
						m_why = msg;
						m_illegal = true;
					}
					m_autoScrap.assign(g_autoPageSize, 0);
					return m_autoScrap.data() + (_addr & (g_autoPageSize - 1));
				}
				it = m_autoPages.emplace(page, std::vector<uint8_t>(g_autoPageSize, 0)).first;
			}
			m_lastAutoPage = page;
			m_lastAutoData = &it->second;
		}
		return m_lastAutoData->data() + (_addr & (g_autoPageSize - 1));
	}

	void Machine::noteUnmapped(const char _kind, const uint32_t _addr, const uint8_t _size,
		const uint32_t _val)
	{
		++m_unmappedCount;
		const auto p = pc();
		if(_kind == 'r')
		{
			++m_unmappedReads;
			++m_unmappedReadPcs[p];
		}
		++m_unmappedPages[_addr >> 16];
		++m_unmappedPcs[p];
		if(m_unmapped.size() < 4096)
			m_unmapped.push_back({_kind, p, _addr, _size, _val});
	}

	bool Machine::isPeripheral(const uint32_t _addr) const
	{
		for(const auto& p : g_periph)
			if(_addr >= p.base && _addr - p.base < p.size)
				return true;
		return false;
	}

	uint32_t Machine::peripheralRead(const uint32_t _addr, const uint8_t _size)
	{
		m_periphTouched = true;
		if(m_coproc)
		{
			uint32_t v = 0;
			if(m_coproc->read(_addr, _size, v))
			{
				if(m_periphTraceOn && m_periphTrace.size() < 300000)
					m_periphTrace.push_back({'R', pc(), _addr, _size, v});
				return v;
			}
		}
		// The models first, once installed; anything they do not own falls
		// through to the boot's override table below.
		if(m_periphReadFn)
		{
			uint32_t v = 0;
			if(m_periphReadFn(_addr, _size, v))
			{
				if(m_periphLog.size() < 4096)
					m_periphLog.push_back({'R', pc(), _addr, _size, v});
		if(m_periphTraceOn && m_periphTrace.size() < 300000)
			m_periphTrace.push_back({'R', pc(), _addr, _size, v});
				return v;
			}
		}
		if(const auto it = m_overrideFns.find(_addr); it != m_overrideFns.end())
		{
			const auto v = it->second();
			if(m_periphLog.size() < 4096)
				m_periphLog.push_back({'R', pc(), _addr, _size, v});
		if(m_periphTraceOn && m_periphTrace.size() < 300000)
			m_periphTrace.push_back({'R', pc(), _addr, _size, v});
			return v;
		}
		// Byte by byte, big-endian, so an access of any width or alignment sees
		// the same bytes. Anything without an override reads ALL-ONES, which is
		// what satisfies the boot's wait-until-set spins (route A's default).
		uint32_t v = 0;
		for(uint32_t i = 0; i < _size; ++i)
		{
			const auto it = m_overrides.find(_addr + i);
			v = (v << 8) | (it != m_overrides.end() ? it->second : 0xff);
		}
		if(m_periphLog.size() < 4096)
			m_periphLog.push_back({'R', pc(), _addr, _size, v});
		if(m_periphTraceOn && m_periphTrace.size() < 300000)
			m_periphTrace.push_back({'R', pc(), _addr, _size, v});
		return v;
	}

	void Machine::peripheralWrite(const uint32_t _addr, const uint8_t _size, const uint32_t _val)
	{
		m_periphTouched = true;
		if(m_hostPortLogOn && _addr >= 0x20000000 && _addr < 0x20001000
			&& m_hostPortLog.size() < 4000000)
			m_hostPortLog.push_back({m_instructions, currentPc(), _addr, _val, _size});
		if(m_periphTraceOn && m_periphTrace.size() < 300000)
			m_periphTrace.push_back({'W', pc(), _addr, _size, _val});
		// A write the co-processor owns is not a boot write for the models to
		// replay (with the DSPs attached the boot makes 164,829 host-port
		// writes; the models' seed stays the 8,235 route A counts).
		if(m_coproc && m_coproc->write(_addr, _size, _val))
			return;
		if(m_periphWriteLogOn)
			m_periphWrites.push_back({_addr, _size, _val});
		if(m_periphLog.size() < 4096)
			m_periphLog.push_back({'W', pc(), _addr, _size, _val});
		if(m_periphWriteFn)
			m_periphWriteFn(_addr, _size, _val);
	}

	void Machine::endPeripheralWriteLog()
	{
		m_periphWriteLogOn = false;
		m_periphWrites.clear();
		m_periphWrites.shrink_to_fit();
	}

	std::string Machine::memStat() const
	{
		char b[512];
		std::snprintf(b, sizeof b, "periphWrites=%zu(%s) periphLog=%zu periphTrace=%zu hostPortLog=%zu pcHits=%zu profile=%zu"
			" unmapped=%zu unmappedPages=%zu unmappedPcs=%zu unmappedReadPcs=%zu autoPages=%zu writeWatches=%zu",
			m_periphWrites.size(), m_periphWriteLogOn ? "on" : "off", m_periphLog.size(), m_periphTrace.size(),
			m_hostPortLog.size(), m_pcHits.size(), m_profile.size(), m_unmapped.size(), m_unmappedPages.size(),
			m_unmappedPcs.size(), m_unmappedReadPcs.size(), m_autoPages.size(), m_writeWatches.size());
		return b;
	}

	uint32_t Machine::vbr() const
	{
		return m68k_get_reg(const_cast<mc68k::CpuState*>(getCpuState()), M68K_REG_VBR);
	}

	bool Machine::step()
	{
		const auto p = pc();
		++m_instructions;		// O9b: the RTOS phase steps through here; without this every PC-watch stamp read the boot's last count
		if(p == m_pcCountAddr)
			++m_pcCount;
		if(!m_watchPc.empty())
			notePcWatch(p);
		if(m_profileEvery && (m_instructions % m_profileEvery) == 0)
			profileSample(p);		// the RTOS phase steps through here, not run() (O9b's coverage)
		frameProfCount(p);
		const auto op = read16(p);
#ifdef OT_CF_COST
		if(m_cost) costBefore(p, op);
#endif
		// The EMAC and mov3q are A-line: Musashi routes 0xAxxx to the A-line
		// EXCEPTION, not to the illegal-instruction callback the V4e layer
		// hooks, so they are dispatched here (see run(), same rule).
		if((op & 0xf000) == 0xa000)
		{
			setPC(p + 2);
			if(v4e::execute(*this, op) == v4e::Result::Handled)
			{
#ifdef OT_CF_COST
				m_costCpu = false;
#endif
				++m_v4e;
				if(m_coproc)
					m_coproc->tickInstructions(1);
				return true;
			}
			setPC(p);
		}
		exec();
#ifdef OT_CF_COST
		if(m_cost) costAfter(p, op);
#endif
		if(m_coproc)
			m_coproc->tickInstructions(1);
		return !m_illegal;
	}

	bool Machine::stepFast()
	{
		const uint32_t p = pcFast();
		++m_instructions;
		if(p == m_pcCountAddr)
			++m_pcCount;
		if(!m_watchPc.empty())
			notePcWatch(p);
		if(m_profileEvery && (m_instructions % m_profileEvery) == 0)
			profileSample(p);
		frameProfCount(p);
		// The opcode: the inline read16 (O15c) -- the page's own bytes while
		// the PC is inside a region page, the slow body anywhere else (the
		// alias, a grown page, a peripheral: each behaves exactly as step()
		// has it). O15a read the SDRAM region's bytes directly here; the
		// table makes that the general case.
		const uint16_t op = read16(p);
#ifdef OT_CF_COST
		if(m_cost) costBefore(p, op);
#endif
		if((op & 0xf000) == 0xa000)
		{
			setPC(p + 2);
			if(v4e::execute(*this, op) == v4e::Result::Handled)
			{
#ifdef OT_CF_COST
				m_costCpu = false;
#endif
				++m_v4e;
				if(m_coproc)
					m_coproc->tickInstructions(1);
				return true;
			}
			setPC(p);
		}
		execInstruction();
#ifdef OT_CF_COST
		if(m_cost) costAfter(p, op);
#endif
		if(m_coproc)
			m_coproc->tickInstructions(1);
		return !m_illegal;
	}

	uint8_t Machine::read8Slow(const uint32_t _a0)
	{
		if(isPeripheral(_a0))
			{ OT_COST_PAUSE; return static_cast<uint8_t>(peripheralRead(_a0, 1)); }
		const uint32_t _addr = alias(_a0);
		if(auto* const r = find(_addr, 1))
		{
			const auto v = r->data[_addr - r->base];
			if(!m_readWatches.empty()) noteWatchedRead(_addr, 1, v);
			return v;
		}
		noteUnmapped('r', _addr, 1, 0xff);
		if(m_autoMap)
			return *autoByte(_addr, true);
		return 0xff;
	}

	uint16_t Machine::read16Slow(const uint32_t _a0)
	{
		if(isPeripheral(_a0))
			{ OT_COST_PAUSE; return static_cast<uint16_t>(peripheralRead(_a0, 2)); }
		const uint32_t _addr = alias(_a0);
		if(auto* const r = find(_addr, 2))
		{
			const auto o = _addr - r->base;
			const auto v = static_cast<uint16_t>((r->data[o] << 8) | r->data[o + 1]);
			if(!m_readWatches.empty()) noteWatchedRead(_addr, 2, v);
			return v;
		}
		noteUnmapped('r', _addr, 2, 0xffff);
		if(m_autoMap)
			return static_cast<uint16_t>((*autoByte(_addr, true) << 8) | *autoByte(_addr + 1, true));
		return 0xffff;
	}

	// A write the region model cannot honour. It cannot happen if `find` is
	// right -- which is the point: without this the emulator DIES inside
	// Musashi's opcode handler with a bare SIGSEGV and no report at all, and
	// three runs were spent on that (O6, 8 Sep 2026). Stopping the machine
	// keeps the PC, the address and the whole report.
	void Machine::badWrite(const char* _what, const uint32_t _addr, const uint8_t _size)
	{
		if(m_illegal)
			return;
		char msg[192];
		std::snprintf(msg, sizeof msg, "%s: %u-byte write to %#x at pc %#x could not be placed",
			_what, _size, _addr, currentPc());
		m_why = msg;
		m_illegal = true;
	}

	void Machine::write8Slow(const uint32_t _a0, const uint8_t _val)
	{
		if(!m_writeWatches.empty())
			noteWatchedWrite(_a0, 1, _val);
		if(isPeripheral(_a0))
			{ OT_COST_PAUSE; return peripheralWrite(_a0, 1, _val); }
		const uint32_t _addr = alias(_a0);
		if(auto* const r = find(_addr, 1))
		{
			const auto o = _addr - r->base;
			if(o >= r->data.size())
				return badWrite("region", _addr, 1);
			r->data[o] = _val;
		}
		else
		{
			noteUnmapped('w', _addr, 1, _val);
			if(m_autoMap)
			{
				if(auto* const b = autoByte(_addr, true))
					*b = _val;
				else
					badWrite("auto-map", _addr, 1);
			}
		}
	}

	void Machine::write16Slow(const uint32_t _a0, const uint16_t _val)
	{
		if(!m_writeWatches.empty())
			noteWatchedWrite(_a0, 2, _val);
		if(isPeripheral(_a0))
			{ OT_COST_PAUSE; return peripheralWrite(_a0, 2, _val); }
		const uint32_t _addr = alias(_a0);
		if(auto* const r = find(_addr, 2))
		{
			const auto o = _addr - r->base;
			r->data[o]     = static_cast<uint8_t>(_val >> 8);
			r->data[o + 1] = static_cast<uint8_t>(_val);
		}
		else
		{
			noteUnmapped('w', _addr, 2, _val);
			if(m_autoMap)
			{
				*autoByte(_addr, true)     = static_cast<uint8_t>(_val >> 8);
				*autoByte(_addr + 1, true) = static_cast<uint8_t>(_val);
			}
		}
	}

	uint32_t Machine::read32Slow(const uint32_t _a0)
	{
		if(isPeripheral(_a0))
			{ OT_COST_PAUSE; return peripheralRead(_a0, 4); }
		const uint32_t _addr = alias(_a0);
		if(auto* const r = find(_addr, 4))
		{
			const auto o = _addr - r->base;
			const auto v = (static_cast<uint32_t>(r->data[o]) << 24) | (static_cast<uint32_t>(r->data[o + 1]) << 16)
				 | (static_cast<uint32_t>(r->data[o + 2]) << 8) | r->data[o + 3];
			if(!m_readWatches.empty()) noteWatchedRead(_addr, 4, v);
			return v;
		}
		noteUnmapped('r', _addr, 4, 0xffffffff);
		if(m_autoMap)
			return (static_cast<uint32_t>(*autoByte(_addr, true)) << 24)
				 | (static_cast<uint32_t>(*autoByte(_addr + 1, true)) << 16)
				 | (static_cast<uint32_t>(*autoByte(_addr + 2, true)) << 8)
				 | *autoByte(_addr + 3, true);
		return 0xffffffff;
	}

	void Machine::write32Slow(const uint32_t _a0, const uint32_t _val)
	{
		if(!m_writeWatches.empty())
			noteWatchedWrite(_a0, 4, _val);
		if(isPeripheral(_a0))
			{ OT_COST_PAUSE; return peripheralWrite(_a0, 4, _val); }
		const uint32_t _addr = alias(_a0);
		if(auto* const r = find(_addr, 4))
		{
			const auto o = _addr - r->base;
			r->data[o]     = static_cast<uint8_t>(_val >> 24);
			r->data[o + 1] = static_cast<uint8_t>(_val >> 16);
			r->data[o + 2] = static_cast<uint8_t>(_val >> 8);
			r->data[o + 3] = static_cast<uint8_t>(_val);
		}
		else
		{
			noteUnmapped('w', _addr, 4, _val);
			if(m_autoMap)
			{
				*autoByte(_addr, true)     = static_cast<uint8_t>(_val >> 24);
				*autoByte(_addr + 1, true) = static_cast<uint8_t>(_val >> 16);
				*autoByte(_addr + 2, true) = static_cast<uint8_t>(_val >> 8);
				*autoByte(_addr + 3, true) = static_cast<uint8_t>(_val);
			}
		}
	}

	uint32_t Machine::readIrqUserVector(const uint8_t _level)
	{
		const auto vec = Mc68k::readIrqUserVector(_level);
		if(m_ack && vec != 0xffffffffu)
			m_ack(static_cast<uint8_t>(vec), _level);
		return vec;
	}

	uint32_t Machine::getA7() const
	{
		return m68k_get_reg(const_cast<void*>(static_cast<const void*>(getCpuState())), M68K_REG_A7);
	}

	void Machine::setA7(const uint32_t _v)
	{
		m68k_set_reg(getCpuState(), M68K_REG_A7, _v);
	}

	uint32_t Machine::getD0() const
	{
		return m68k_get_reg(const_cast<void*>(static_cast<const void*>(getCpuState())), M68K_REG_D0);
	}

	void Machine::notePcWatch(const uint32_t _pc)
	{
		if(m_pcHits.size() >= 2000000)	// ⚠️ was 4,000: ten watched PCs filled it 25 frames into a run, before the trig it was set for (O9b)
			return;
		for(const auto a : m_watchPc)
			if(a == _pc)
			{
				PcHit h{m_instructions, _pc, getD(0), getD(1), getA(0), getA(1), getA7(), {}};
				for(int i = 0; i < 5; ++i)
					h.stack[i] = peek32(h.sp + 4 * static_cast<uint32_t>(i));
				for(int i = 0; i < 8; ++i)
					h.d[i] = getD(i);
				for(int i = 0; i < 7; ++i)
					h.a[i] = getA(i);
				m_pcHits.push_back(h);
				return;
			}
	}

	uint32_t Machine::getD(const int _n) const
	{
		return m68k_get_reg(const_cast<void*>(static_cast<const void*>(getCpuState())),
			static_cast<m68k_register_t>(M68K_REG_D0 + _n));
	}

	uint32_t Machine::getA(const int _n) const
	{
		return m68k_get_reg(const_cast<void*>(static_cast<const void*>(getCpuState())),
			static_cast<m68k_register_t>(M68K_REG_A0 + _n));
	}

	uint32_t Machine::peek32(const uint32_t _addr)
	{
		return read32(_addr);
	}

	void Machine::poke32(const uint32_t _addr, const uint32_t _val)
	{
		write16(_addr, static_cast<uint16_t>(_val >> 16));
		write16(_addr + 2, static_cast<uint16_t>(_val));
	}

	bool Machine::mapped(const uint32_t _addr, const uint32_t _len)
	{
		for(uint64_t a = _addr; a < static_cast<uint64_t>(_addr) + _len; )
		{
			const auto a32 = static_cast<uint32_t>(a);
			if(isPeripheral(a32))
			{
				++a;
				continue;
			}
			const auto al = alias(a32);
			if(const auto* const r = find(al, 1))
			{
				a += (r->base + r->data.size()) - al;	// skip to the region's end
				continue;
			}
			if(autoByte(al, false))
			{
				++a;
				continue;
			}
			return false;
		}
		return true;
	}

	void Machine::addWriteWatch(const uint32_t _begin, const uint32_t _end, WriteWatch _cb)
	{
		m_writeWatches.push_back({_begin, _end, std::move(_cb)});
		// O15c: from now on every write takes the slow body, where the watch
		// is compared (watches are never removed, so this never goes back).
		m_writeSlow = !m_writeWatches.empty();
	}

	void Machine::addReadWatch(const uint32_t _begin, const uint32_t _end, WriteWatch _cb)
	{
		m_readWatches.push_back({_begin, _end, std::move(_cb)});
		m_readSlow = true;			// every read takes the slow body, where the watch is compared
	}

	void Machine::noteWatchedRead(const uint32_t _a0, const uint8_t _size, const uint32_t _val)
	{
		const uint32_t _addr = alias(_a0);
		for(const auto& w : m_readWatches)
			if(_addr + _size > w.begin && _addr <= w.end)
				w.cb(_addr, _size, _val, currentPc());
	}

	void Machine::noteWatchedWrite(const uint32_t _a0, const uint8_t _size, const uint32_t _val)
	{
		// FOLD THE ALIAS FIRST. A watch is set on the cached address; the OS
		// writes its DMA-style buffers through the uncached one (0x4ffc9010
		// for the sector bounce buffer), and until 10 Sep 2026 those stores
		// were compared unfolded -- a watch on 0x47fc7410.. reported "0
		// write(s)" while the dump of the same range held 18,944 bytes of
		// sample data. Same blindness as the ring clear, one layer down.
		const uint32_t _addr = alias(_a0);
		for(const auto& w : m_writeWatches)
			if(_addr + _size > w.begin && _addr <= w.end)
				w.cb(_addr, _size, _val, currentPc());
	}

	uint32_t Machine::currentPc() const
	{
		return m68k_get_reg(const_cast<void*>(static_cast<const void*>(getCpuState())), M68K_REG_PPC);
	}

#ifdef OT_CF_COST
	// CF COST: the instruction's own fetch and mask, a cache push, then count the data accesses it makes.
	void Machine::costBefore(const uint32_t _pc, const uint16_t _op)
	{
		m_cost->instruction(_pc, static_cast<uint8_t>((sr() >> 8) & 7));
		if((_op & 0xff20) == 0xf420)		// cpushl / cpusha: 1111 0100 cc 1 ss rrr (cc 1 data, 2 instruction)
		{
			const bool d = (_op >> 6) & 1, i = (_op >> 7) & 1;
			const uint32_t ss = (_op >> 3) & 3;
			if(ss == 1)
				m_cost->pushLine(m68k_get_reg(getCpuState(), static_cast<m68k_register_t>(M68K_REG_A0 + (_op & 7))), d, i);
			else if(ss == 3)
				m_cost->pushAll(d, i);
		}
		m_costCpu = true;
	}

	// The branch it took, if it was one: a conditional Bcc that jumped forward is the one the core mispredicts.
	void Machine::costAfter(const uint32_t _pc, const uint16_t _op)
	{
		m_costCpu = false;
		if((_op & 0xf000) != 0x6000)
			return;
		const uint32_t d8 = _op & 0xff;
		const uint32_t next = _pc + (d8 == 0 ? 4 : d8 == 0xff ? 6 : 2);
		const uint32_t now = pcFast();
		if(now == next)
			return;
		const bool cond = (_op & 0x0e00) != 0;	// 0x60 BRA, 0x61 BSR: predicted taken
		m_cost->branch(cond && now > _pc, !(cond && now > _pc));
	}
#endif

	uint32_t Machine::sr() const
	{
		return m68k_get_reg(const_cast<void*>(static_cast<const void*>(getCpuState())), M68K_REG_SR);
	}

	uint32_t Machine::pc() const
	{
		return getPC();
	}

	uint32_t Machine::onIllegalInstruction(const uint32_t _opcode)
	{
		// FIRST the V4e layer: this Musashi is ColdFire V2 and the firmware is
		// V4e, so most of what lands here is not illegal at all, merely absent
		// (v4e.cpp). A nonzero return tells Musashi to take no exception.
		if(v4e::execute(*this, _opcode) == v4e::Result::Handled)
		{
			++m_v4e;
			return 1;
		}

		// Genuinely unknown: report the opcode and the instruction's OWN
		// address -- REG_PPC, not the PC, which Musashi has already advanced
		// past the opcode word -- and stop. Letting the exception run would
		// send the boot somewhere meaningless and hide the cause.
		const auto at = m68k_get_reg(getCpuState(), M68K_REG_PPC);
		char buf[256] = {};
		disassemble(at, buf);
		char msg[512];
		std::snprintf(msg, sizeof msg,
			"unimplemented opcode %04x at %06x after %llu instructions (%s)",
			_opcode & 0xffff, at, static_cast<unsigned long long>(m_instructions), buf);
		m_why = msg;
		m_illegal = true;
		return 0;
	}

	// Route A's `try_auto_poke`, instruction for instruction. Scan 48 bytes
	// around the loop for `move.w (abs).w,d0` (3038) or `move.w (abs).l,d0`
	// (3039), then within the next 20 bytes for `cmpi.l #imm,d0` (0c80) or
	// `cmpi.w #imm,d0` (0c40); write the immediate to the flag as a WORD.
	bool Machine::tryAutoPoke(const uint32_t _pcInLoop)
	{
		const uint32_t lo = _pcInLoop - 16;
		uint8_t blk[48];
		for(uint32_t i = 0; i < sizeof blk; ++i)
			blk[i] = read8(lo + i);

		const auto be16 = [&](const uint32_t _i)
		{
			return static_cast<uint32_t>((blk[_i] << 8) | blk[_i + 1]);
		};
		const auto be32 = [&](const uint32_t _i)
		{
			return (be16(_i) << 16) | be16(_i + 2);
		};

		for(uint32_t i = 0; i + 6 < sizeof blk; i += 2)
		{
			uint32_t addr, k;
			if(be16(i) == 0x3038)						// (abs).w -- sign-extended
			{
				addr = static_cast<uint32_t>(static_cast<int32_t>(static_cast<int16_t>(be16(i + 2))));
				k = i + 4;
			}
			else if(be16(i) == 0x3039)					// (abs).l
			{
				addr = be32(i + 2);
				k = i + 6;
			}
			else
				continue;

			bool found = false;
			uint32_t imm = 0;
			for(uint32_t j = k; j < std::min<uint32_t>(i + 20, sizeof blk - 2); j += 2)
			{
				if(be16(j) == 0x0c80) { imm = be32(j + 2); found = true; break; }	// cmpi.l
				if(be16(j) == 0x0c40) { imm = be16(j + 2); found = true; break; }	// cmpi.w
			}
			if(!found)
				continue;

			write16(addr, static_cast<uint16_t>(imm));
			m_autoPokes.push_back({lo + i, addr, imm});
			return true;
		}
		return false;
	}

	Machine::Stop Machine::run(const uint64_t _maxInstructions)
	{
		for(m_instructions = 0; m_instructions < _maxInstructions; ++m_instructions)
		{
			const auto p = pc();
			const auto op = read16(p);

			// THE EMAC IS A-LINE, and Musashi routes 0xAxxx to the A-line
			// EXCEPTION, not to the illegal-instruction callback the V4e layer
			// hooks (`m68ki_exception_1010`, no callback of its own). So the
			// EMAC is dispatched here instead, from the fetch this loop already
			// does for the handoff check -- which keeps the vendored Musashi
			// unpatched and costs nothing extra.
			//
			// ⚠️ The V4e layer expects the PC PAST the opcode word, the way
			// Musashi leaves it on the illegal path, so advance it first.
			if((op & 0xf000) == 0xa000)
			{
				setPC(p + 2);
				if(v4e::execute(*this, op) == v4e::Result::Handled)
				{
					++m_v4e;
					if(m_coproc)
						m_coproc->tickInstructions(1);
					continue;
				}
				setPC(p);				// not ours: let Musashi take its exception
			}

			if(op == g_trap0)
			{
				char msg[128];
				std::snprintf(msg, sizeof msg, "reached the RTOS handoff (trap #0) at pc %06x", p);
				m_why = msg;
				return Stop::Handoff;
			}
			if(m_profileEvery && (m_instructions % m_profileEvery) == 0)
				profileSample(p);
			frameProfCount(p);
			if(p == m_pcCountAddr)
				++m_pcCount;
			if(!m_watchPc.empty())
				notePcWatch(p);
			if(m_step)
				m_step(*this, p);
			exec();
			if(m_coproc)
				m_coproc->tickInstructions(1);
			if(m_illegal)
				return Stop::Illegal;

			// The stall check, once per burst.
			if((m_instructions % g_burst) == g_burst - 1)
			{
				m_window.push_back(pc());
				m_windowWrites.push_back(m_writes);
				std::array<uint32_t, 7> aregs;
				for(int r = 0; r < 7; ++r)
					aregs[r] = m68k_get_reg(getCpuState(), static_cast<m68k_register_t>(M68K_REG_A0 + r));
				m_windowAregs.push_back(aregs);
				if(m_window.size() > g_stallBursts)
				{
					m_window.erase(m_window.begin());
					m_windowWrites.erase(m_windowWrites.begin());
					m_windowAregs.erase(m_windowAregs.begin());
				}
				if(m_window.size() == g_stallBursts)
				{
					const auto lo = *std::min_element(m_window.begin(), m_window.end());
					const auto hi = *std::max_element(m_window.begin(), m_window.end());
					if(hi - lo <= 64)
					{
						// A memset makes progress; a poll does not. Nor does a
						// walk: an address register that moved 4 KB or more.
						bool walked = false;
						for(int r = 0; r < 7; ++r)
						{
							const auto a = m_windowAregs.front()[r], b = m_windowAregs.back()[r];
							walked |= (a > b ? a - b : b - a) >= 4096;
						}
						if(m_windowWrites.back() - m_windowWrites.front() > 2000 || walked)
							m_window.clear(), m_windowWrites.clear(), m_windowAregs.clear();
						else if(tryAutoPoke(pc()))
							m_window.clear(), m_windowWrites.clear(), m_windowAregs.clear();
						else
						{
							char msg[160];
							std::snprintf(msg, sizeof msg,
								"unrecognised spin at %06x after %llu instructions",
								pc(), static_cast<unsigned long long>(m_instructions));
							m_why = msg;
							return Stop::Fault;
						}
					}
				}
			}
		}
		m_why = "instruction budget exhausted";
		return Stop::Budget;
	}
}
