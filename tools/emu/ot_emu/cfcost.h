#pragma once
// CF COST (--cf-cost): an estimate of what the ColdFire's time would be on a unit, from the instructions the port
// runs plus the memory classes they touch, priced by the CF CALIB kernels measured on a unit
// (modules/cf-calib, tools/hw/cf_calib.py; docs/firmware/CHIP.md "ColdFire access costs on a unit").
//
// The port charges one step per instruction. On a unit an instruction that hits the caches costs about that
// (5.2-5.4 ns), and a data-cache line fill costs about 100 ns more. So the model keeps a data cache and an
// instruction cache shaped as the MCF54454's (16 KB each, 4-way, 16-byte lines, LRU here; the chip's
// replacement policy is not modelled exactly), classifies every CPU data access by address, and counts
// taken forward branches (statically predicted not taken: +3.3 cycles measured). DMA and device-model
// accesses are not the CPU's and are not counted; bus contention with DMA is not modelled.
//
// What it reports, per interrupt mask (mask 5 is the frame interrupt and what it calls): instructions,
// each class's count, and the estimate in ns. Per pass of mask 5 (an entry from a lower mask) as well, so
// the figure compares with LOAD METER's CFIRE on a unit.
#include <array>
#include <cstdlib>
#include <cstdint>
#include <cstdio>
#include <unordered_map>

namespace ot
{
	class CfCost;
	inline CfCost* g_cfCost = nullptr;		// set by main for --cf-cost: the eDMA model reports its starts here

	class CfCost
	{
	public:
		// The prices, ns, from the CF CALIB unit run (two 30 s runs, agreeing within 0.4 ticks). Extra cost is
		// on top of the instruction's own base.
		struct Prices
		{
			// One core cycle at 264 MHz: the ALU, cache-hit and SRAM kernels' minimum is 16 ticks for 32 operations,
			// exactly one cycle each. Their mean (5.2-5.4 ns) adds the kernel's own instruction fetch, which the
			// instruction cache below prices; every extra here is a kernel's mean less the ALU kernel's mean.
			double base = 1e9 / 264e6;
			double dMissLoad = 99.0;		// a load that fills a line (MISS)
			double dMissStore = 83.2;		// a store that misses: copyback write-allocate (MST)
			double dirtyEvict = 34.0;		// a fill that evicts a dirty line: cpushl dirty 80 - clean 46 (CHIP.md), unconfirmed
			double uncLoad = 68.0;			// UNC
			double uncStore = 40.9;			// UNCST
			double sram = 0.0;				// SRAM: the kernel's minimum is one cycle, as ALU's (its mean is 1.1 ns above ALU's)
			double periph = 25.0;			// a peripheral register (CHIP.md: timer 30, USB 45), unconfirmed per device
			double flexbus = 55.0;			// a FlexBus access below 0x40000000 (4 FB_CLK at 66 MHz), unconfirmed
			double iMiss = 22.0;			// an instruction line fill: CF_BURN spread vs tight on a unit, sequential code
			// A taken forward Bcc costs 12.6 ns more when cold (BRANCH: each kernel branch runs once in ten frames).
			// Hot ones are free: the idle frame interrupt takes ~900 a frame, and its unit time matches its
			// instructions at one cycle each without them. So the default prices none; counted, not charged.
			double fwdTaken = 0.0;
		};

		enum Class { DHIT, DMISS_LD, DMISS_ST, DIRTY, UNC_LD, UNC_ST, SRAM_A, PERIPH, FLEXBUS, IMISS, FWD_TAKEN, OTHER_TAKEN,
			DMA_M2M, DMA_BYTES, N_CLASS };
		static constexpr const char* g_names[N_CLASS] = { "dhit", "dmiss_ld", "dmiss_st", "dirty_evict", "unc_ld", "unc_st",
			"sram", "periph", "flexbus", "imiss", "fwd_taken", "other_taken", "dma_m2m", "dma_bytes" };

