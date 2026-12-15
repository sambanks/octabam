// --frame-profile's counter: every instruction counted under the SR interrupt mask it ran at, one row per
// frameMark(), and nothing counted while it is off. A program of nops at the load base, so no stock image.
#include <cstdio>
#include <vector>

#include "machine.h"

#include "mc68k/Musashi/m68k.h"
#include "mc68k/cpuState.h"

namespace
{
	int g_failures = 0;

	void check(const char* _what, const uint64_t _got, const uint64_t _want)
	{
		const bool ok = _got == _want;
		if(!ok)
			++g_failures;
		std::printf("  [%s] %-48s got %llu want %llu\n", ok ? "PASS" : "FAIL", _what,
			static_cast<unsigned long long>(_got), static_cast<unsigned long long>(_want));
	}

	void setMask(ot::Machine& _m, const uint32_t _mask)
	{
		m68k_set_reg(_m.getCpuState(), M68K_REG_SR, 0x2000 | (_mask << 8));
	}
}

int main()
{
	std::printf("frame profile gate:\n");
	std::vector<uint8_t> image;
	for(int i = 0; i < 256; ++i)
	{
		image.push_back(0x4e);		// nop
		image.push_back(0x71);
	}
	ot::Machine m(image);

	setMask(m, 0);
	m.run(5);
	check("nothing recorded while off", m.frameRows().size(), 0);

	m.setFrameProfile(true, 1, 0.0);
	setMask(m, 0);
	m.run(10);
	m.frameMark(2, 16.0);			// closes frame 1
	setMask(m, 5);
	m.run(7);
	setMask(m, 7);
	m.run(3);
	m.frameMark(3, 32.0);			// closes frame 2

	const auto& r = m.frameRows();
	check("one row per mark", r.size(), 2);
	if(r.size() == 2)
	{
		check("row 0 is the frame that started at the first mark", r[0].frame, 1);
		check("row 0's mask-0 count", r[0].byMask[0], 10);
		check("row 0's mask-5 count", r[0].byMask[5], 0);
		check("row 1 is frame 2", r[1].frame, 2);
		check("row 1 starts at sample 16", static_cast<uint64_t>(r[1].sample), 16);
		check("row 1's mask-0 count", r[1].byMask[0], 0);
		check("row 1's mask-5 count", r[1].byMask[5], 7);
		check("row 1's mask-7 count", r[1].byMask[7], 3);
	}

	m.setFrameProfile(false);
	setMask(m, 0);
	m.run(4);
	check("off again: no new row", m.frameRows().size(), 2);

	// OT_COVERAGE_DIR's bitmap: one bit per halfword, set where an instruction starts (0x40000400 + 2k for k nops).
	std::printf("coverage bitmap:\n");
	{
		std::vector<uint8_t> map(ot::Machine::g_covSpan / 16, 0);
		ot::Machine c(image);
		c.setCoverageMap(map.data());
		setMask(c, 0);
		c.run(6);
		const auto bit = [&](const uint32_t _addr)
		{
			const uint32_t o = _addr - ot::Machine::g_covBase;
			return static_cast<uint64_t>(map[o >> 4] >> ((o >> 1) & 7) & 1);
		};
		size_t set = 0;
		for(const uint8_t b : map)
			set += static_cast<size_t>(__builtin_popcount(b));
		check("six nops set six bits", set, 6);
		check("the first nop's bit", bit(0x40000400), 1);
		check("the sixth nop's bit", bit(0x4000040a), 1);
		check("the seventh halfword's bit is clear", bit(0x4000040c), 0);
	}

	std::printf(g_failures ? "frame profile gate: %d FAILED\n" : "frame profile gate: ok\n", g_failures);
	return g_failures ? 1 : 0;
}