		Prices prices;

		// Per-PC counts of each class at mask 5 (--cf-cost-pcs): which instructions pay.
		bool pcs = false;
		std::unordered_map<uint64_t, uint64_t> pcCounts;
		void instruction(uint32_t _pc, uint8_t _mask)
		{
			m_pc = _pc;
			if(_mask >= 5 && m_mask < 5)
				++m_passes[_mask];
			m_mask = _mask;
			++m_insns[_mask];
			if(!m_icache.access(_pc & ~0xfu, false).hit)
				++m_counts[_mask][IMISS];
		}

		void branch(bool _forwardTaken, bool _otherTaken)
		{
			if(_forwardTaken) ++m_counts[m_mask][FWD_TAKEN];
			else if(_otherTaken) ++m_counts[m_mask][OTHER_TAKEN];
		}

		void data(uint32_t _a, bool _write)
		{
			const uint64_t before = pcs && m_mask == 5 ? total() : 0;
			dataCount(_a, _write);
			if(pcs && m_mask == 5)
				for(int k = 0; k < N_CLASS; ++k)
					if(m_counts[5][k] != m_last[k]) { ++pcCounts[(static_cast<uint64_t>(k) << 32) | m_pc]; m_last[k] = m_counts[5][k]; }
			(void)before;
		}
		void dataCount(uint32_t _a, bool _write)
		{
			auto& c = m_counts[m_mask];
			if(_a >= 0x40000000u && _a < 0x48000000u)
			{
				const auto r = m_dcache.access(_a & ~0xfu, _write);
				if(r.hit) ++c[DHIT];
				else
				{
					++c[_write ? DMISS_ST : DMISS_LD];
					if(r.evictedDirty) ++c[DIRTY];
				}
			}
			else if(_a >= 0x48000000u && _a < 0x50000000u)	++c[_write ? UNC_ST : UNC_LD];
			else if(_a >= 0x80000000u && _a < 0x80010000u)	++c[SRAM_A];
			else if(_a >= 0xec000000u)						++c[PERIPH];
			else											++c[FLEXBUS];
		}

		// A memory-to-memory eDMA start (periph.cpp Edma::start). The port completes it at once; the firmware
		// busy-waits for it (0x400035a8), so on a unit its bytes are CPU time the port never sees.
		void dma(uint32_t _bytes) { ++m_counts[m_mask][DMA_M2M]; m_counts[m_mask][DMA_BYTES] += _bytes; }

		// cpushl / cpusha: invalidate (the stock CACR leaves DPI clear, so a push invalidates)
		void pushLine(uint32_t _a, bool _d, bool _i) { if(_d) m_dcache.invalidate(_a & ~0xfu); if(_i) m_icache.invalidate(_a & ~0xfu); }
		void pushAll(bool _d, bool _i) { if(_d) m_dcache.clear(); if(_i) m_icache.clear(); }

		double estimateNs(int _mask) const
		{
			const auto& c = m_counts[_mask];
			const auto& p = prices;
			return m_insns[_mask] * p.base + c[DMISS_LD] * p.dMissLoad + c[DMISS_ST] * p.dMissStore + c[DIRTY] * p.dirtyEvict
				+ c[UNC_LD] * p.uncLoad + c[UNC_ST] * p.uncStore + c[SRAM_A] * p.sram + c[PERIPH] * p.periph
				+ c[FLEXBUS] * p.flexbus + c[IMISS] * p.iMiss + c[FWD_TAKEN] * p.fwdTaken;
		}

		void reset()
		{
			m_insns = {};
			m_passes = {};
			for(auto& c : m_counts) c = {};
			pcCounts.clear();
			m_last = {};
		}

		// One JSON object: per mask, the counts, the estimate, and per pass of that mask.
		void report(FILE* _f) const
		{
			std::fprintf(_f, "{\"prices_ns\":{\"base\":%.1f,\"dmiss_ld\":%.1f,\"dmiss_st\":%.1f,\"dirty_evict\":%.1f,\"unc_ld\":%.1f,"
				"\"unc_st\":%.1f,\"sram\":%.1f,\"periph\":%.1f,\"flexbus\":%.1f,\"imiss\":%.1f,\"fwd_taken\":%.1f},\"masks\":{",
				prices.base, prices.dMissLoad, prices.dMissStore, prices.dirtyEvict, prices.uncLoad, prices.uncStore, prices.sram,
				prices.periph, prices.flexbus, prices.iMiss, prices.fwdTaken);
			bool first = true;
			for(int m = 0; m < 8; ++m)
			{
				if(!m_insns[m]) continue;
				std::fprintf(_f, "%s\"%d\":{\"insns\":%llu,\"passes\":%llu,\"est_ns\":%.0f,\"port_ns\":%.0f", first ? "" : ",", m,
					static_cast<unsigned long long>(m_insns[m]), static_cast<unsigned long long>(m_passes[m]), estimateNs(m),
					m_insns[m] * prices.base);
				for(int k = 0; k < N_CLASS; ++k)
					std::fprintf(_f, ",\"%s\":%llu", g_names[k], static_cast<unsigned long long>(m_counts[m][k]));
				std::fprintf(_f, "}");
				first = false;
			}
			std::fprintf(_f, "}");
			if(pcs)
			{
				std::fprintf(_f, ",\"pcs\":[");
				bool f1 = true;
				for(const auto& [k, n] : pcCounts)
				{
					std::fprintf(_f, "%s[\"%s\",\"%#x\",%llu]", f1 ? "" : ",", g_names[k >> 32], static_cast<unsigned>(k & 0xffffffffu), static_cast<unsigned long long>(n));
					f1 = false;
				}
				std::fprintf(_f, "]");
			}
			std::fprintf(_f, "}\n");
		}

	private:
		struct Result { bool hit; bool evictedDirty; };
		class Cache		// 16 KB, 4 ways, 16-byte lines: 256 sets
		{
		public:
			Result access(uint32_t _line, bool _write)
			{
				auto& s = m_sets[(_line >> 4) & 255];
				++m_clock;
				for(auto& w : s)
					if(w.valid && w.tag == _line) { w.used = m_clock; w.dirty |= _write; return { true, false }; }
				Way* v = &s[0];
				bool empty = false;
				for(auto& w : s)
					if(!w.valid) { v = &w; empty = true; break; }
				if(!empty)
				{
					if(roundRobin())			// one replacement counter for the whole cache, advanced on every fill
						v = &s[m_rr++ & 3];
					else
						for(auto& w : s)
							if(w.used < v->used) v = &w;
				}
				const bool dirty = v->valid && v->dirty;
				*v = { _line, m_clock, true, _write };
				return { false, dirty };
			}
			void invalidate(uint32_t _line)
			{
				for(auto& w : m_sets[(_line >> 4) & 255])
					if(w.valid && w.tag == _line) w.valid = false;
			}
			void clear() { for(auto& s : m_sets) for(auto& w : s) w.valid = false; }
		private:
			struct Way { uint32_t tag = 0; uint64_t used = 0; bool valid = false; bool dirty = false; };
			std::array<std::array<Way, 4>, 256> m_sets{};
			uint64_t m_clock = 0;
			uint32_t m_rr = 0;
			static bool roundRobin() { static const bool rr = std::getenv("OT_COST_RR") != nullptr; return rr; }
		};

		uint64_t total() const { return 0; }
		uint32_t m_pc = 0;
		std::array<uint64_t, N_CLASS> m_last{};
		Cache m_dcache, m_icache;
		uint8_t m_mask = 7;
		std::array<uint64_t, 8> m_insns{}, m_passes{};
		std::array<std::array<uint64_t, N_CLASS>, 8> m_counts{};
	};
}
