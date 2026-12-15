#include <unordered_set>
#include <unordered_map>
// ot_emu -- drive the headless Octatrack machine from the command line.
//
//   out/emu/ot_emu --image out/raw/section_3_MAIN_OS.bin [--max N] [--periph]
//
// MILESTONE O1: boot to the RTOS handoff. Route A is the oracle -- it reaches
// `trap #0` and reports the same peripheral touches -- so the useful output
// here is (a) where this stopped and (b) what it touched on the way, both
// directly comparable with `tools/emu/emu_rtos.py` / `emu_bringup.boot`.
//
// Expect it to stop on an unimplemented opcode long before the handoff: the
// vendored Musashi is ColdFire V2 and this firmware is V4e. That report is
// the work list for the ISA half of the port, one opcode at a time.
#include <cstdio>
#include <chrono>
#include <iostream>
#include <map>
#include <memory>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <cerrno>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>
#include <algorithm>
#include <utility>
#include <string>
#include <functional>
#include <poll.h>		// O15f: the paced child sleeps inside poll() on stdin

#include "machine.h"
#include "rtos.h"
#include "dsp.h"

#ifdef __APPLE__
#include <mach/mach.h>	// OT_SELFPROF's sampler (Mach thread state)
#endif
#include <pthread.h>
#include <thread>
#include <atomic>
#include <unordered_map>
#include <dlfcn.h>
#include "wav.h"
#include <chrono>
#include <sstream>
#include <fcntl.h>
#include <unistd.h>
#include <sys/wait.h>
#include <sys/mman.h>
#include <fcntl.h>
#include <map>
#include <fstream>
#ifdef __APPLE__
#include <mach/mach.h>
#include <mach/mach_vm.h>
#endif

namespace
{
	std::vector<uint8_t> readFile(const std::string& _path)
	{
		std::ifstream f(_path, std::ios::binary);
		if(!f)
			return {};
		return std::vector<uint8_t>(std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>());
	}

	// -- --interactive: the machine as a server on stdin/stdout (11 Sep 2026)
	//
	// After the ordinary boot (and load, when asked) the process prints ONE
	// line `ready sample=<double> frames=<u64>` and then serves commands, one
	// per line, one reply line per command, flushed:
	//
	//   run <ms>          -> ok sample=<double> frames=<u64> stop=<word>
	//   key <row> <mask>  -> ok            two bytes into UART A's receive queue
	//   knob <row> <delta>-> ok            row, then delta & 0xff (signed detent delta)
	//   midi <hex>...     -> ok            bytes into UART0's receive FIFO (MIDI IN), as --live's `midi`
	//   tx                -> tx <hex>      UART A's transmit bytes since the last tx
	//   peek <addr> <len> -> peek <hex>    len <= 4096; unmapped -> err
	//   poke <addr> <hex> -> ok
	//   call <addr> [<arg>...] -> ok d0=<hex>   a firmware routine run as main (--call's callAsMain)
	//   frame on|off      -> ok            Rtos::setFrame
	//   status            -> status sample= ms= frames= frame=on|off idle= wall=
	//   quit              -> ok            then exit 0
	//
	// The card (O19, 13 Sep 2026; needs --card, else `err no card`):
	//
	//   card status       -> card ok rw=0|1 path=<file> written=<sectors the firmware wrote>
	//                             through=<sectors pwrite()n to the file> errors=<short writes>
	//   card flush        -> card ok rw=0|1 through=<n> errors=<n>   fsync of the image file
	//                             (a no-op without --card-rw: `rw=0`). With --card-rw every
	//                             committed sector is already in the file before its WRITE
	//                             completes; the flush is for a client that wants it on disk
	//                             now. `quit`, EOF and the destructor fsync as well.
	//
	// Instruments over the pipe (12 Sep 2026, the trig-LED investigation:
	// KEYMAP.md "the trigs-fired note"), the batch's --watch-pc / --watch-mem
	// with the report on demand instead of at exit:
	//
	//   watch <addr>[,<addr>...] -> ok   Machine::watchPc (replaces the list; `watch off` clears it)
	//   hits              -> hits n=<count> <rec> ... one record per PC hit since the last `hits`:
	//                        <instr>:<pc>:<d0>:<d1>:<a0>:<a1>:<sp>:<stack0>:<stack1>:<stack2>:<stack3>:<stack4>:<d2>..<d7>:<a2>..<a6>
	//                        (hex, no 0x; stack0 is the return address at a routine's entry, stack1.. its arguments)
	//   watchmem <addr> <len> -> ok      Rtos::watchMem (adds a range; nothing removes one)
	//   writes            -> writes n=<count> <rec> ... one per watched write since the last `writes`:
	//                        <sample>:<pc>:<addr>:<val>:<size>:<tcb>
	//   dsp watch         -> dsp n=<k> <pc>:<val>:<executed>:<r0>:<r4>:<r6>:<area> ...   (O21) the last 16 writers of
	//                        the --dsp-watch word; `dsp pcwatch` -> dsp n=<k> <executed>:<a1>:<a0>:<b1>:<b0>:<x0>:<x1>:
	//                        <y0>:<y1>:<r0>:<r4>:<r6>:<n4>:<sp>:<r2>:<m2>:<r1>:<n1>:<r7> ... the last 24 arrivals at
	//                        the --dsp-pcwatch PC; `dsp peek <core> <X|Y|P> <addr> <len>` -> dsp <word> ... (hex,
	//                        addr with 0x, len <= 4096). Lockstep only (`err` under --dsp-rt: the JIT is not observed).
	//                        ⚠️ A watched address is folded to its cached alias (0x8xxxxxxx) before the compare, so a
	//                        `watchmem` on an SDRAM range must be given as 0x8xxxxxxx, not 0x4xxxxxxx (O21).
	//
	// The hit log is the machine's (capped at 2M records, as the batch); a
	// watched PC costs one compare per instruction, `watch off` when done.
	//
	// Audio over the pipe (12 Sep 2026; needs --dsp, else `err`). Core 0's
	// ESAI TX0 frames, by de-rotated RING WORD (dsp.cpp's sink): words 2/3
	// are the main L/R pair, 4/5 the second pair 3.1 dB lower, 0/1/6/7 zero
	// (measured on the batch's run3_core0.wav, out/_agents/audio). Under
	// --interactive the batch's --audio-out never writes (the loop returns
	// before the reports), and the gain table 0x80003c60 stayed zero because
	// --main-level was posted only inside --sequencer -- so every voice was
	// silent (O9b's trap). Now --main-level defaults to 64 here (main()).
	//
	//   audio start [main|cue|all|tracks] -> ok   DspPair::setAudioStream: main = words 2/3 as L,R (the default),
	//                                      cue = 4/5, all = the eight words per frame; restarts empty if on.
	//                                      O23 (13 Sep 2026): tracks = the eight words of `all` followed by the
	//                                      eight per-track stems (T1 L, T1 R, ... T8 L, T8 R: each track's term of
	//                                      the main mix, dsp.h THE STEM TAP) -- 24 words a frame
	//   audio read [<maxframes>]   -> audio <frames> <hex>   everything captured since the previous read
	//                                      (at most <maxframes>): little-endian signed 16-bit interleaved
	//                                      PCM, one L,R (or eight / 24 words) per frame, the 24-bit words >> 8;
	//                                      those frames are released. Never blocks: it answers what is there.
	//   audio status               -> audio status on=0|1 mode=off|main|cue|all|tracks captured=<frames since start>
	//                                      pending=<frames unread> rate=44100 dropped=<frames overwritten> cap=<ring frames>
	//                                      [taps=<stem taps>]  (the last field in the tracks mode only)
	//   audio stop                 -> ok   frees the ring
	//
	// The ring holds the last DspPair::g_streamCapFrames (60 s); `run`
	// without a read past that overwrites the oldest and counts them in
	// `dropped`. A 25 ms `run` is ~1100 frames = 4.4 KB = 8.8 KB of hex.
	//
	// Real-time pacing (O15f, 12 Sep 2026; both opt-in, the old commands
	// byte-for-byte as before -- the oracle drives fixed `run`s):
	//
	//   pace on [rate]    -> ok   FREE-RUNNING: while no command line is pending on
	//                             stdin the child advances emulated time in 10 ms
	//                             slices (`run 10`) so that it tracks its own wall
	//                             clock x rate (1.0 = hardware rate): a slice ahead
	//                             -> it sleeps INSIDE poll() on stdin (a command
	//                             wakes it at once), behind -> flat out, more than
	//                             250 ms behind -> it re-anchors (counted). A pending
	//                             line is served between slices, one reply per
	//                             command, exactly as unpaced; a `run` meanwhile
	//                             advances on top of the pacer (the pacer then
	//                             waits for the wall clock). A fault/illegal stop
	//                             ends the free run (`pacestatus stop=` says so).
	//   pace off          -> ok
	//   pacestatus        -> pacestatus on=0|1 rate=<r> ratio=<r> lag=<ms> slices=<n> reanchors=<n>
	//                             slept=<s> busy=<s> stop=<word> ms=<emulated ms>
	//                             ratio = emulated ms per wall s over the last >= 1 s
	//                             window / 1000 (0 until a window closed); lag = how far
	//                             emulated time is behind its wall target now (0 when
	//                             ahead); slept = wall s inside poll(); busy = wall s
	//                             inside slices; stop = the last slice's Stop word.
	//   run <ms> wall <seconds> -> ok sample= frames= stop=wall|time|...
	//                             the plain run, ALSO ended when the wall budget is
	//                             spent: the deadline is asked at every burst end
	//                             (Rtos::Changes::OnEvent), at most 4096 instructions
	//                             apart (Machine::instructions()); where the run ends
	//                             moves no firmware event (timers, frames and the
	//                             panel UART advance by sample count). `stop=wall`
	//                             when the budget ended it. A script that needs
	//                             `run` to advance exactly <ms> must not pass `wall`.
	//
	// `err <message>` for anything else -- an empty line, an unknown word,
	// the wrong number of arguments (`tx`, `status` and `quit` take none) --
	// and the loop keeps serving. Integer arguments are decimal or 0x..
	// (`08` is eight: no octal; `key 0x26 08` was `err usage` under strtoull
	// base 0 and `010` meant 8 -- fixed 11 Sep 2026); `run`'s ms is any
	// non-negative decimal (`50`, `50.0`, `1e+03` as the panel's `:g`
	// prints it); hex payloads are lowercase, no spaces. `run` is
	// the only command that costs emulated time; nothing else touches the
	// run loop, so a client is never left waiting between commands. `wall`
	// in `status` is the wall-clock seconds spent INSIDE `run` since ready
	// (pipe latency and the client's own time excluded), which is the
	// number a speed measurement wants. `stop` is the Rtos::Stop word --
	// `time` is the ordinary case; `fault`/`illegal` mean the machine is
	// stopped and every later `run` will say so again.
	//
	// This is the panel's protocol (tools/panel/panel_server.py drives route
	// A the same way: `uart64.rx.extend([row, mask])`, `run(ms=50)`), so the
	// server can drive this port instead of the Python emulator without a
	// change of contract. The batch behaviour above and below is untouched:
	// the loop starts where the batch reports would, and `quit` returns
	// before them. The one thing --interactive changes about the machine is
	// the RTC's default (`--rtc`, below): the batch keeps the DSPI loopback.
	bool parseNumber(const std::string& _s, uint64_t& _out)
	{
		// Decimal, or 0x/0X hex. A leading zero is NOT octal.
		size_t i = 0;
		uint64_t base = 10;
		if(_s.size() > 2 && _s[0] == '0' && (_s[1] == 'x' || _s[1] == 'X'))
		{
			i = 2;
			base = 16;
		}
		if(i >= _s.size())
			return false;
		uint64_t v = 0;
		for(; i < _s.size(); ++i)
		{
			const auto c = _s[i];
			uint64_t d;
			if(c >= '0' && c <= '9') d = c - '0';
			else if(base == 16 && c >= 'a' && c <= 'f') d = c - 'a' + 10;
			else if(base == 16 && c >= 'A' && c <= 'F') d = c - 'A' + 10;
			else return false;
			if(v > (UINT64_MAX - d) / base)
				return false;
			v = v * base + d;
		}
		_out = v;
		return true;
	}

	bool parseSigned(const std::string& _s, int64_t& _out)
	{
		// An optional sign, then parseNumber's decimal-or-0x.
		bool neg = false;
		size_t i = 0;
		if(!_s.empty() && (_s[0] == '-' || _s[0] == '+'))
		{
			neg = _s[0] == '-';
			i = 1;
		}
		uint64_t v = 0;
		if(!parseNumber(_s.substr(i), v) || v > (1ull << 62))
			return false;
		_out = neg ? -static_cast<int64_t>(v) : static_cast<int64_t>(v);
		return true;
	}

	bool parseHex(const std::string& _s, std::vector<uint8_t>& _out)
	{
		if(_s.empty() || _s.size() % 2)
			return false;
		_out.clear();
		for(size_t i = 0; i < _s.size(); i += 2)
		{
			unsigned v = 0;
			for(size_t k = 0; k < 2; ++k)
			{
				const auto c = static_cast<unsigned char>(_s[i + k]);
				v <<= 4;
				if(c >= '0' && c <= '9') v |= c - '0';
				else if(c >= 'a' && c <= 'f') v |= c - 'a' + 10;
				else if(c >= 'A' && c <= 'F') v |= c - 'A' + 10;
				else return false;
			}
			_out.push_back(static_cast<uint8_t>(v));
		}
		return true;
	}

	std::vector<std::string> splitWords(const std::string& _line)
	{
		std::vector<std::string> words;
		std::string cur;
		for(const char c : _line)
		{
			if(c == ' ' || c == '\t' || c == '\r')
			{
				if(!cur.empty()) { words.push_back(cur); cur.clear(); }
			}
			else
				cur += c;
		}
		if(!cur.empty())
			words.push_back(cur);
		return words;
	}

	const char* stopWord(const ot::Rtos::Stop _s)
	{
		switch(_s)
		{
		case ot::Rtos::Stop::Gate:    return "gate";
		case ot::Rtos::Stop::Time:    return "time";
		case ot::Rtos::Stop::Fault:   return "fault";
		case ot::Rtos::Stop::Illegal: return "illegal";
		}
		return "?";
	}

	// O17 diagnostic: OT_SELFPROF=<hz> -- a sampler thread suspends the main
	// thread <hz> times a second, reads its program counter (Mach thread
	// state) and, at exit, prints the busiest addresses on stderr with the
	// image's load address (symbolize with `atos -o <binary> -l <load>`). The
	// macOS `sample` tool never returned on this process (12 Sep 2026).
#ifdef __APPLE__
	struct SelfProfiler
	{
		std::thread thread;
		std::atomic<bool> stop{false};
		mach_port_t target = MACH_PORT_NULL;
		std::unordered_map<uint64_t, uint32_t> hist;
		uint64_t samples = 0;
		void start(const double _hz)
		{
			target = pthread_mach_thread_np(pthread_self());
			thread = std::thread([this, _hz]
			{
				const auto period = std::chrono::duration<double>(1.0 / _hz);
				while(!stop.load(std::memory_order_relaxed))
				{
					std::this_thread::sleep_for(period);
					if(thread_suspend(target) != KERN_SUCCESS)
						continue;
#if defined(__aarch64__)
					arm_thread_state64_t st;
					mach_msg_type_number_t n = ARM_THREAD_STATE64_COUNT;
					if(thread_get_state(target, ARM_THREAD_STATE64, reinterpret_cast<thread_state_t>(&st), &n) == KERN_SUCCESS)
					{
						const uint64_t pc = arm_thread_state64_get_pc(st);
						++hist[pc & ~0x3ull];
						++samples;
					}
#endif
					thread_resume(target);
				}
			});
		}
		void finish()
		{
			if(!thread.joinable())
				return;
			stop.store(true);
			thread.join();
			std::vector<std::pair<uint32_t, uint64_t>> top;
			for(const auto& [pc, n] : hist)
				top.emplace_back(n, pc);
			std::sort(top.begin(), top.end(), [](const auto& a, const auto& b) { return a.first > b.first; });
			Dl_info info{};
			dladdr(reinterpret_cast<void*>(&serveInteractiveMarker), &info);
			std::fprintf(stderr, "selfprof: %llu samples, image %s at %p\n", static_cast<unsigned long long>(samples), info.dli_fname ? info.dli_fname : "?", info.dli_fbase);
			for(size_t i = 0; i < top.size() && i < 60; ++i)
			{
				Dl_info fi{};
				dladdr(reinterpret_cast<void*>(top[i].second), &fi);
				std::fprintf(stderr, "selfprof: %6u %5.1f%% 0x%llx %s+%llu\n", top[i].first, 100.0 * top[i].first / static_cast<double>(samples), static_cast<unsigned long long>(top[i].second),
					fi.dli_sname ? fi.dli_sname : "?", fi.dli_saddr ? static_cast<unsigned long long>(top[i].second - reinterpret_cast<uint64_t>(fi.dli_saddr)) : 0ull);
			}
		}
		static void serveInteractiveMarker() {}
	};
#else
	// Elsewhere OT_SELFPROF has no sampler: it says so and the run is unchanged.
	struct SelfProfiler
	{
		void start(double) { std::fprintf(stderr, "selfprof: OT_SELFPROF samples Mach thread state -- macOS only, ignored\n"); }
		void finish() {}
	};
#endif

	// _afterRun: called after every `run` (main passes the --lcd flush, so the
	// plane file holds the screen as the run left it)
	int serveInteractive(ot::Machine& _m, ot::Rtos& _rtos, ot::DspPair* _dsp, ot::AtaCard* _card, const std::function<void()>& _afterRun = {})
	{
		SelfProfiler prof;
		if(const char* e = std::getenv("OT_SELFPROF"); e && std::atof(e) > 0.0)
			prof.start(std::atof(e));
		struct ProfEnd { SelfProfiler& p; ~ProfEnd() { p.finish(); } } profEnd{prof};
		// EOF on stdin ends the loop only when the loop reads it; a long `run`
		// or a stuck core never does. So a dead parent (we are re-parented)
		// ends the process from here, whatever the main thread is doing.
		// Every card sector is already pwrite()n (--card-rw), so _exit loses nothing.
		if(const pid_t parent = ::getppid(); parent > 1)
			std::thread([parent] {
				while(::getppid() == parent)
					std::this_thread::sleep_for(std::chrono::seconds(1));
				std::fprintf(stderr, "ot_emu: parent %d is gone: exiting\n", static_cast<int>(parent));
				::_exit(3);
			}).detach();
#ifdef __APPLE__
		// O17: the ColdFire's thread joins the DSP workers' scheduling band.
		// The workers run at QOS_CLASS_USER_INITIATED (the vendored
		// ThreadPriority::High -- Apple silicon's performance cores); the main
		// thread at the default class was left to an efficiency core beside
		// them and ran its own emulation at half speed (measured 12 Sep 2026:
		// the same instruction count as lockstep's, twice the wall).
		if(_dsp && _dsp->rt())
			pthread_set_qos_class_self_np(QOS_CLASS_USER_INITIATED, 0);
#endif
		// The first `tx` answers everything since the boot: the panel's
		// whole screen and LED state is in that stream (the boot's full draw,
		// then diffs), and a decoder fed from byte 0 has all of it.
		size_t txCursor = 0;
		size_t hitCursor = 0, writeCursor = 0;	// `hits` / `writes` report since the previous call
		double wallInRun = 0.0;
		const auto reply = [](const std::string& _s)
		{
			std::fputs(_s.c_str(), stdout);
			std::fputc('\n', stdout);
			std::fflush(stdout);
		};
		char buf[160];
		std::snprintf(buf, sizeof buf, "ready sample=%.3f frames=%llu", _rtos.sample(),
			static_cast<unsigned long long>(_rtos.frameCount()));
		reply(buf);

		// -- O15f: the pacer. Off unless `pace on`; nothing below runs the
		// machine while it is off, so an unpaced session is the old loop.
		// Emulated time is made to track wall time x rate from an anchor
		// (wall, ms) taken at `pace on` and moved only by a re-anchor: with
		// the lead (emulated - target) at a slice or more the child sleeps
		// the excess, capped at one slice, inside poll() on stdin; below
		// that it runs one 10 ms slice; more than PACE_MAX_LAG_MS behind (a
		// core slower than real time, a long command) it re-anchors so the
		// lag does not accumulate into a catch-up burst later. Idle, a
		// slice is a few idle skips (microseconds), so the loop is nearly
		// all sleep; playing, a slice costs what the core costs and the
		// lead never builds, so it is flat out until the core is >= 1.0x.
		constexpr double PACE_SLICE_MS = 10.0, PACE_MAX_LAG_MS = 250.0;
		bool paceOn = false;
		double paceRate = 1.0;
		std::chrono::steady_clock::time_point paceAnchorWall{}, paceWinWall{};
		double paceAnchorMs = 0.0, paceWinMs = 0.0, paceRatio = 0.0, paceSleptS = 0.0, paceBusyS = 0.0;
		uint64_t paceSlices = 0, paceReanchors = 0;
		ot::Rtos::Stop paceStop = ot::Rtos::Stop::Time;
		const auto stdinPending = []() -> bool
		{
			// A line already in a buffer (iostream's, or stdio's: cin is
			// synced with stdio, whose FILE may hold bytes poll() cannot see)
			// or bytes on the pipe.
			if(std::cin.rdbuf()->in_avail() > 0)
				return true;
#ifdef __APPLE__
			if(stdin->_r > 0)
				return true;
#endif
			pollfd pfd{0, POLLIN, 0};
			return ::poll(&pfd, 1, 0) > 0;
		};
		const auto paceWindow = [&](const std::chrono::steady_clock::time_point _now)
		{
			// The ratio: emulated ms per wall s over the last closed window
			// of at least a second (commands served inside it included).
			const double sinceS = std::chrono::duration<double>(_now - paceWinWall).count();
			if(sinceS >= 1.0)
			{
				paceRatio = (_rtos.ms() - paceWinMs) / (sinceS * 1000.0);
				paceWinWall = _now;
				paceWinMs = _rtos.ms();
			}
		};
		const auto paceTargetMs = [&](const std::chrono::steady_clock::time_point _now) -> double
		{
			return paceAnchorMs + std::chrono::duration<double, std::milli>(_now - paceAnchorWall).count() * paceRate;
		};
		const auto paceStep = [&]() -> bool	// false: the machine stopped (fault/illegal), the free run ends
		{
			const auto now = std::chrono::steady_clock::now();
			const double lead = _rtos.ms() - paceTargetMs(now);
			if(lead >= PACE_SLICE_MS)
			{
				const double s = std::min(lead - PACE_SLICE_MS + 1.0, PACE_SLICE_MS) / 1000.0 / paceRate;
				// Inside poll(): a command line on stdin ends the sleep at
				// once (a sleep_for here made every command wait up to a
				// slice: 13.7 ms median key round trip vs 0.09, measured on
				// the prototype, out/_agents/speed-pacing).
				pollfd pfd{0, POLLIN, 0};
				::poll(&pfd, 1, std::max(1, static_cast<int>(s * 1000.0 + 0.5)));
				const auto t1 = std::chrono::steady_clock::now();
				paceSleptS += std::chrono::duration<double>(t1 - now).count();
				paceWindow(t1);
				return true;
			}
			if(lead < -PACE_MAX_LAG_MS)
			{
				paceAnchorWall = now;
				paceAnchorMs = _rtos.ms();
				++paceReanchors;
			}
			paceStop = _rtos.run(PACE_SLICE_MS, false);
			const auto t1 = std::chrono::steady_clock::now();
			const double w = std::chrono::duration<double>(t1 - now).count();
			paceBusyS += w;
			wallInRun += w;
			++paceSlices;
			paceWindow(t1);
			return paceStop == ot::Rtos::Stop::Time || paceStop == ot::Rtos::Stop::Gate;
		};
		bool served = false;		// the previous line was a command: the client may be mid-round
		const auto nextLine = [&](std::string& _line) -> bool
		{
			if(paceOn && served)
			{
				// A client sends its commands in rounds (the panel's tx, audio
				// read, pacestatus: ~100 us apart), and a slice started in
				// that gap makes every command of the round wait a slice --
				// four slices (231 ms) per page click while playing with the
				// cores, measured 12 Sep 2026. One millisecond of poll() after
				// a reply lets the round through; at 1.0x it comes out of the
				// sleep, flat out it is < 1 % (a round per 200 ms).
				served = false;
				pollfd pfd{0, POLLIN, 0};
				::poll(&pfd, 1, 1);
			}
			while(paceOn && !stdinPending())
			{
				if(!paceStep())
				{
					paceOn = false;		// the machine stopped: the next `run` answers as it always did
					break;
				}
			}
			return static_cast<bool>(std::getline(std::cin, _line));
		};

		std::string line;
		while(nextLine(line))
		{
			served = true;
			const auto w = splitWords(line);
			if(w.empty())
			{
				reply("err empty command");
				continue;
			}
			const auto& cmd = w[0];
			if(cmd == "pace")
			{
				if(w.size() == 2 && w[1] == "off")
				{
					paceOn = false;
					reply("ok");
					continue;
				}
				double rate = 1.0;
				char* end = nullptr;
				const bool ok = w.size() >= 2 && w[1] == "on" && w.size() <= 3
					&& (w.size() == 2 || (rate = std::strtod(w[2].c_str(), &end), end && !*end && rate > 0.0 && rate <= 1000.0));
				if(!ok)
				{
					reply("err usage: pace on [rate] | pace off");
					continue;
				}
				paceOn = true;
				paceRate = rate;
				paceAnchorWall = paceWinWall = std::chrono::steady_clock::now();
				paceAnchorMs = paceWinMs = _rtos.ms();
				paceRatio = 0.0;
				paceStop = ot::Rtos::Stop::Time;
				reply("ok");
				continue;
			}
			if(cmd == "rtstatus")
			{
				// O17: the real-time mode's counters -- MIPS per core (the
				// counter's rate; xmips = executed, without the fast-forward),
				// worker busy fraction and CPU seconds, core 0's ESAI frames,
				// the due count and each core's lag behind it, posts / wakes /
				// waits, edges raised / applied / inside pulls with their
				// lateness, skew waits, fast-forwarded instructions, read-back
				// words not in time, dropped host words, faults, the knobs.
				// `err rtstatus needs --dsp-rt` otherwise.
				if(w.size() != 1)
				{
					reply("err usage: rtstatus");
					continue;
				}
				if(!_dsp || !_dsp->rt())
				{
					reply("err rtstatus needs --dsp-rt");
					continue;
				}
				reply(_dsp->rtStatus() + " | cfinstr=" + std::to_string(_m.instructions()) + " ms=" + std::to_string(_rtos.ms()));
				continue;
			}
			if(cmd == "cfstatus")
			{
				// O17: the ColdFire's own instruction count and the emulated clock
				// (a rate meter for any mode: instructions per wall second between
				// two calls is what the ColdFire's thread itself achieves).
				if(w.size() != 1)
				{
					reply("err usage: cfstatus");
					continue;
				}
				std::snprintf(buf, sizeof buf, "cfstatus instructions=%llu ms=%.3f pc=%08x", static_cast<unsigned long long>(_m.instructions()), _rtos.ms(), _m.pc());
				reply(buf);
				continue;
			}
			if(cmd == "edmastatus")
			{
				// O17b diagnostic: the eDMA's booked completions (channel@sample, gated ones included), its IRQ lines,
				// the gated-wait count, and INTC0's mask on the frame source and the eDMA channels
				if(w.size() != 1)
				{
					reply("err usage: edmastatus");
					continue;
				}
				std::string out = "edmastatus outstanding=" + std::to_string(_rtos.edma().outstanding()) + " gatedwaits=" + std::to_string(_rtos.edma().gatedWaits()) + " irq=";
				for(uint32_t ch = 0; ch < 16; ++ch)
					out += _rtos.edma().irq(ch) ? "1" : "0";
				double nextDue = 0.0;
				out += " nextdue=" + (_rtos.edma().nextDue(nextDue) ? std::to_string(nextDue) : std::string("none"));
				out += " src1masked=" + std::to_string(_rtos.intc0().masked(1) ? 1 : 0) + " src8masked=" + std::to_string(_rtos.intc0().masked(8) ? 1 : 0)
					+ " src1asserting=" + std::to_string(_rtos.intc0().assertedSource(1) ? 1 : 0) + " src8asserting=" + std::to_string(_rtos.intc0().assertedSource(8) ? 1 : 0)
					+ " framepending=" + std::to_string(_rtos.framePending() ? 1 : 0) + " sample=" + std::to_string(_rtos.sample());
				reply(out);
				continue;
			}
			if(cmd == "pacestatus")
			{
				if(w.size() != 1)
				{
					reply("err usage: pacestatus");
					continue;
				}
				const auto now = std::chrono::steady_clock::now();
				const double lag = paceOn ? std::max(0.0, paceTargetMs(now) - _rtos.ms()) : 0.0;
				std::snprintf(buf, sizeof buf, "pacestatus on=%d rate=%.3f ratio=%.3f lag=%.1f slices=%llu reanchors=%llu slept=%.3f busy=%.3f stop=%s ms=%.3f",
					paceOn ? 1 : 0, paceRate, paceRatio, lag, static_cast<unsigned long long>(paceSlices),
					static_cast<unsigned long long>(paceReanchors), paceSleptS, paceBusyS, stopWord(paceStop), _rtos.ms());
				reply(buf);
				continue;
			}
			if(cmd == "quit")
			{
				if(w.size() != 1)
				{
					reply("err usage: quit");
					continue;
				}
				if(_card)
					_card->flush();		// O19: the write-back file on disk before the exit
				reply("ok");
				return 0;
			}
			if(cmd == "card")
			{
				// O19: the card's write-back state (see the protocol above)
				if(w.size() != 2 || (w[1] != "status" && w[1] != "flush"))
				{
					reply("err usage: card status | card flush");
					continue;
				}
				if(!_card)
				{
					reply("err no card");
					continue;
				}
				if(w[1] == "flush")
				{
					const bool ok = _card->flush();
					std::snprintf(buf, sizeof buf, "card %s rw=%d through=%llu errors=%llu", ok ? "ok" : "fsync-failed",
						_card->writeBack() ? 1 : 0, static_cast<unsigned long long>(_card->writtenThrough()),
						static_cast<unsigned long long>(_card->writeErrors()));
					reply(buf);
					continue;
				}
				std::string line = "card ok rw=" + std::string(_card->writeBack() ? "1" : "0")
					+ " path=" + (_card->writeBack() ? _card->writeBackPath() : std::string("-"))
					+ " written=" + std::to_string(_card->sectorsWritten())
					+ " through=" + std::to_string(_card->writtenThrough())
					+ " errors=" + std::to_string(_card->writeErrors());
				reply(line);
				continue;
			}
			if(cmd == "run")
			{
				double ms = 0.0, wallBudget = 0.0;
				char* end = nullptr;
				const bool plain = w.size() == 2;
				bool ok = plain || (w.size() == 4 && w[2] == "wall");
				ok = ok && !((ms = std::strtod(w[1].c_str(), &end), !end || *end) || !(ms >= 0.0) || ms > 1e9);
				ok = ok && (plain || !((wallBudget = std::strtod(w[3].c_str(), &end), !end || *end) || !(wallBudget > 0.0) || wallBudget > 1e6));
				if(!ok)
				{
					// the old reply for every old input; the new text only when the wall form was attempted
					reply(w.size() == 4 && w[2] == "wall" ? "err usage: run <ms> [wall <seconds>]" : "err usage: run <ms>");
					continue;
				}
				const auto t0 = std::chrono::steady_clock::now();
				ot::Rtos::Stop st;
				bool wallHit = false;
				if(plain)
					st = _rtos.run(ms, false);		// the old path, untouched (the oracle's runs)
				else
				{
					// O15f: the deadline is a condition on nothing the machine
					// does, so it is asked where the loop asks any event
					// condition -- at every burst end and exact step -- and
					// the clock is read once per 4096 instructions (a
					// steady_clock read per burst would cost ~5 % on bursts
					// that average ~70 instructions). Where the run ends
					// moves no firmware event.
					const auto deadline = t0 + std::chrono::duration_cast<std::chrono::steady_clock::duration>(std::chrono::duration<double>(wallBudget));
					uint64_t next = _m.instructions() + 4096;
					const std::function<bool()> stop = [&]() -> bool
					{
						const auto n = _m.instructions();
						if(n < next)
							return false;
						next = n + 4096;
						if(std::chrono::steady_clock::now() < deadline)
							return false;
						wallHit = true;
						return true;
					};
					st = _rtos.runUntil(ms, stop, ot::Rtos::Changes::OnEvent);
				}
				wallInRun += std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
				if(_afterRun)
					_afterRun();
				std::snprintf(buf, sizeof buf, "ok sample=%.3f frames=%llu stop=%s", _rtos.sample(),
					static_cast<unsigned long long>(_rtos.frameCount()), wallHit ? "wall" : stopWord(st));
				reply(buf);
				continue;
			}
			if(cmd == "key")
			{
				uint64_t row = 0, mask = 0;
				if(w.size() != 3 || !parseNumber(w[1], row) || !parseNumber(w[2], mask) || row > 0xff || mask > 0xff)
				{
					reply("err usage: key <row> <mask> (0..255)");
					continue;
				}
				_rtos.uartA().rxPush(static_cast<uint8_t>(row));
				_rtos.uartA().rxPush(static_cast<uint8_t>(mask));
				reply("ok");
				continue;
			}
			if(cmd == "knob")
			{
				uint64_t row = 0;
				int64_t delta = 0;
				if(w.size() != 3 || !parseNumber(w[1], row) || !parseSigned(w[2], delta) || row > 0xff || delta < -128 || delta > 255)
				{
					reply("err usage: knob <row> <delta> (-128..127)");
					continue;
				}
				_rtos.uartA().rxPush(static_cast<uint8_t>(row));
				_rtos.uartA().rxPush(static_cast<uint8_t>(delta & 0xff));
				reply("ok");
				continue;
			}
			if(cmd == "midi")
			{
				// MIDI bytes into UART0's receive FIFO, as --midi and --live's
				// `midi` line deliver them: `midi b0 44 4d` (hex bytes)
				std::vector<uint8_t> bytes;
				bool bad = w.size() < 2;
				for(size_t i = 1; i < w.size() && !bad; ++i)
				{
					char* end = nullptr;
					const unsigned long v = std::strtoul(w[i].c_str(), &end, 16);
					bad = *end != 0 || v > 0xff;
					bytes.push_back(static_cast<uint8_t>(v));
				}
				if(bad)
				{
					reply("err usage: midi <hex byte>...");
					continue;
				}
				_rtos.midiIn(bytes);
				reply("ok");
				continue;
			}
			if(cmd == "tx")
			{
				if(w.size() != 1)
				{
					reply("err usage: tx");
					continue;
				}
				const auto& tx = _rtos.serialTxA();
				std::string out = "tx ";
				out.reserve(3 + 2 * (tx.size() - txCursor));
				static const char* const hex = "0123456789abcdef";
				for(size_t i = txCursor; i < tx.size(); ++i)
				{
					out += hex[tx[i] >> 4];
					out += hex[tx[i] & 15];
				}
				txCursor = tx.size();
				reply(out);
				continue;
			}
			if(cmd == "peek")
			{
				uint64_t addr = 0, len = 0;
				if(w.size() != 3 || !parseNumber(w[1], addr) || !parseNumber(w[2], len) || addr > 0xffffffffull || len < 1 || len > 4096 || addr + len > 0x100000000ull)
				{
					reply("err usage: peek <addr> <len> (1..4096)");
					continue;
				}
				if(!_m.mapped(static_cast<uint32_t>(addr), static_cast<uint32_t>(len)))
				{
					std::snprintf(buf, sizeof buf, "err unmapped %#llx+%llu", static_cast<unsigned long long>(addr), static_cast<unsigned long long>(len));
					reply(buf);
					continue;
				}
				std::string out = "peek ";
				static const char* const hex = "0123456789abcdef";
				for(uint64_t i = 0; i < len; ++i)
				{
					const auto b = _m.read8(static_cast<uint32_t>(addr + i));
					out += hex[b >> 4];
					out += hex[b & 15];
				}
				reply(out);
				continue;
			}
			if(cmd == "poke")
			{
				uint64_t addr = 0;
				std::vector<uint8_t> bytes;
				if(w.size() != 3 || !parseNumber(w[1], addr) || addr > 0xffffffffull || !parseHex(w[2], bytes) || bytes.size() > 4096 || addr + bytes.size() > 0x100000000ull)
				{
					reply("err usage: poke <addr> <hex> (1..4096 bytes, even number of hex digits)");
					continue;
				}
				if(!_m.mapped(static_cast<uint32_t>(addr), static_cast<uint32_t>(bytes.size())))
				{
					std::snprintf(buf, sizeof buf, "err unmapped %#llx+%zu", static_cast<unsigned long long>(addr), bytes.size());
					reply(buf);
					continue;
				}
				for(size_t i = 0; i < bytes.size(); ++i)
					_m.write8(static_cast<uint32_t>(addr + i), bytes[i]);
				reply("ok");
				continue;
			}
			if(cmd == "call")
			{
				// `call <addr> [<arg>...]` -> ok d0=<hex> | err <why>: a firmware
				// routine run as main (Rtos::callAsMain, --call's), for a routine
				// that cannot genuinely block. modules/remix-switch's osw_reupload
				// (verify_remix_switch: park the DSP, then the stock upload).
				uint64_t addr = 0;
				std::vector<uint32_t> args;
				bool okArgs = w.size() >= 2 && parseNumber(w[1], addr) && addr <= 0xffffffffull;
				for(size_t i = 2; okArgs && i < w.size(); ++i)
				{
					uint64_t v = 0;
					okArgs = parseNumber(w[i], v) && v <= 0xffffffffull;
					args.push_back(static_cast<uint32_t>(v));
				}
				if(!okArgs)
				{
					reply("err usage: call <addr> [<arg>...]");
					continue;
				}
				uint32_t d0 = 0;
				if(_rtos.callAsMain(static_cast<uint32_t>(addr), args, d0, 400000000))
					std::snprintf(buf, sizeof buf, "ok d0=%#x", d0);
				else
					std::snprintf(buf, sizeof buf, "err did not return: %s", _rtos.why().c_str());
				reply(buf);
				continue;
			}
			if(cmd == "frame")
			{
				if(w.size() != 2 || (w[1] != "on" && w[1] != "off"))
				{
					reply("err usage: frame on|off");
					continue;
				}
				_rtos.setFrame(w[1] == "on");
				reply("ok");
				continue;
			}
			if(cmd == "status")
			{
				if(w.size() != 1)
				{
					reply("err usage: status");
					continue;
				}
				std::snprintf(buf, sizeof buf, "status sample=%.3f ms=%.3f frames=%llu frame=%s idle=%llu wall=%.3f",
					_rtos.sample(), _rtos.ms(), static_cast<unsigned long long>(_rtos.frameCount()),
					_rtos.frameOn() ? "on" : "off", static_cast<unsigned long long>(_rtos.idleSkips()), wallInRun);
				reply(buf);
				continue;
			}
			if(cmd == "watch")
			{
				std::vector<uint32_t> addrs;
				bool ok = w.size() == 2;
				if(ok && w[1] != "off")
				{
					size_t q = 0;
					while(ok && q <= w[1].size())
					{
						auto e = w[1].find(',', q);
						if(e == std::string::npos) e = w[1].size();
						uint64_t v = 0;
						ok = parseNumber(w[1].substr(q, e - q), v) && v <= 0xffffffffull;
						addrs.push_back(static_cast<uint32_t>(v));
						q = e + 1;
					}
				}
				if(!ok)
				{
					reply("err usage: watch <addr>[,<addr>...] | watch off");
					continue;
				}
				_m.watchPc(std::move(addrs));
				reply("ok");
				continue;
			}
			if(cmd == "hits")
			{
				if(w.size() != 1)
				{
					reply("err usage: hits");
					continue;
				}
				const auto& hs = _m.pcHits();
				std::string out = "hits n=" + std::to_string(hs.size() - hitCursor);
				// The record is 23 fields: at most 1 + 16 + 22 * 9 = 215 bytes
				// when every register is 8 hex digits (a 64-bit instruction
				// count 16), which the shared 160-byte `buf` cut short --
				// silently, snprintf truncates -- so the record gets its own.
				char rec[256];
				for(size_t i = hitCursor; i < hs.size(); ++i)
				{
					const auto& h = hs[i];
					std::snprintf(rec, sizeof rec, " %llx:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x",
						static_cast<unsigned long long>(h.instruction), h.pc, h.d0, h.d1, h.a0, h.a1, h.sp,
						h.stack[0], h.stack[1], h.stack[2], h.stack[3], h.stack[4],
						h.d[2], h.d[3], h.d[4], h.d[5], h.d[6], h.d[7], h.a[2], h.a[3], h.a[4], h.a[5], h.a[6]);
					out += rec;
				}
				hitCursor = hs.size();
				reply(out);
				continue;
			}
			if(cmd == "watchmem")
			{
				uint64_t addr = 0, len = 0;
				if(w.size() != 3 || !parseNumber(w[1], addr) || !parseNumber(w[2], len) || addr > 0xffffffffull || len < 1 || addr + len > 0x100000000ull)
				{
					reply("err usage: watchmem <addr> <len>");
					continue;
				}
				_rtos.watchMem(static_cast<uint32_t>(addr), static_cast<uint32_t>(len));
				reply("ok");
				continue;
			}
			if(cmd == "writes")
			{
				if(w.size() != 1)
				{
					reply("err usage: writes");
					continue;
				}
				const auto& ws = _rtos.memWrites();
				std::string out = "writes n=" + std::to_string(ws.size() - writeCursor);
				for(size_t i = writeCursor; i < ws.size(); ++i)
				{
					const auto& r = ws[i];
					std::snprintf(buf, sizeof buf, " %.1f:%x:%x:%x:%u:%x", r.sample, r.pc, r.addr, r.val, r.size, r.tcb);
					out += buf;
				}
				writeCursor = ws.size();
				reply(out);
				continue;
			}
			if(cmd == "dsp")
			{
				// O21 (13 Sep 2026): the lockstep interpreter's per-instruction
				// instruments (--dsp-watch, --dsp-pcwatch) and a DSP memory peek,
				// readable over the pipe. The batch prints them at the end of the
				// run; the interactive loop returns before that report, and the
				// effects rig plays through the panel's path (PLAY), where the
				// batch's --sequencer start leaves the playing track silent -- so the
				// chorus/delay word traces of O21 could only be taken here. One line
				// each, the records ':'-separated like `hits`/`writes`:
				//   dsp watch    -> dsp n=<k> <pc>:<val>:<executed>:<r0>:<r4>:<r6>:<area> ...
				//   dsp pcwatch  -> dsp n=<k> <executed>:<a1>:<a0>:<b1>:<b0>:<x0>:<x1>:<y0>:<y1>:<r0>:<r4>:<r6>:<n4>:<sp>:<r2>:<m2>:<r1>:<n1>:<r7> ...
				//   dsp peek <core> <X|Y|P> <addr> <len>  -> dsp <word> ... (hex, at most 4096)
				// Lockstep only: under --dsp-rt the cores run on their own threads
				// and the instruments do not observe the JIT (O17).
				if(!_dsp)
				{
					reply("err dsp needs --dsp");
					continue;
				}
				if(_dsp->realtime())
				{
					reply("err dsp instruments are the lockstep interpreter's (not under --dsp-rt)");
					continue;
				}
				const auto sub = w.size() > 1 ? w[1] : std::string();
				char rec[256];
				if(sub == "watch" && w.size() == 2)
				{
					const auto& hs = _dsp->writeWatchHits();
					std::string out = "dsp n=" + std::to_string(hs.size());
					for(const auto& h : hs)
					{
						std::snprintf(rec, sizeof rec, " %x:%x:%llu:%x:%x:%x:%u", h.pc, h.val,
							static_cast<unsigned long long>(h.executed), h.r0, h.r4, h.r6, h.area);
						out += rec;
					}
					reply(out);
					continue;
				}
				if(sub == "pcwatch" && w.size() == 2)
				{
					const auto& hs = _dsp->pcWatchHits();
					std::string out = "dsp n=" + std::to_string(hs.size());
					for(const auto& h : hs)
					{
						std::snprintf(rec, sizeof rec, " %llu:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x:%x",
							static_cast<unsigned long long>(h.executed), h.a1, h.a0, h.b1, h.b0, h.x0, h.x1, h.y0, h.y1,
							h.r0, h.r4, h.r6, h.n4, h.sp, h.r2, h.m2, h.r1, h.n1, h.r7);
						out += rec;
					}
					reply(out);
					continue;
				}
				uint64_t core = 0, addr = 0, len = 0;
				if(sub == "peek" && w.size() == 6 && parseNumber(w[2], core) && core <= 1 && w[4 - 1].size() == 1
					&& (w[3] == "X" || w[3] == "Y" || w[3] == "P") && parseNumber(w[4], addr) && addr <= 0xffffff
					&& parseNumber(w[5], len) && len >= 1 && len <= 4096)
				{
					std::string out = "dsp";
					for(uint64_t k = 0; k < len; ++k)
					{
						const auto a = static_cast<uint32_t>(addr + k);
						const auto v = w[3] == "P" ? _dsp->peekP(static_cast<int>(core), a)
							: w[3] == "Y" ? _dsp->peekY(static_cast<int>(core), a) : _dsp->peekX(static_cast<int>(core), a);
						std::snprintf(rec, sizeof rec, " %06x", v);
						out += rec;
					}
					reply(out);
					continue;
				}
				reply("err usage: dsp watch | dsp pcwatch | dsp peek <core> <X|Y|P> <addr> <len>");
				continue;
			}
			if(cmd == "audio")
			{
				const auto sub = w.size() > 1 ? w[1] : std::string();
				if(!_dsp)
				{
					reply("err audio needs --dsp");
					continue;
				}
				using Mode = ot::DspPair::StreamMode;
				if(sub == "start")
				{
					const auto mode = w.size() == 2 || w[2] == "main" ? Mode::Main
						: w[2] == "cue" ? Mode::Cue : w[2] == "all" ? Mode::All : w[2] == "tracks" ? Mode::Tracks : Mode::Off;
					if(w.size() > 3 || mode == Mode::Off)
					{
						reply("err usage: audio start [main|cue|all|tracks]");
						continue;
					}
					_dsp->setAudioStream(mode);
					reply("ok");
					continue;
				}
				if(sub == "stop")
				{
					if(w.size() != 2)
					{
						reply("err usage: audio stop");
						continue;
					}
					_dsp->setAudioStream(Mode::Off);
					reply("ok");
					continue;
				}
				if(sub == "status")
				{
					if(w.size() != 2)
					{
						reply("err usage: audio status");
						continue;
					}
					const auto st = _dsp->streamStatus();
					static const char* const g_modes[] = {"off", "main", "cue", "all", "tracks"};
					std::snprintf(buf, sizeof buf, "audio status on=%d mode=%s captured=%llu pending=%llu rate=44100 dropped=%llu cap=%u",
						st.mode != Mode::Off, g_modes[static_cast<int>(st.mode)],
						static_cast<unsigned long long>(st.captured), static_cast<unsigned long long>(st.pending),
						static_cast<unsigned long long>(st.dropped), ot::DspPair::g_streamCapFrames);
					if(st.mode == Mode::Tracks)		// O23: the stem taps made (one per ring half); the older modes' line is unchanged
						std::snprintf(buf + std::strlen(buf), sizeof buf - std::strlen(buf), " taps=%llu", static_cast<unsigned long long>(_dsp->stemTaps()));
					reply(buf);
					continue;
				}
				if(sub == "read")
				{
					uint64_t maxFrames = ot::DspPair::g_streamCapFrames;
					if(w.size() > 3 || (w.size() == 3 && (!parseNumber(w[2], maxFrames) || !maxFrames)))
					{
						reply("err usage: audio read [<maxframes>]");
						continue;
					}
					if(_dsp->audioStream() == Mode::Off)
					{
						reply("err audio off (audio start first)");
						continue;
					}
					std::vector<int16_t> pcm;
					const auto n = _dsp->takeAudioStream(pcm, static_cast<size_t>(std::min<uint64_t>(maxFrames, ot::DspPair::g_streamCapFrames)));
					std::string out = "audio " + std::to_string(n) + " ";
					out.reserve(out.size() + 4 * pcm.size());
					static const char* const hex = "0123456789abcdef";
					for(const auto v : pcm)
					{
						const auto u = static_cast<uint16_t>(v);		// little-endian: low byte first
						out += hex[(u >> 4) & 15]; out += hex[u & 15];
						out += hex[u >> 12]; out += hex[(u >> 8) & 15];
					}
					reply(out);
					continue;
				}
				reply("err usage: audio start [main|cue|all|tracks] | audio read [<maxframes>] | audio status | audio stop");
				continue;
			}
			reply("err unknown command " + cmd);
		}
		return 0;		// EOF on stdin: the client went away
	}
}

// "FRAME:ADDR:ARG,..." (FRAME omitted for --call-before-play). ARG defaults to 0.
struct Call { uint64_t frame = 0; uint32_t addr = 0, arg = 0; };
static std::vector<Call> parseCalls(const std::string& _s, const bool _withFrame)
{
	std::vector<Call> out;
	size_t q = 0;
	while(q < _s.size())
	{
		auto e = _s.find(',', q); if(e == std::string::npos) e = _s.size();
		std::string one = _s.substr(q, e - q); q = e + 1;
		if(one.empty())
			continue;
		Call c;
		std::vector<std::string> f;
		size_t r = 0;
		while(r <= one.size()) { auto k = one.find(':', r); if(k == std::string::npos) k = one.size(); f.push_back(one.substr(r, k - r)); r = k + 1; }
		if(f.size() < (_withFrame ? 2u : 1u))
		{
			std::fprintf(stderr, "ot_emu: bad call spec '%s'\n", one.c_str());
			std::exit(2);
		}
		size_t n = 0;
		if(_withFrame) c.frame = std::strtoull(f[n++].c_str(), nullptr, 0);
		c.addr = static_cast<uint32_t>(std::strtoul(f[n++].c_str(), nullptr, 0));
		if(n < f.size()) c.arg = static_cast<uint32_t>(std::strtoul(f[n].c_str(), nullptr, 0));
		out.push_back(c);
	}
	return out;
}

// After a fork: the vendored DSP memory is a shm object mapped MAP_SHARED
// several times over (the bridged X/Y/P views, dsp56kBase/mmuhelper.cpp),
// so a forked child would write its parent's and its siblings' DSP memory
// (29 Sep 2026: two of three scenarios faulted a core, PC outside P). Every
// writable shared region inside `_ranges` is grouped by its backing object;
// each object is copied into a fresh shm object and every view remapped
// onto it at the same offset, so the aliases stay and nothing is shared.
static bool unshareRanges(const std::vector<std::pair<uint8_t*, size_t>>& _ranges, std::string& _why)
{
	struct View { uint8_t* addr; size_t size; uint64_t off; };
	std::map<std::string, std::vector<View>> byObj;
	for(const auto& [start, len] : _ranges)
	{
		uint8_t* const end = start + len;
#ifdef __APPLE__
		mach_vm_address_t a = reinterpret_cast<mach_vm_address_t>(start);
		while(a < reinterpret_cast<mach_vm_address_t>(end))
		{
			mach_vm_address_t ra = a;
			mach_vm_size_t sz = 0;
			natural_t depth = 0;
			vm_region_submap_info_data_64_t info{};
			mach_msg_type_number_t cnt = VM_REGION_SUBMAP_INFO_COUNT_64;
			if(mach_vm_region_recurse(mach_task_self(), &ra, &sz, &depth, reinterpret_cast<vm_region_recurse_info_t>(&info), &cnt) != KERN_SUCCESS)
				break;
			if(ra >= reinterpret_cast<mach_vm_address_t>(end))
				break;
			const auto lo = std::max<mach_vm_address_t>(ra, reinterpret_cast<mach_vm_address_t>(start));
			const auto hi = std::min<mach_vm_address_t>(ra + sz, reinterpret_cast<mach_vm_address_t>(end));
			const bool shared = info.share_mode == SM_SHARED || info.share_mode == SM_TRUESHARED || info.share_mode == SM_SHARED_ALIASED;
			if(shared && (info.protection & VM_PROT_WRITE) && hi > lo)
				byObj[std::to_string(info.object_id)].push_back({reinterpret_cast<uint8_t*>(lo), static_cast<size_t>(hi - lo), info.offset + (lo - ra)});
			a = ra + sz;
		}
#else
		std::ifstream maps("/proc/self/maps");
		std::string line;
		while(std::getline(maps, line))
		{
			unsigned long long s = 0, e = 0, off = 0, inode = 0;
			char perms[8] = {}, dev[32] = {};
			if(std::sscanf(line.c_str(), "%llx-%llx %7s %llx %31s %llu", &s, &e, perms, &off, dev, &inode) < 6)
				continue;
			const auto lo = std::max<unsigned long long>(s, reinterpret_cast<uintptr_t>(start));
			const auto hi = std::min<unsigned long long>(e, reinterpret_cast<uintptr_t>(end));
			if(perms[1] == 'w' && perms[3] == 's' && hi > lo)
				byObj[std::string(dev) + ":" + std::to_string(inode)].push_back({reinterpret_cast<uint8_t*>(lo), static_cast<size_t>(hi - lo), off + (lo - s)});
		}
#endif
	}
	size_t k = 0;
	for(const auto& [obj, views] : byObj)
	{
		uint64_t total = 0;
		for(const auto& v : views)
			total = std::max<uint64_t>(total, v.off + v.size);
		char name[64];
		std::snprintf(name, sizeof name, "/ot_emu_fork_%d_%zu", static_cast<int>(getpid()), k++);
		const int fd = shm_open(name, O_RDWR | O_CREAT | O_EXCL, 0600);
		if(fd < 0) { _why = "shm_open failed"; return false; }
		shm_unlink(name);
		if(ftruncate(fd, static_cast<off_t>(total))) { ::close(fd); _why = "ftruncate failed"; return false; }
		// The content first, from the views still on the old object, through
		// a scratch mapping of the new one (macOS shm takes no write()) ...
		auto* scratch = static_cast<uint8_t*>(mmap(nullptr, static_cast<size_t>(total), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0));
		if(scratch == MAP_FAILED) { ::close(fd); _why = "mmap of the new object failed"; return false; }
		for(const auto& v : views)
			std::memcpy(scratch + v.off, v.addr, v.size);
		munmap(scratch, static_cast<size_t>(total));
		// ... then every view onto the new one.
		for(const auto& v : views)
			if(mmap(v.addr, v.size, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_FIXED, fd, static_cast<off_t>(v.off)) != v.addr)
			{
				::close(fd);
				_why = "mmap MAP_FIXED failed";
				return false;
			}
		::close(fd);
	}
	return true;
}

// OT_PROFILE_ALL=FILE: every sampled PC and its count, one "addr count" line each (the --profile table prints 24).
static void dumpAllProfile(const std::vector<std::pair<uint32_t, uint64_t>>& _hot)
{
	const char* path = std::getenv("OT_PROFILE_ALL");
	if(!path || !*path)
		return;
	FILE* f = std::fopen(path, "w");
	if(!f)
		return;
	for(const auto& h : _hot)
		std::fprintf(f, "%#x %llu\n", h.first, static_cast<unsigned long long>(h.second));
	std::fclose(f);
}

// OT_PROFILE_LEVELS=FILE: every sampled PC with the SR interrupt mask it ran under, one "addr mask count" line each
// (mask 0 is task code; the frame interrupt's handler and everything it calls run at mask 5). Sampled with the
// profile or the coverage, from the same instructions; without the variable nothing changes.
static bool profileLevelsWanted()
{
	const char* path = std::getenv("OT_PROFILE_LEVELS");
	return path && *path;
}

static void dumpProfileLevels(const ot::Machine& _m)
{
	if(!profileLevelsWanted())
		return;
	FILE* f = std::fopen(std::getenv("OT_PROFILE_LEVELS"), "w");
	if(!f)
		return;
	for(const auto& h : _m.profileLevel())
		std::fprintf(f, "%#x %u %llu\n", static_cast<unsigned>(h.first & 0xffffffffu), static_cast<unsigned>(h.first >> 32),
					 static_cast<unsigned long long>(h.second));
	std::fclose(f);
}

int main(int _argc, char** _argv)
{
	// ⚠️ LINE-BUFFERED, ALWAYS. Redirected to a file, printf is block-buffered,
	// so a run that dies mid-way writes NOTHING -- the O6 auto-map runaway
	// crashed three times before anyone saw a line of the report that would
	// have named it. Same family as the panic printer O7 could not finish.
	std::setvbuf(stdout, nullptr, _IOLBF, 0);
	std::string image = "out/raw/section_3_MAIN_OS.bin";
	uint64_t maxInstructions = 50'000'000;	// route A's own budget
	bool showPeripherals = false;
	bool profile = false;
	std::string golden;
	std::string cardImage;		// a FAT16 card image built by emu_rtos.stage_project
	std::string usbHost;		// a unix socket the USB bench listens on (usb.h); the model exists only with this or --usb-notify
	std::string usbNotify;		// a file that gets an attach/detach line per USB DISK MODE edge
	bool usbFs = false;			// the port speed the bench reports: full instead of high
	double usbHoldMs = 120000.0;	// after every other phase: keep the machine running for the bench this many WALL ms, or until its client has come and gone
	bool mount = false;			// post the card-mount request to the SYS task
	bool cardRw = false;		// O19: --card-rw -- WRITE SECTORS go through to the image FILE (AtaCard::setWriteBack); the file is the card
	std::string ataTrace;		// write every task-file access here, for diffing against route A
	std::string periphTrace;	// every peripheral access over the load, for the same diff
	std::string peeks;			// comma-separated hex addresses to print after the load
	std::string cmdLog;		// every ATA COMMAND in order, for diffing against route A
	std::string cmdLogEnd;		// the same, for the whole run, written at its end
	uint64_t pcRing = 0;		// instructions to record from the first ATA command
	double loadMs = 90000.0;	// ceiling in emulated ms for the load (it ends when the engine is idle after LOAD PROJECT)
	double ataLatency = -1.0;	// --ata-latency: samples between an ATA data sector and its interrupt (default: the Rtos's 8, ~180 us)
	std::string setName = "OCTABAM", projectName = "ONEAUX";
	std::string serialOut;
	double runMs = 1000.0;
	double ips = 3990.0;
	bool frame = false;			// the DSP frame clock; off by default, as in route A
	bool bootLogo = false;		// let the boot logo run its 2.8 s on DTIM3 (Rtos::Quirks::skipBootLogo off)
	bool sequencer = false;		// M6c: load, start the transport, run the sequencer for real
	int frames = 400;			// with --sequencer: DSP frames to run after the transport start
	int pokeTrig = 0;			// with --sequencer: set a trig on track 1 at this step (1-64)
	bool internalClock = false;	// with --sequencer: clear CLOCK RECEIVE
	int bankOverride = -1;		// with --sequencer: switch to this bank (default: the file's saved bank)
	std::string m6cGolden;		// the M6c facts as JSON (oracle.sh byte-compares them)
	std::string watchMem;		// ADDR,LEN -- log every write into that range (route A's own flag)
	std::string foreignWrites;	// ADDR,LEN,FILE -- writes into that range from a PC outside --stock-code (MEMORY's gate)
	std::string stockCode;		// LO-HI[;LO-HI...] -- stock's own code, for --foreign-writes
	std::string watchRead;		// ADDR,LEN -- log the first 64 data READS of that range, with the reading PC
	std::string watchPc;		// comma-separated addresses -- log registers there (route A's own flag)
	bool namesEarly = false;	// write the SET/PROJECT names BEFORE the mount -- see O7b
	std::string hostPortLog;	// every write into the DSP host-port window -> FILE (O8)
	bool dsp = false;			// O8: put the two real DSP cores behind the host port
	bool dspRt = false;			// O17: --dsp-rt -- the cores under the JIT on worker threads, on the lockstep schedule (dsp.cpp, THE REAL-TIME MODE); --interactive only
	double dspRatio = ot::DspPair::g_dspIps / ot::DspPair::g_cfIps, dspIps = ot::DspPair::g_dspIps;	// their clock, in DSP instructions per ColdFire instruction / per sample (dsp.h says where 4532 comes from)
	std::string dspLog;			// every host-side event on the DSP pair -> FILE
	uint64_t dspTrace = 0;		// a status line per core every N DSP instructions
	uint64_t dspTraceFrom = 0;	// ... only once a core has executed this many (a window at the end of a run)
	bool dspNoIdle = false;
	uint32_t dspDirty = 0;		// fill both cores' X/Y and the shared window with garbage before the boot (hardware never zeroes DSP RAM); the seed
	bool dspDrainPaced = false;	// EXPERIMENT: a host-port burst completes when the DSP drained it (measured 8 Sep: one frame of exactly 16 ESAI frames, then the completion ISR loses an edge and stalls)		// execute every poll of an idle core (fidelity check; slow)
	bool dspVerbose = false;	// the vendored DSP library's own log lines
	std::string edmaLog;		// every eDMA kick with its TCD fields -> FILE (O8 step 4)
	std::string dspPeek;		// core:space:addr,len[;...] -- DSP memory to print at the end
	std::string blockLog;		// every host-port BLOCK with its non-zero count -> FILE
	std::string blockDump;		// O9d: every host-port block's CONTENT (binary) -> FILE
	std::string audioOut;		// O9: PREFIX -> PREFIX_core<k>.wav, every X-side ESAI TX0 frame (8 slots) the core put out
	std::string audioIn;		// O9: a WAV onto RX0's slots from the transport start, or "tones"
	bool audioInOnCue = false;	// hold the input silent until the live script's `audio start` line
	bool audioInFromBoot = false;	// O14: feed it from the DSP boot instead (a live input already flowing when a step-1 recorder arms)
	int preRoll = 0;			// O14: frames of the frame engine to run BEFORE the transport start (a warm DSP, as on hardware)
	std::string dspPcWatch;		// O9b: core:pc -- registers at the last 24 arrivals at that DSP PC
	std::string dspStopwatch;	// O12: core:startpc:stoppc -- instructions between the two, per pair (the cycle meter)
	std::string dspWatch;		// O9b: core:space:addr -- the last 16 writers of one DSP word
	std::string dspMap;		// O9: per-frame non-zero counts per 4K chunk of both cores' X and Y -> FILE
	std::string dspWrites;		// O9: per-frame NON-ZERO WRITE counts per 256-word region of both cores' X and Y -> FILE
	std::string coverage;		// O9b: every ColdFire PC executed from the transport start on, with its count -> FILE (diff two runs)
	std::string frameProfile;	// --frame-profile FILE: per frame interrupt, the ColdFire instructions run under each SR interrupt mask since the last one
	std::string coverageWindow;	// --coverage-window A:B: --coverage (and OT_PROFILE_LEVELS) counts only the frames that start in [A, B) emulated ms
	bool frameTimer = false;	// O9b: keep the free-running 16-sample frame timer with --dsp (default: the DSP's bank word is the frame edge)
	double dspLazy = ot::DspPair::g_lazyDefault;	// O16c: --dsp-lazy N -- the pair's ticks are booked and replayed in chunks of up to N DSP instructions at the ColdFire's touch points (0 = the per-tick path); the default in every mode, byte-identical to it
	std::string pokeAfterLoad;	// O9c: "addr=byte;addr=byte" written after the load, before the frames (drive an apply the load skips)
	std::string preload;		// "addr=path[;...]": a file's bytes into memory BEFORE the boot runs -- what a reset leaves
								// in SDRAM (modules/remix-switch's stage) or in NOR (the bootstrap version word at 0x3ffc)
	std::string pokeEarly;		// the same, written before --call (the current-track byte 0x80000000 an editor call reads)
	bool noPost = false;		// 2 Oct 2026: --no-post: no LOAD PROJECT post; the firmware's own power-up load (with --cs1-in, a power cycle)
	uint8_t rsr = 0x08;			// the reset controller's status 0xfc0a0001 as the boot reads it: POR (bit 3); --rsr 0x02 is a core watchdog reset (WDRCORE, bit 1)
	bool loadEarly = false;		// 4 Oct 2026: live phase from LOAD PROJECT's first handling, the background bank loads still queued
	std::string cs1In;		// 2 Oct 2026: --cs1-in FILE: CS1 (0x10000000, the memory that keeps the current bank over a power-off) holds FILE's bytes before the boot; with a --mem-dump of 0x10000000,0x100000 from an earlier run it is a power cycle
	std::string callSpec;		// "addr[,arg,...]": a firmware routine called AS MAIN after the load (a menu action the port has no panel for -- Part Reload, 14 Sep 2026)
	int callAt = -1;			// with --sequencer: make that call this many frames AFTER the transport start instead (a panel edit while playing: the transport start re-applies the part over the live lane, so an edit made before it is gone)
	std::vector<std::string> scenarios;	// 29 Sep 2026: --scenario "LOG ARGS...", repeatable: after the load the port forks one child per scenario; each starts from the same loaded machine (the snapshot is the fork), writes its stdout to LOG and takes ARGS as its post-load options (--sequencer, --frames, --step, --poke, --call, --midi, --mem-dump, --live-script, ...). One LOAD PROJECT instead of one per run
	int scenarioJobs = 3;		// children at a time (four boots at once contend on a four-performance-core machine)
	std::vector<std::string> steps;	// 28 Sep 2026: --step "FRAME:call:addr[,arg..]" | "FRAME:poke:addr=byte[;..]" | "FRAME:dump:addr,len=path[;..]", repeatable, in order. FRAME "-" = after the load, before the transport (in the order given); a number = that many frames after the transport start (with --sequencer). One boot carries a gate's whole script instead of one boot per call (an Octakit load is ~32 s emulated)
	std::string liveScript;		// 28 Sep 2026: a file of "<emulated ms> <live line>" (key/enc/pot/midi/quit, as --live takes), applied at those emulated times from the start of the live phase, transport stopped: a panel script without wall-clock sleeps, the same on a loaded machine as on a quiet one
	std::string livePath;		// a FIFO (or file) of panel events, read while the RTOS runs: "key <code> down|up", "enc <n> <delta>", "pot <0..255>", "midi <hex>...", "quit" -- tools/emu/lcd_view.py --panel writes it
	std::string midiOut;		// MIDI OUT: UART0's transmit bytes, raw, to FILE at the very end (the firmware's CC echo and CC FEEDBACK's dumps; a summary line counts them)
	std::string midiFile;		// with --sequencer: MIDI IN bytes onto UART0, one event per line: "<frames after the transport start> <hex byte>..." (e.g. "20 B0 28 7F" = CC 40 to 127 on channel 1) or "pre <hex byte>..." before the transport start ("pre C0 10" = program change 16 while stopped)
	int mainLevel = -1;			// O9b: post sys command 4 (SET MAIN LEVEL) with this level after the load; -1 = don't (the emulated load never does, and every voice then renders at gain zero)
	std::string lcd;			// the panel's 1-bpp plane (0x46c7e0ea, 1024 B) plus the popup windows (table + planes) to FILE whenever they have changed, at most once per 2M instructions; tools/emu/lcd_view.py composites and draws it
	std::string memDump;		// O10.21: "addr,len=path[;...]" -- ColdFire memory ranges, raw bytes, to FILE at the very end (peeks only support one word, pre-sequencer; this is a range, post-run)
	std::string cardOut;		// the card image as the firmware left it, to FILE at the very end (the load's WRITEs: emu_card.extract_image reads it back)
	std::string pokeBeforePlay;	// --poke-before-play: "addr=byte;..." written after the --call-before-play calls and before the transport start, so a take's first frame sees it
	std::string callBeforePlay;	// --call-before-play ADDR[:ARG][,...]: each called AS MAIN from main's spin, after --pre-roll, before the transport start (STEM REC arms a take here)
	std::string atFrames;		// --at FRAME:ADDR[:ARG][,...]: each called AS MAIN that many frames after the transport start (several, where --call-at makes one)
	long long cardFailAfter = -1;	// --card-fail-after N: once N sectors are written, every WRITE SECTORS ends in ERR + ABRT, no DRQ
	bool mainLevelGiven = false;	// 12 Sep 2026: --interactive defaults it to 64 (the panel wants sound); `--main-level off` keeps the -1. The batch default stays -1.
	bool interactive = false;	// 11 Sep 2026: after the boot (and load), serve the line protocol on stdin/stdout (serveInteractive above)
	bool mkii = false;			// boot as an MKII: the GPIO loopback the boot probe tests, the MKII panel's replies (docs/firmware/PANEL.md)
	std::string rtc;			// 11 Sep 2026: the DSPI chip-select-2 clock -- "host", "off", or <epoch seconds> (UTC, frozen); default off, host under --interactive (Dspi::RtcClock)

	const auto parseArgs = [&](int _argc, char** _argv) -> bool
	{
	for(int i = 1; i < _argc; ++i)
	{
		const std::string a = _argv[i];
		if(a == "--image" && i + 1 < _argc)		image = _argv[++i];
		else if(a == "--max" && i + 1 < _argc)	maxInstructions = std::strtoull(_argv[++i], nullptr, 0);
		else if(a == "--periph")				showPeripherals = true;
		else if(a == "--profile")				profile = true;
		else if(a == "--golden" && i + 1 < _argc)	golden = _argv[++i];
		else if(a == "--card" && i + 1 < _argc)		cardImage = _argv[++i];
		else if(a == "--mount")						mount = true;
		else if(a == "--card-rw")					cardRw = true;
		else if(a == "--ata-trace" && i + 1 < _argc)	ataTrace = _argv[++i];
		else if(a == "--periph-trace" && i + 1 < _argc)	periphTrace = _argv[++i];
		else if(a == "--peek" && i + 1 < _argc)		peeks = _argv[++i];
		else if(a == "--cmd-log" && i + 1 < _argc)		cmdLog = _argv[++i];
		else if(a == "--cmd-log-end" && i + 1 < _argc)	cmdLogEnd = _argv[++i];
		else if(a == "--pc-ring" && i + 1 < _argc)	pcRing = std::strtoull(_argv[++i], nullptr, 0);
		else if(a == "--load-ms" && i + 1 < _argc)	loadMs = std::atof(_argv[++i]);
		else if(a == "--ata-latency" && i + 1 < _argc)	ataLatency = std::atof(_argv[++i]);
		else if(a == "--set" && i + 1 < _argc)		setName = _argv[++i];
		else if(a == "--project" && i + 1 < _argc)	projectName = _argv[++i];
		else if(a == "--serial-out" && i + 1 < _argc)	serialOut = _argv[++i];
		else if(a == "--ms" && i + 1 < _argc)	runMs = std::atof(_argv[++i]);
		else if(a == "--ips" && i + 1 < _argc)	ips = std::atof(_argv[++i]);
		else if(a == "--frame")					frame = true;
		else if(a == "--boot-logo")				bootLogo = true;
		else if(a == "--sequencer")				sequencer = true;
		// --sequencer needs a mounted card and a loaded project: it implies both.
		else if(a == "--frames" && i + 1 < _argc)	frames = std::atoi(_argv[++i]);
		else if(a == "--poke-trig" && i + 1 < _argc)	pokeTrig = std::atoi(_argv[++i]);
		else if(a == "--internal-clock")			internalClock = true;
		else if(a == "--bank" && i + 1 < _argc)		bankOverride = std::atoi(_argv[++i]);
		else if(a == "--m6c-golden" && i + 1 < _argc)	m6cGolden = _argv[++i];
		else if(a == "--watch-mem" && i + 1 < _argc)	watchMem = _argv[++i];
		else if(a == "--foreign-writes" && i + 1 < _argc)	foreignWrites = _argv[++i];
		else if(a == "--stock-code" && i + 1 < _argc)	stockCode = _argv[++i];
		else if(a == "--watch-read" && i + 1 < _argc)	watchRead = _argv[++i];
		else if(a == "--watch-pc" && i + 1 < _argc)	watchPc = _argv[++i];
		else if(a == "--names-early")			namesEarly = true;
		else if(a == "--hostport-log" && i + 1 < _argc)	hostPortLog = _argv[++i];
		else if(a == "--dsp")					dsp = true;
		else if(a == "--dsp-rt")				{ dsp = true; dspRt = true; }
		else if(a == "--dsp-ratio" && i + 1 < _argc)	dspRatio = std::atof(_argv[++i]);
		else if(a == "--dsp-ips" && i + 1 < _argc)	dspIps = std::atof(_argv[++i]);
		else if(a == "--dsp-log" && i + 1 < _argc)	dspLog = _argv[++i];
		else if(a == "--dsp-trace" && i + 1 < _argc)	dspTrace = std::strtoull(_argv[++i], nullptr, 0);
		else if(a == "--dsp-trace-from" && i + 1 < _argc)	dspTraceFrom = std::strtoull(_argv[++i], nullptr, 0);
		else if(a == "--dsp-no-idle")			dspNoIdle = true;
		else if(a == "--dsp-dirty")				dspDirty = i + 1 < _argc && _argv[i + 1][0] != '-' ? static_cast<uint32_t>(std::strtoul(_argv[++i], nullptr, 0)) : 0x2545f491;
		else if(a == "--dsp-drain-paced")		dspDrainPaced = true;
		else if(a == "--dsp-verbose")			dspVerbose = true;
		else if(a == "--dsp-quantum" && i + 1 < _argc)	ot::DspPair::g_quantum = std::atof(_argv[++i]);	// O12: the core interleave quantum (instructions)
		else if(a == "--dsp-lazy" && i + 1 < _argc)	dspLazy = std::atof(_argv[++i]);	// O16c: lazy batching of the pair, N DSP instructions (0 = exact)
		else if(a == "--edma-log" && i + 1 < _argc)	edmaLog = _argv[++i];
		else if(a == "--dsp-peek" && i + 1 < _argc)	dspPeek = _argv[++i];
		else if(a == "--block-log" && i + 1 < _argc)	blockLog = _argv[++i];
		else if(a == "--block-dump" && i + 1 < _argc)	blockDump = _argv[++i];
		else if(a == "--audio-out" && i + 1 < _argc)	audioOut = _argv[++i];
		else if(a == "--audio-in" && i + 1 < _argc)	audioIn = _argv[++i];
		else if(a == "--audio-in-from-boot")		audioInFromBoot = true;
		else if(a == "--audio-in-on-cue")		audioInOnCue = true;
		else if(a == "--pre-roll" && i + 1 < _argc)	preRoll = std::atoi(_argv[++i]);
		else if(a == "--dsp-map" && i + 1 < _argc)	dspMap = _argv[++i];
		else if(a == "--dsp-watch" && i + 1 < _argc)	dspWatch = _argv[++i];
		else if(a == "--dsp-pcwatch" && i + 1 < _argc)	dspPcWatch = _argv[++i];
		else if(a == "--dsp-stopwatch" && i + 1 < _argc)	dspStopwatch = _argv[++i];
		else if(a == "--dsp-writes" && i + 1 < _argc)	dspWrites = _argv[++i];
		else if(a == "--coverage" && i + 1 < _argc)	coverage = _argv[++i];
		else if(a == "--frame-profile" && i + 1 < _argc)	frameProfile = _argv[++i];
		else if(a == "--coverage-window" && i + 1 < _argc)	coverageWindow = _argv[++i];
		else if(a == "--main-level" && i + 1 < _argc)	{ const std::string v = _argv[++i]; mainLevel = v == "off" ? -1 : std::atoi(v.c_str()); mainLevelGiven = true; }
		else if(a == "--mem-dump" && i + 1 < _argc)	memDump = _argv[++i];
		else if(a == "--lcd" && i + 1 < _argc)		lcd = _argv[++i];
		else if(a == "--card-out" && i + 1 < _argc)	cardOut = _argv[++i];
		else if(a == "--poke" && i + 1 < _argc)		pokeAfterLoad = _argv[++i];
		else if(a == "--poke-early" && i + 1 < _argc)	pokeEarly = _argv[++i];
		else if(a == "--preload" && i + 1 < _argc)	preload = _argv[++i];
		else if(a == "--cs1-in" && i + 1 < _argc)	cs1In = _argv[++i];
		else if(a == "--no-post")				noPost = true;
		else if(a == "--boot-load")				namesEarly = noPost = true;	// a power-on as the unit has it: the names before the mount, the firmware's own LOAD PROJECT (modules/remix-switch's boot picker sits on it)
		else if(a == "--load-early")			loadEarly = true;
		else if(a == "--call" && i + 1 < _argc)		callSpec = _argv[++i];
		else if(a == "--call-at" && i + 1 < _argc)	callAt = std::atoi(_argv[++i]);
		else if(a == "--poke-before-play" && i + 1 < _argc)	pokeBeforePlay = _argv[++i];
		else if(a == "--call-before-play" && i + 1 < _argc)	callBeforePlay = _argv[++i];
		else if(a == "--at" && i + 1 < _argc)			atFrames = _argv[++i];
		else if(a == "--card-fail-after" && i + 1 < _argc)	cardFailAfter = std::atoll(_argv[++i]);
		else if(a == "--step" && i + 1 < _argc)		steps.emplace_back(_argv[++i]);
		else if(a == "--live-script" && i + 1 < _argc)	liveScript = _argv[++i];
		else if(a == "--scenario" && i + 1 < _argc)	scenarios.emplace_back(_argv[++i]);
		else if(a == "--scenario-jobs" && i + 1 < _argc)	scenarioJobs = std::max(1, std::atoi(_argv[++i]));
		else if(a == "--midi" && i + 1 < _argc)		midiFile = _argv[++i];
		else if(a == "--midi-out" && i + 1 < _argc)	midiOut = _argv[++i];
		else if(a == "--live" && i + 1 < _argc)		livePath = _argv[++i];
		else if(a == "--frame-timer")				frameTimer = true;
		else if(a == "--usb-host" && i + 1 < _argc)	usbHost = _argv[++i];
		else if(a == "--usb-notify" && i + 1 < _argc)	usbNotify = _argv[++i];
		else if(a == "--usb-fs")					usbFs = true;
		else if(a == "--usb-hold-ms" && i + 1 < _argc)	usbHoldMs = std::atof(_argv[++i]);
		else if(a == "--interactive")				interactive = true;
		else if(a == "--mkii")					mkii = true;
		else if(a == "--rsr" && i + 1 < _argc)		rsr = static_cast<uint8_t>(std::strtoul(_argv[++i], nullptr, 0));
		else if(a == "--rtc" && i + 1 < _argc)		rtc = _argv[++i];
		else
		{
			std::printf("usage: ot_emu [--image FILE] [--max N] [--periph] [--profile]\n"
			"              [--golden FILE] [--ms N] [--boot-logo]\n"
			"              [--usb-host SOCKET] [--usb-notify FILE] [--usb-fs]   the USB device controller + a scripted host (usb.h)\n"
			"              [--interactive] [--rtc host|off|EPOCH] [--dsp-rt]    the line protocol on stdin/stdout (tools/panel)\n"
			"              [--step FRAME:call|poke|dump:SPEC]...              a gate's whole script on one boot: FRAME '-' = after the load, N = N frames after the transport start\n"
			"              [--frame-profile FILE]                            per frame interrupt: emulated ms and the ColdFire instructions under each SR mask 0..7 (tools/build/cf_frames.py)\n"
			"              [--coverage-window A:B]                           --coverage / OT_PROFILE_LEVELS over the frames starting in [A, B) emulated ms only (any mode; a --scenario child too)\n"
			"              [--live-script FILE]                              '<emulated ms> key|enc|pot|midi|poke|quit ...' lines, transport stopped, no wall-clock pacing\n"
			"              [--no-post]                                       no LOAD PROJECT post: the firmware's own power-up load\n"
			"              [--boot-load]                                     --names-early --no-post: the names before the mount, the firmware's own load\n"
			"              [--rsr VALUE]                                     the reset status the boot reads at 0xfc0a0001 (default 0x08, power-on; 0x02 a core watchdog reset)\n"
			"              [--preload ADDR=FILE[;...]]                       a file's bytes into memory before the boot (a staged OS image, NOR's 0x3ffc)\n"
			"              [--foreign-writes ADDR,LEN,FILE --stock-code LO-HI[;...]]  writes into the range from a PC outside stock's code, to FILE (verify_reserve_writes)\n"
			"              [--cs1-in FILE]                                   CS1 (0x10000000) from FILE before the boot: a power cycle with an earlier --mem-dump 0x10000000,0x100000\n"
			"              [--scenario \"LOG ARGS...\"]... [--scenario-jobs N]  load once, fork one child per scenario (stdout to LOG, ARGS its post-load options)\n");
			return false;
		}
	}
	return true;
	};
	if(!parseArgs(_argc, _argv))
		return 2;

	if(sequencer || !livePath.empty() || !liveScript.empty() || !scenarios.empty())
		mount = true;			// M6c needs the card mounted and the project loaded; so does a panel
	if(dspRt && !interactive)
	{
		// The batch modes keep the lockstep interpreter (their reports and
		// captures are byte-identical across builds, the oracle's contract);
		// the rt mode's audio is functional, not byte-identical.
		std::printf("dsp-rt     : cannot start the real-time mode: --dsp-rt needs --interactive (the batch keeps the lockstep interpreter)\n");
		return 2;
	}
	if(interactive && !mainLevelGiven)
		mainLevel = 64;			// the batch never posts it unless asked (byte-identical reports); the pipe wants audible voices

	// --rtc: the batch keeps the DSPI loopback (chip-select 2 answers 0, the
	// 2000-00-00 dialog: goldens and serial captures reproducible, and route
	// A's stock Dspi agrees); --interactive wants the real date on the panel.
	auto rtcMode = interactive ? ot::Dspi::RtcClock::Host : ot::Dspi::RtcClock::Off;
	int64_t rtcEpoch = 0;
	if(rtc == "host")
		rtcMode = ot::Dspi::RtcClock::Host;
	else if(rtc == "off")
		rtcMode = ot::Dspi::RtcClock::Off;
	else if(!rtc.empty())
	{
		char* end = nullptr;
		errno = 0;
		rtcEpoch = std::strtoll(rtc.c_str(), &end, 10);
		if(errno || !end || *end || rtcEpoch < 0)
		{
			std::printf("--rtc: host, off, or seconds since 1970 (UTC), not '%s'\n", rtc.c_str());
			return 2;
		}
		rtcMode = ot::Dspi::RtcClock::Fixed;
	}

	const auto img = readFile(image);
	if(img.empty())
	{
		std::printf("cannot read %s (run `make os` for the stock image, or `make bus` for a built one)\n",
			image.c_str());
		return 1;
	}
	std::printf("image      : %s (%zu bytes) at %#x\n", image.c_str(), img.size(), ot::Machine::g_imageBase);

	ot::Machine m(img);
	m.setProfileLevels(profileLevelsWanted());		// OT_PROFILE_LEVELS: off unless set
	// --preload: memory as a reset finds it. The port boots every image into
	// zeroed RAM with NOR unmodelled (0x3ffc reads 0, so the entry takes the
	// bootstrap-upgrade branch); a file here stands in for what the hardware
	// would hold before the OS entry runs.
	for(size_t q = 0; q < preload.size();)
	{
		auto e = preload.find(';', q);
		if(e == std::string::npos) e = preload.size();
		const auto spec = preload.substr(q, e - q);
		q = e + 1;
		const auto eq = spec.find('=');
		if(eq == std::string::npos)
			continue;
		const auto addr = static_cast<uint32_t>(std::strtoul(spec.substr(0, eq).c_str(), nullptr, 0));
		const auto bytes = readFile(spec.substr(eq + 1));
		if(bytes.empty())
		{
			std::printf("--preload: cannot read %s\n", spec.substr(eq + 1).c_str());
			return 2;
		}
		for(size_t k = 0; k < bytes.size(); ++k)
			m.write8(addr + static_cast<uint32_t>(k), bytes[k]);
		std::printf("preload    : %s (%zu bytes) at %#x\n", spec.substr(eq + 1).c_str(), bytes.size(), addr);
	}
	if(!cs1In.empty())
	{
		const auto cs1 = readFile(cs1In);
		if(cs1.empty() || cs1.size() > 0x100000)
		{
			std::printf("--cs1-in %s: empty or larger than CS1's 1 MB\n", cs1In.c_str());
			return 1;
		}
		for(size_t i = 0; i < cs1.size(); ++i)
			m.write8(0x10000000u + static_cast<uint32_t>(i), cs1[i]);
		std::printf("cs1        : %zu bytes from %s at 0x10000000 (before the boot)\n", cs1.size(), cs1In.c_str());
	}
	// --mkii: boot as an MKII. The boot probe at 0x4001f8a0 sets the MKII flag
	// 0x46c8d18c, then ten times drives GPIO 0xfc0a403a bit 5 high and low
	// and reads bit 6: on the MKII the two pins are tied, bit 6 follows bit 5
	// and the flag stays; anything else clears it (MKI). An unmodelled port
	// reads bit 6 as 0, so the port booted as an MKI, whose keymap (0x400c090a)
	// has no PROJ/PART/AED/ARR/REC3 (codes 0x1c-0x1f, 0x36; MKII keymap
	// 0x400c091e). Read 25 Sep 2026 from the image.
	// The reset controller's status (MCF54455 RM 13.3.2): read-only, the
	// cause of the last reset. Unmodelled it read 0xff, every cause at once.
	m.setOverrideFn(0xfc0a0001, [rsr]() -> uint32_t { return rsr; });
	// The core watchdog's control register (RM 14.2.3), unmodelled: no time-out
	// is simulated. Each write is printed, for REMIX SWITCH's hang watchdog.
	m.addWriteWatch(0xfc040016, 0xfc040017,
		[](uint32_t _addr, uint8_t _size, uint32_t _val, uint32_t _pc)
		{ std::printf("cwcr       : %#x <- %#x (%u byte(s)) at pc %#x\n", _addr, _val, _size, _pc); });
	auto gpio403a = std::make_shared<uint8_t>(0);
	if(mkii)
	{
		// 0xfc0a403a sets the port's pins (a 1 drives high), its clear register
		// 0xfc0a4052 clears them (a 0 drives low): the probe raises bit 5 with
		// 0x20 at 403a and drops it with 0xdf at 4052.
		m.addWriteWatch(0xfc0a403a, 0xfc0a403a,
			[gpio403a](uint32_t, uint8_t, uint32_t _val, uint32_t) { *gpio403a |= static_cast<uint8_t>(_val); });
		m.addWriteWatch(0xfc0a4052, 0xfc0a4052,
			[gpio403a](uint32_t, uint8_t, uint32_t _val, uint32_t) { *gpio403a &= static_cast<uint8_t>(_val); });
		m.setOverrideFn(0xfc0a403a, [gpio403a]() -> uint32_t
			{ return (*gpio403a & 0x20) ? (*gpio403a | 0x40) : (*gpio403a & ~0x40); });
		std::printf("mkii       : GPIO 0xfc0a403a bit 6 follows bit 5 (the MKII's loopback)\n");
	}
	// OT_CACHE_SIM=FILE: a model of the MCF54455's two 16 KB caches (4-way, 16-byte lines, LRU) over the cached SDRAM
	// 0x40000000..0x47ffffff. Every executed PC is an instruction fetch; every data read or write there is a D access.
	// Counted only while armed (OT_CACHE_WIN=A:B emulated ms, cut at frame interrupts; default: from the transport
	// start). FILE: "pc mask ifetch imiss dmiss dacc" per (pc, mask), then totals. OT_CACHE_SKIP=lo-hi[,lo-hi]: PCs in
	// those ranges neither fetch nor access (the cache as if that code were not there), for what-if runs.
	struct CacheSim {
		struct Way { uint32_t tag[4]; uint32_t age[4]; };
		Way i[256], d[256]; uint32_t clk = 0;
		bool on = false; uint32_t pc = 0; uint32_t mask = 0; bool skip = false;
		std::vector<std::pair<uint32_t,uint32_t>> skips;
		std::unordered_set<uint32_t> ilock; int ifirst = 0;	// OT_CACHE_ILOCK: lines held in ways 0-1 (IHLCK)
		struct C { uint64_t f = 0, im = 0, dm = 0, da = 0; };
		std::unordered_map<uint64_t, C> by;
		uint64_t frames = 0;
		CacheSim() { for(auto& w : i) for(int k = 0; k < 4; ++k) { w.tag[k] = 0xffffffff; w.age[k] = 0; } for(auto& w : d) for(int k = 0; k < 4; ++k) { w.tag[k] = 0xffffffff; w.age[k] = 0; } }
		static bool touch(Way* c, uint32_t line, uint32_t clk, int first = 0)
		{
			Way& w = c[line & 255];
			int lru = first;
			for(int k = first; k < 4; ++k) { if(w.tag[k] == line) { w.age[k] = clk; return false; } if(w.age[k] < w.age[lru]) lru = k; }
			w.tag[lru] = line; w.age[lru] = clk; return true;
		}
	};
	CacheSim* csim = nullptr;
	if(const char* cs = std::getenv("OT_CACHE_SIM"))
	{
		csim = new CacheSim;
		if(const char* sk = std::getenv("OT_CACHE_SKIP"))
		{
			std::stringstream ss(sk); std::string t;
			while(std::getline(ss, t, ','))
			{
				uint32_t lo = 0, hi = 0;
				if(std::sscanf(t.c_str(), "%x-%x", &lo, &hi) == 2) csim->skips.emplace_back(lo, hi);
			}
		}
		if(const char* il = std::getenv("OT_CACHE_ILOCK"))
		{
			std::ifstream f(il); std::string t;
			while(f >> t) csim->ilock.insert(uint32_t(std::stoul(t, nullptr, 16)) >> 4);
			csim->ifirst = 2;
		}
		auto* c = csim;
		ot::Machine* mp = &m;
		m.m_census = [c, mp](uint32_t p)
		{
			// the cache keeps state whether or not counting is armed, so a window starts warm
			c->pc = p; c->mask = (mp->sr() >> 8) & 7;
			c->skip = false;
			for(auto& r : c->skips) if(p >= r.first && p < r.second) { c->skip = true; break; }
			if(c->skip || p < 0x40000000 || p >= 0x48000000) return;
			++c->clk;
			const bool miss = c->ilock.count(p >> 4) ? false : CacheSim::touch(c->i, p >> 4, c->clk, c->ifirst);
			if(c->on) { auto& e = c->by[(uint64_t(c->mask) << 32) | p]; ++e.f; if(miss) ++e.im; }
		};
		auto data = [c](uint32_t a, uint8_t, uint32_t, uint32_t)
		{
			if(c->skip || a < 0x40000000 || a >= 0x48000000) return;
			if(a >= c->pc && a < c->pc + 10) return;	// the instruction's own words (opcode and extension fetches)
			++c->clk;
			const bool miss = CacheSim::touch(c->d, a >> 4, c->clk);
			if(c->on) { auto& e = c->by[(uint64_t(c->mask) << 32) | c->pc]; ++e.da; if(miss) ++e.dm; }
		};
		m.addReadWatch(0x40000000, 0x47ffffff, data);
		m.addWriteWatch(0x40000000, 0x47ffffff, data);
		static CacheSim* s_c = c; static std::string s_f = cs;
		std::atexit([]
		{
			std::ofstream o(s_f);
			uint64_t f = 0, im = 0, dm = 0, da = 0;
			for(auto& e : s_c->by)
			{
				o << std::hex << (e.first & 0xffffffff) << ' ' << std::dec << (e.first >> 32) << ' ' << e.second.f << ' ' << e.second.im << ' ' << e.second.dm << ' ' << e.second.da << '\n';
				f += e.second.f; im += e.second.im; dm += e.second.dm; da += e.second.da;
			}
			o << "# frames " << s_c->frames << " fetch " << f << " imiss " << im << " dacc " << da << " dmiss " << dm << '\n';
		});
	}
	if(const char* lc = std::getenv("OT_LINE_CENSUS"))
	{
		// OT_LINE_CENSUS=BEGIN,ENDLO,ENDHI,FILE: a write to BEGIN opens a "call", the next write into
		// [ENDLO,ENDHI] closes it. Every 16-byte line fetched (PC) or accessed (data) in between is counted:
		// the cold-cache footprint of one call. FILE: "line kind calls" per line, then the per-call means.
		struct Census { uint32_t b = 0, elo = 0, ehi = 0; std::string file; bool on = false; uint64_t calls = 0, sumC = 0, sumD = 0;
			std::unordered_set<uint32_t> code, data; std::unordered_map<uint32_t, uint64_t> hc, hd; };
		auto* const c = new Census;
		char f[512] = {0};
		std::sscanf(lc, "%x,%x,%x,%511s", &c->b, &c->elo, &c->ehi, f);
		c->file = f;
		m.m_census = [c](uint32_t p) { if(c->on) c->code.insert(p >> 4); };
		auto data = [c](uint32_t a, uint8_t, uint32_t, uint32_t) { if(c->on) c->data.insert(a >> 4); };
		m.addReadWatch(0x40000000, 0x4fffffff, data);
		m.addReadWatch(0x80000000, 0x80007fff, data);
		m.addWriteWatch(0x80000000, 0x80007fff, data);
		m.addWriteWatch(0x40000000, 0x4fffffff, [c](uint32_t a, uint8_t, uint32_t, uint32_t)
		{
			if(a == c->b && !c->on) { c->on = true; c->code.clear(); c->data.clear(); return; }
			if(!c->on) return;
			c->data.insert(a >> 4);
			if(a >= c->elo && a <= c->ehi)
			{
				c->on = false; ++c->calls; c->sumC += c->code.size(); c->sumD += c->data.size();
				for(auto l : c->code) ++c->hc[l];
				for(auto l : c->data) ++c->hd[l];
				if(c->calls % 500) return;
				std::ofstream o(c->file);
				for(auto& e : c->hc) o << std::hex << (e.first << 4) << " c " << std::dec << e.second << "\n";
				for(auto& e : c->hd) o << std::hex << (e.first << 4) << " d " << std::dec << e.second << "\n";
				o << "calls " << c->calls << " code_lines_per_call " << double(c->sumC) / c->calls
				  << " data_lines_per_call " << double(c->sumD) / c->calls << "\n";
			}
		});
	}
	if(profile)
		m.setProfile(64);
	// ⚠️ BEFORE THE BOOT RUNS. Installed after it (where it used to be, behind
	// `rtos.install()`), a watch on a BOOT address reported zero hits whether
	// the address ran or not -- and the only caller of the DSP program loader
	// is at 0x4000050c, which is a boot address (O8, 8 Sep 2026).
	if(!watchPc.empty())
	{
		std::vector<uint32_t> addrs;
		size_t q = 0;
		while(q < watchPc.size())
		{
			auto e = watchPc.find(',', q);
			if(e == std::string::npos) e = watchPc.size();
			addrs.push_back(static_cast<uint32_t>(std::strtoul(watchPc.substr(q, e - q).c_str(), nullptr, 0)));
			q = e + 1;
		}
		m.watchPc(addrs);
		std::printf("watch-pc   : %zu address(es), armed before the boot\n", addrs.size());
	}
	if(!hostPortLog.empty())
		m.setHostPortLog(true);		// before the boot: the DSP upload happens IN it
	// The DSP pair, BEFORE the boot for the same reason: the firmware programs
	// both cores through the host port at instruction ~4.27M of the boot.
	std::unique_ptr<ot::DspPair> dspPair;
	if(dsp)
	{
		dspPair = std::make_unique<ot::DspPair>(dspRatio, dspIps, dspRt);
		if(dspRt && !dspPair->rtOk())
		{
			std::printf("dsp-rt     : cannot start the real-time mode: %s\n", dspPair->rtWhy().c_str());
			return 2;
		}
		if(dspRt)
		{
			std::printf("dsp-rt     : each core under the JIT on its own worker thread, up to a frame ahead of the ColdFire's booked due count, core 0's bank word fenced on the frame handler's end (O17b); the shared window aliased through the MMU (six views); rtstatus reports it\n");
			if(dspTrace || !dspPcWatch.empty() || !dspStopwatch.empty() || !dspWatch.empty() || !dspMap.empty() || !dspWrites.empty() || dspNoIdle)
				std::printf("dsp-rt     : note: --dsp-trace/--dsp-pcwatch/--dsp-stopwatch/--dsp-watch/--dsp-map/--dsp-writes/--dsp-no-idle are the interpreter's per-instruction instruments and do not observe the JIT workers (OT_RT_FF=0 is the rt fast-forward's switch)\n");
		}
		dspPair->setLog(!dspLog.empty());
		dspPair->setTrace(dspTrace);
		dspPair->setTraceFrom(dspTraceFrom);
		dspPair->setIdleSkip(!dspNoIdle);
		ot::DspPair::setVerbose(dspVerbose);
		dspPair->setAudioCapture(!audioOut.empty());
		dspPair->setActivityMap(!dspMap.empty());
		dspPair->setWriteMap(!dspWrites.empty());
		if(!dspStopwatch.empty())
		{
			int core = 0; unsigned a0 = 0, a1 = 0;
			if(std::sscanf(dspStopwatch.c_str(), "%d:%x:%x", &core, &a0, &a1) == 3)
				dspPair->setStopwatch(core, a0, a1);
		}
		if(!dspPcWatch.empty())
		{
			int core = 0; unsigned pc = 0; unsigned long long from = 0;
			if(std::sscanf(dspPcWatch.c_str(), "%d:%x:%llu", &core, &pc, &from) >= 2)
				dspPair->setPcWatch(core, pc, from);
		}
		if(!dspWatch.empty())
		{
			int core = 0; char space = 'X'; unsigned addr = 0;
			if(std::sscanf(dspWatch.c_str(), "%d:%c:%x", &core, &space, &addr) == 3)
				dspPair->setWriteWatch(core, space, addr);
		}
		if(dspDirty)
		{
			dspPair->dirty(dspDirty);
			std::printf("dsp dirty  : X/Y 0..%#x of both cores and the shared window filled with garbage (seed %#x)\n", ot::DspPair::g_shareLo - 1, dspDirty);
		}
		if(audioIn == "tones")
			dspPair->setAudioTones(true);
		else if(!audioIn.empty())
		{
			std::vector<int32_t> pcm;
			uint32_t ch = 0, rate = 0;
			if(!ot::readWavPcm(audioIn, pcm, ch, rate))
			{
				std::printf("audio in   : %s is not a 16/24-bit PCM WAV\n", audioIn.c_str());
				return 1;
			}
			std::printf("audio in   : %s, %u channel(s) onto RX0 slots 0..%u, %zu frames at %u Hz (fed at 44100)\n",
				audioIn.c_str(), ch, ch - 1, pcm.size() / ch, rate);
			dspPair->setAudioInput(std::move(pcm), ch);
		}
		if(audioInOnCue)
		{
			if(audioInFromBoot)
			{
				std::printf("audio in   : --audio-in-on-cue and --audio-in-from-boot are exclusive\n");
				return 1;
			}
			dspPair->setAudioInputOnCue(true);
			std::printf("audio in   : silent until the live script's `audio start` (--audio-in-on-cue)\n");
		}
		if(audioInFromBoot)
		{
			dspPair->setAudioInputFromBoot(true);
			std::printf("audio in   : fed from the DSP boot, not the first 0x8c (--audio-in-from-boot)\n");
		}
		m.setCoprocessor(dspPair.get());
		std::printf("dsp        : two cores behind the host port, %.2f instructions per ColdFire instruction, %.0f per sample\n",
			dspRatio, dspIps);
	}
	// The panel plane. The firmware draws the 128x64 screen into 1024 bytes
	// at 0x46c7e0ea as 64 columns x 128 rows, MSB left (screen (x,y) =
	// column 63-y, row x -- measured 17 Sep 2026 by rendering a dump: the
	// PLAYBACK page reads upright that way and no other). A write watch
	// marks it dirty; the file is rewritten (tmp + rename, so a reader never
	// sees a torn frame) once 2M instructions have passed since the last
	// flush, from the RTOS poll once 30 ms of wall time have (a redraw at
	// idle is a few thousand instructions and would otherwise wait for the
	// next busy stretch), and once more at exit.
	constexpr uint32_t g_lcdPlane = 0x46c7e0ea, g_lcdBytes = 0x400;
	// The popups (menu, TEMPO, prompts) are not in that plane: each is a
	// window of its own, composited at the display. The file carries them
	// after the page plane -- the five-entry window table (56 B each: x, y at
	// +8/+12, the visible bit 0x20 of +32, w, h at +36/+40) and both planes
	// of every slot (ink at 0x460d1f7b + i*0x400, the opacity mask 0x1400
	// above it) -- and tools/emu/lcd_view.py composites the visible ones.
	constexpr uint32_t g_winTable = 0x46c7d34c, g_winTableBytes = 5 * 56;
	constexpr uint32_t g_winPlanes = 0x460d1f7b, g_winPlaneBytes = 0x2800;
	bool lcdDirty = false;
	uint64_t lcdFlushed = 0, lcdFrames = 0;
	auto lcdLastWall = std::chrono::steady_clock::now();
	auto lcdFlush = [&]()
	{
		++lcdFrames;
		lcdLastWall = std::chrono::steady_clock::now();
		std::vector<uint8_t> buf;
		buf.reserve(g_lcdBytes + g_winTableBytes + g_winPlaneBytes);
		for(uint32_t k = 0; k < g_lcdBytes; ++k)
			buf.push_back(m.read8(g_lcdPlane + k));
		for(uint32_t k = 0; k < g_winTableBytes; ++k)
			buf.push_back(m.read8(g_winTable + k));
		for(uint32_t k = 0; k < g_winPlaneBytes; ++k)
			buf.push_back(m.read8(g_winPlanes + k));
		const auto tmp = lcd + ".tmp";
		{
			std::ofstream f(tmp, std::ios::binary);
			f.write(reinterpret_cast<const char*>(buf.data()), static_cast<std::streamsize>(buf.size()));
		}
		std::rename(tmp.c_str(), lcd.c_str());
		lcdDirty = false;
		lcdFlushed = m.instructions();
	};
	if(!lcd.empty())
	{
		const auto dirty = [&](const uint32_t, const uint8_t, const uint32_t, const uint32_t)
		{
			lcdDirty = true;
			if(m.instructions() - lcdFlushed >= 2000000)
				lcdFlush();
		};
		m.addWriteWatch(g_lcdPlane, g_lcdPlane + g_lcdBytes - 1, dirty);
		m.addWriteWatch(g_winTable, g_winTable + g_winTableBytes - 1, dirty);
		m.addWriteWatch(g_winPlanes, g_winPlanes + g_winPlaneBytes - 1, dirty);
		std::printf("lcd        : plane %#x -> %s\n", g_lcdPlane, lcd.c_str());
	}
	const auto stop = m.run(maxInstructions);

	static const char* const g_names[] = {"HANDOFF", "ILLEGAL", "BUDGET", "FAULT"};
	std::printf("stopped    : %s -- %s\n", g_names[static_cast<int>(stop)], m.why().c_str());
	std::printf("instructions: %llu (%llu supplied by the V4e layer)\n",
		static_cast<unsigned long long>(m.instructions()),
		static_cast<unsigned long long>(m.v4eExecuted()));
	if(dspPair)
	{
		std::printf("dsp        : after the boot\n%s", dspPair->report().c_str());
		// O16c: the boot above ran the pair tick by tick (no Rtos yet to
		// sync it, and the boot has no sample clock). From here the RTOS
		// runs it lazily -- the same schedule, replayed in chunks -- in
		// every mode unless --dsp-lazy 0 asks for the per-tick path.
		dspPair->setLazy(dspLazy);
	}

	if(profile)
	{
		std::vector<std::pair<uint32_t, uint64_t>> hot(m.profile().begin(), m.profile().end());
		std::sort(hot.begin(), hot.end(), [](const auto& _a, const auto& _b){ return _a.second > _b.second; });
		dumpAllProfile(hot);
		dumpProfileLevels(m);
		std::printf("hottest addresses (PC sampled every 64 instructions):\n");
		for(size_t i = 0; i < hot.size() && i < 16; ++i)
		{
			char buf[256] = {};
			m.disassemble(hot[i].first, buf);
			std::printf("   %#08x  %8llu  %s\n", hot[i].first,
				static_cast<unsigned long long>(hot[i].second), buf);
		}
	}

	// -- past the handoff: the RTOS itself (milestone O4) -------------------
	std::unique_ptr<ot::UsbDevice> usb;	// outlives the block: the exit summary reads it
	if(stop == ot::Machine::Stop::Handoff)
	{
		std::printf("vbr        : %#x (the firmware's own `movec %%a0,%%vbr` at 0x40000db6)\n", m.vbr());
		ot::Rtos rtos(m, ips, 264e6, frame);
		// --frame-profile and --coverage-window, cut at each frame interrupt the CPU takes. The hook reads the options
		// each time, so a --scenario child that names them (parseArgs at the fork) arms them from the fork on.
		rtos.setFrameHook([&](uint64_t _frame)
		{
			if(!frameProfile.empty())
			{
				if(m.frameProfile())
					m.frameMark(_frame, rtos.sample());
				else
					m.setFrameProfile(true, _frame, rtos.sample());	// the first frame taken opens the first row
			}
			if(csim)
			{
				double lo = 0.0, hi = 1e30;
				if(const char* w = std::getenv("OT_CACHE_WIN")) std::sscanf(w, "%lf:%lf", &lo, &hi);
				const double ms = rtos.ms();
				csim->on = ms >= lo && ms < hi;
				if(csim->on) ++csim->frames;
			}
			if(!coverageWindow.empty() && !coverage.empty())
			{
				double lo = 0.0, hi = 0.0;
				if(std::sscanf(coverageWindow.c_str(), "%lf:%lf", &lo, &hi) == 2)
				{
					const double ms = rtos.ms();
					m.setProfile(ms >= lo && ms < hi ? 1 : 0);
				}
			}
		});
		// --mkii: the far end of the panel UART answers as an MKII panel
		// (ot::MkiiPanel, periph.h): the loader handshake 0x4001f4dc and the
		// 0x7r report asked for by `74 00`. The loader version it reports is
		// the one the image carries (the long at 0x400d81a4), so the firmware
		// never starts a panel reflash.
		std::unique_ptr<ot::MkiiPanel> mkiiPanel;
		if(mkii)
		{
			const uint32_t off = 0x400d81a4 - ot::Machine::g_imageBase;
			const uint8_t ver = off + 4 <= img.size() ? img[off + 3] : 0;
			mkiiPanel = std::make_unique<ot::MkiiPanel>(rtos.uartA(), ver);
			rtos.uartA().setFarEnd([p = mkiiPanel.get()](uint8_t _b) { (*p)(_b); });
			std::printf("mkii       : the panel UART answers as an MKII panel (loader version %u)\n", ver);
		}
		if(bootLogo)
		{
			ot::Rtos::Quirks q;
			q.skipBootLogo = false;
			rtos.setQuirks(q);
		}
		// The card is attached BEFORE install, as route A attaches it before
		// `Rtos.install()`: its four memory maps have to be in place before
		// anything runs, and the boot's replayed writes must not start a
		// transfer on a window that is about to change owner.
		std::unique_ptr<ot::AtaCard> card;
		if(!cardImage.empty())
		{
			std::ifstream cf(cardImage, std::ios::binary);
			if(!cf)
			{
				std::printf("card       : %s could not be opened\n", cardImage.c_str());
				return 1;
			}
			std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(cf)),
				std::istreambuf_iterator<char>());
			card = std::make_unique<ot::AtaCard>(std::move(bytes));
			if(cardFailAfter >= 0) card->failWritesAfter(cardFailAfter);
			rtos.attachCard(*card);
			rtos.setAtaTrace(!ataTrace.empty());
			std::printf("card       : %s, %u sectors\n", cardImage.c_str(), card->totalSectors());
			if(cardRw)
			{
				// O19: the file IS the card from here on -- every sector the
				// firmware writes lands in it as the WRITE completes.
				if(!card->setWriteBack(cardImage))
				{
					std::printf("card rw    : %s could not be opened for writing\n", cardImage.c_str());
					return 1;
				}
				std::printf("card rw    : write-back on -- WRITE SECTORS go through to %s (O19)\n", cardImage.c_str());
			}
		}
		else if(cardRw)
		{
			std::printf("card rw    : --card-rw needs --card\n");
			return 2;
		}
		rtos.dspi().setRtcClock(rtcMode, rtcEpoch);
		if(rtcMode != ot::Dspi::RtcClock::Off || !rtc.empty())
		{
			// Silent in the default batch (its stdout is diffed byte for byte).
			if(rtcMode == ot::Dspi::RtcClock::Off)
				std::printf("rtc        : off (DSPI chip-select 2 is the loopback: the 2000-00-00 dialog)\n");
			else if(rtcMode == ot::Dspi::RtcClock::Host)
				std::printf("rtc        : host clock (DSPI chip-select 2, DS1390 registers, local time)\n");
			else
				std::printf("rtc        : pinned at %lld s since 1970 (UTC, frozen)\n", static_cast<long long>(rtcEpoch));
		}
		// The USB device controller, attached before install like the card
		// so the boot's replayed writes seed its registers. Without it the
		// window is the all-ones stub every gate was measured against.
		if(!usbHost.empty() || !usbNotify.empty())
		{
			usb = std::make_unique<ot::UsbDevice>(
				[&m](uint32_t a) { return m.read8(a); },
				[&m](uint32_t a, uint8_t v) { m.write8(a, v); });
			if(!usbHost.empty())
			{
				if(!usb->listen(usbHost))
				{
					std::printf("usb        : cannot listen on %s\n", usbHost.c_str());
					return 1;
				}
				usb->setBenchDeadline(std::chrono::steady_clock::now()
					+ std::chrono::milliseconds(static_cast<long long>(usbHoldMs)));
				if(usbFs)
					usb->command("speed fs", [](const std::string&) {});
				std::printf("usb        : device controller modelled; bench on %s (%s speed)\n", usbHost.c_str(), usbFs ? "full" : "high");
			}
			else
				std::printf("usb        : device controller modelled, no bench\n");
			rtos.attachUsb(*usb);
			if(!usbNotify.empty())
				rtos.setUsbNotify(usbNotify);
		}
		rtos.install();
		if(const auto r = rtos.spinRange(); r.second)
			std::printf("rtos       : main's park is detoured to %#x (a jmp at %#x): PCs in [%#x, %#x) count as the park; a borrowed call returns to the stock bras\n",
				r.first, ot::g_mainSpin - 6, r.first, r.second);
		rtos.setBlockLog(!blockLog.empty());
		if(!blockDump.empty())
			rtos.setBlockDump(blockDump);
		if(dspDrainPaced)
			rtos.setDspDrainPacing(true);
		if(dspPair && !frameTimer)
		{
			rtos.setFrameFromDsp(true);
			std::printf("frame edge : the DSP's bank word (core 0's host port outside a pull); --frame-timer restores the 16-sample timer\n");
		}
		std::ofstream edmaOut;
		if(!edmaLog.empty())
		{
			edmaOut.open(edmaLog);
			rtos.edma().setTransferHook([&](const uint32_t _ch, const bool _paced)
			{
				const auto& e = rtos.edma();
				char line[256];
				std::snprintf(line, sizeof line,
					"kick ch %2u %s sample %.1f saddr %08x attr %04x soff %d nbytes %08x slast %d daddr %08x doff %d citer %04x dlast %d biter %04x csr %04x\n",
					_ch, _paced ? "paced" : "burst", rtos.sample(),
					e.tcdField(_ch, 0, 4), e.tcdField(_ch, 4, 2), static_cast<int16_t>(e.tcdField(_ch, 6, 2)),	// O21: +4 is ATTR, +6 SOFF (the RM's order; the label was swapped)
					e.tcdField(_ch, 8, 4), static_cast<int32_t>(e.tcdField(_ch, 0xc, 4)), e.tcdField(_ch, 0x10, 4),
					static_cast<int16_t>(e.tcdField(_ch, 0x16, 2)), e.tcdField(_ch, 0x14, 2),
					static_cast<int32_t>(e.tcdField(_ch, 0x18, 4)), e.tcdField(_ch, 0x1c, 2), e.tcdField(_ch, 0x1e, 2));
				edmaOut << line;
			});
		}
		if(!watchRead.empty())
		{
			const auto comma = watchRead.find(',');
			const auto wa = static_cast<uint32_t>(std::strtoul(watchRead.c_str(), nullptr, 0));
			const auto wl = comma == std::string::npos ? 4u
				: static_cast<uint32_t>(std::strtoul(watchRead.c_str() + comma + 1, nullptr, 0));
			auto* const n = new int(0);
			m.addReadWatch(wa, wa + wl - 1, [n](const uint32_t _addr, const uint8_t _size, const uint32_t _val, const uint32_t _pc)
			{
				if(*n < 64)
					std::printf("   read%u 0x%08x -> 0x%0*x at pc 0x%08x\n", _size, _addr, _size * 2, _val, _pc);
				else if(*n == 64)
					std::printf("   ... (more reads not listed)\n");
				++*n;
			});
			std::printf("watch-read : %#x..%#x\n", wa, wa + wl - 1);
		}
		if(!watchMem.empty())
		{
			// ADDR,LEN[;ADDR,LEN...]: the watches stack (a lane and the DSP
			// record it feeds, in one run).
			size_t q = 0;
			while(q < watchMem.size())
			{
				auto e = watchMem.find(';', q); if(e == std::string::npos) e = watchMem.size();
				const auto one = watchMem.substr(q, e - q); q = e + 1;
				const auto comma = one.find(',');
				const auto wa = static_cast<uint32_t>(std::strtoul(one.c_str(), nullptr, 0));
				const auto wl = comma == std::string::npos ? 4u
					: static_cast<uint32_t>(std::strtoul(one.c_str() + comma + 1, nullptr, 0));
				rtos.watchMem(wa, wl);
				std::printf("watch-mem  : %#x..%#x\n", wa, wa + wl - 1);
			}
		}
		std::string foreignFile;
		if(!foreignWrites.empty())
		{
			// ADDR,LEN,FILE and --stock-code LO-HI;LO-HI...: every write into the
			// range from a PC outside stock's code goes to FILE at the end.
			const auto c1 = foreignWrites.find(','), c2 = foreignWrites.find(',', c1 + 1);
			const auto fa = static_cast<uint32_t>(std::strtoul(foreignWrites.c_str(), nullptr, 0));
			const auto fl = static_cast<uint32_t>(std::strtoul(foreignWrites.c_str() + c1 + 1, nullptr, 0));
			foreignFile = foreignWrites.substr(c2 + 1);
			std::vector<std::pair<uint32_t, uint32_t>> stock;
			size_t q = 0;
			while(q < stockCode.size())
			{
				auto e = stockCode.find(';', q); if(e == std::string::npos) e = stockCode.size();
				const auto one = stockCode.substr(q, e - q); q = e + 1;
				const auto dash = one.find('-');
				stock.emplace_back(static_cast<uint32_t>(std::strtoul(one.c_str(), nullptr, 0)),
					static_cast<uint32_t>(std::strtoul(one.c_str() + dash + 1, nullptr, 0)));
			}
			rtos.watchForeign(fa, fl, stock);
			std::printf("foreign    : %#x..%#x, %zu stock code range(s)\n", fa, fa + fl - 1, stock.size());
		}
		const auto rs = rtos.run(runMs);
		static const char* const g_rtosNames[] = {"GATE", "TIME", "FAULT", "ILLEGAL"};
		std::printf("rtos       : %s -- %s\n", g_rtosNames[static_cast<int>(rs)], rtos.why().c_str());
		std::printf("             %.2f ms, %zu tasks created, %zu dispatches, %zu ran, "
			"PIT0 fired %llu, %llu idle skips, seeded from %zu boot writes\n",
			rtos.ms(), rtos.created().size(), rtos.dispatches().size(), rtos.ran().size(),
			static_cast<unsigned long long>(rtos.pit0Fired()),
			static_cast<unsigned long long>(rtos.idleSkips()), rtos.seeded());
		std::printf("             DMA timers: DTIM1 (the LED countdown, 8.33 ms) fired %llu, DTIM2 (soft timers, 1 s) fired %llu; "
			"DTIM3 %s\n",
			static_cast<unsigned long long>(rtos.dtimFired(1)), static_cast<unsigned long long>(rtos.dtimFired(2)),
			rtos.quirks().skipBootLogo ? "reads 2.8 s ahead (the boot logo skipped; --boot-logo runs it)" : "counts from zero (the boot logo ran)");
		std::printf("frame      : %s -- %llu frame interrupt(s) taken, %llu eDMA transfer(s) started\n",
			frame ? "on" : "off (route A's default: main unmasks source 1 unconditionally)",
			static_cast<unsigned long long>(rtos.frameCount()),
			static_cast<unsigned long long>(rtos.edmaStarted()));
		std::vector<std::string> problems;
		const bool ok = rtos.gate(&problems);
		std::printf("M6a gate   : %s\n", ok ? "PASS" : "FAIL");
		for(const auto& p : problems)
			std::printf("   - %s\n", p.c_str());
		// THE MOUNT. Reaching the M6a gate is not enough: the card case runs
		// in the SYS task, so the machine has to be parked at main's spin
		// before the request can be posted, and then run on so SYS can do it.
		if(mount && card)
		{
			ot::Rtos::LoadResult load;
			{
				if(pcRing)
					rtos.armPcRing(4096, pcRing);
				const auto forces0 = rtos.forces();
				const auto disp0 = rtos.dispatches().size();
				m.setPeriphTrace(!periphTrace.empty());
				if(ataLatency >= 0.0)
					rtos.setAtaLatency(ataLatency);
				rtos.setNoPost(noPost);
				rtos.setLoadEarly(loadEarly);
				load = rtos.loadProjectLive(setName, projectName, loadMs, 3000.0, namesEarly);
				const auto& r = load;
				m.setPeriphTrace(false);
				std::printf("             card ready: %#x, LOAD PROJECT posted: %s, "
					"PART_PTR: %#x, %.1f ms emulated%s%s\n",
					r.ready, r.posted ? "yes" : "no", r.partPtr, r.ms,
					r.postWhy.empty() ? "" : " | post: ", r.postWhy.c_str());
				// ⚠️ PART_PTR reads bank A's blob base BEFORE any load, so it
				// is not on its own evidence that a project loaded (O7). The
				// bank the engine PARSED is: it comes from the write the
				// BANK= parse makes, and it is the number route A reports.
				std::printf("             names %s the mount; sys's media case %s before the name\n",
					namesEarly ? "BEFORE (--names-early: expect a second load)" : "after",
					r.mediaCaseSeen ? "ran" : "did NOT run");
				std::printf("             saved_bank: %d, final bank: %u%s\n",
					r.savedBank, r.finalBank,
					r.savedBank >= 0 && r.finalBank != static_cast<uint32_t>(r.savedBank)
						? "  (sys applied the engine's own reset-time 'select bank 0' "
						  "after the BANK= parse -- RTOS_FORK.md section 7)" : "");
				{
					static const char* const g_loadStop[] = {"GATE", "TIME", "FAULT", "ILLEGAL"};
					if(r.stop == ot::Rtos::Stop::Gate && noPost)
						std::printf("             load run ended: the power-up load done, the engine idle %.1f ms after the names (instruction %llu)\n",
							r.handledMs, static_cast<unsigned long long>(r.handledInstr));
					else if(r.stop == ot::Rtos::Stop::Gate)
						std::printf("             load run ended: LOAD PROJECT handled, %.1f ms after the post (instruction %llu)\n",
							r.handledMs, static_cast<unsigned long long>(r.handledInstr));
					else
						std::printf("             load run ended: %s%s%s%s\n",
							g_loadStop[static_cast<int>(r.stop)],
							r.stop == ot::Rtos::Stop::Time
								? (r.handlerEntered ? " -- LOAD PROJECT STILL RUNNING at the budget (raise --load-ms)"
												: " -- LOAD PROJECT never entered")
								: "",
							r.stopWhy.empty() ? "" : " -- ", r.stopWhy.c_str());
				}
				std::printf("             forces %llu, dispatches %zu over the load; now in %s at pc %#x\n",
					static_cast<unsigned long long>(rtos.forces() - forces0),
					rtos.dispatches().size() - disp0, ot::taskName(rtos.currentTcb()), m.pc());
				std::printf("             dispatch tail:\n");
				const auto& ds = rtos.dispatches();
				for(size_t i = ds.size() > 14 ? ds.size() - 14 : 0; i < ds.size(); ++i)
					std::printf("               [%9.1f] %-10s pc=%#x\n", ds[i].sample, ot::taskName(ds[i].tcb), ds[i].pc);
				{
					// Vectors by (vector, slot): how many times each was taken,
					// and the tail in order. A slot holding the kernel's
					// trampoline 0x40000d74 is an interrupt nobody claimed.
					std::map<std::pair<uint32_t, uint32_t>, uint64_t> byVec;
					for(const auto& k : rtos.acks())
						++byVec[{k.vector, k.slot}];
					std::printf("             vectors acknowledged (%zu):", rtos.acks().size());
					for(const auto& [key, cnt] : byVec)
						std::printf(" v%#x->%#x x%llu", key.first, key.second, static_cast<unsigned long long>(cnt));
					std::printf("\n             ack tail:\n");
					const auto& ks = rtos.acks();
					for(size_t i = ks.size() > 12 ? ks.size() - 12 : 0; i < ks.size(); ++i)
						std::printf("               [%9.1f] v%#04x lvl %u in %-10s at pc %#x -> slot %#x\n",
							ks[i].sample, ks[i].vector, ks[i].level, ot::taskName(ks[i].tcb), ks[i].pc, ks[i].slot);
				}
				if(pcRing && rtos.pcRingArmed())
				{
					const auto& ring = rtos.pcRing();
					const auto pos = rtos.pcRingPos();
					std::printf("             pc ring (last %zu of %zu instructions since the first ATA command):\n",
						std::min(ring.size(), pos), pos);
					const size_t n = std::min(ring.size(), pos);
					uint32_t last = 0; uint64_t runlen = 0;
					for(size_t i = 0; i < n; ++i)
					{
						const auto v = ring[(pos - n + i) % ring.size()];
						if(v == last) { ++runlen; continue; }
						if(runlen > 1) std::printf(" (x%llu)", static_cast<unsigned long long>(runlen));
						if(i) std::printf("\n");
						std::printf("               %#010x", v);
						last = v; runlen = 1;
					}
					if(runlen > 1) std::printf(" (x%llu)", static_cast<unsigned long long>(runlen));
					std::printf("\n");
				}
				if(!peeks.empty())
				{
					std::printf("             peek:");
					size_t p = 0;
					while(p < peeks.size())
					{
						auto q = peeks.find(',', p);
						if(q == std::string::npos) q = peeks.size();
						const auto addr = static_cast<uint32_t>(std::strtoul(peeks.substr(p, q - p).c_str(), nullptr, 16));
						std::printf(" [%#x]=%#x", addr, m.peek32(addr));
						p = q + 1;
					}
					std::printf("\n");
				}
				if(!periphTrace.empty())
				{
					std::ofstream t(periphTrace);
					for(const auto& e : m.periphTrace())
					{
						char line[64];
						std::snprintf(line, sizeof line, "%c %08x %u %08x %08x", e.kind == 'R' ? 'R' : 'W', e.addr, e.size, e.val, e.pc);
						t << line << '\n';
					}
					std::printf("             periph trace: %s (%zu accesses)\n", periphTrace.c_str(), m.periphTrace().size());
				}
			}
			size_t reads = 0, identifies = 0;
			for(const auto& e : card->log())
			{
				if(e.what == "READ")
					++reads;
				else if(e.what == "IDENTIFY")
					++identifies;
			}
			std::printf("             ATA interrupts taken: %llu; line still asserted: %s\n",
				static_cast<unsigned long long>(rtos.ataInterrupts()),
				rtos.ataLineAsserted() ? "YES" : "no");
			std::printf("             %zu ATA command(s): %zu IDENTIFY, %zu READ, "
				"%llu sector(s) read, %llu written\n",
				card->log().size(), identifies, reads,
				static_cast<unsigned long long>(card->sectorsRead()),
				static_cast<unsigned long long>(card->sectorsWritten()));
			if(!ataTrace.empty())
			{
				std::ofstream t(ataTrace);
				for(const auto& l : rtos.ataTrace())
					t << l << '\n';
				std::printf("             ATA trace: %s (%zu accesses)\n", ataTrace.c_str(), rtos.ataTrace().size());
			}
			// The whole command sequence, in route A's own log order, so the
			// two can be diffed: the FIRST divergence names the defect.
			if(!cmdLog.empty())
			{
				std::ofstream t(cmdLog);
				size_t n = 0;
				for(const auto& e : card->log())
				{
					char line[160];
					// ⚠️ THE FIRST FIELD GROUP MUST STAY BYTE-COMPATIBLE with route
					// A's dump, because diffing the two logs is what proved
					// the port's first 1,407 commands were route A's (O7).
					// Everything O7b needs goes after a `|`, so
					// `cut -d'|' -f1` still reproduces the old form exactly.
					std::snprintf(line, sizeof line, "%s %u %u | #%zu pc %#010x %s",
						e.what.c_str(), e.lba, e.count, n++, e.pc, ot::taskName(e.tcb));
					t << line << '\n';
				}
				std::printf("             cmd log: %s (%zu commands)\n",
					cmdLog.c_str(), card->log().size());
			}
			for(size_t i = 0; i < card->log().size() && i < 12; ++i)
				std::printf("             %-16s lba %-8u count %u\n", card->log()[i].what.c_str(),
					card->log()[i].lba, card->log()[i].count);

			// -- a routine called as main, after the load ------------------
			// -- scenarios: the loaded machine, forked -----------------------
			// Every child starts from this exact state (the process image is
			// the snapshot) and runs the rest of main with its own post-load
			// options; the parent waits and returns the worst exit status.
			if(!scenarios.empty())
			{
				std::fflush(stdout);
				std::fflush(stderr);
				rtos.flushBlockDump();		// or every child writes the buffered blocks again
				size_t mine = scenarios.size();		// scenarios.size() = the parent
				std::vector<std::pair<pid_t, size_t>> running;
				std::vector<int> status(scenarios.size(), -1);
				const auto reapOne = [&]
				{
					int st = 0;
					const pid_t done = ::wait(&st);
					for(size_t r = 0; r < running.size(); ++r)
						if(running[r].first == done)
						{
							status[running[r].second] = WIFEXITED(st) ? WEXITSTATUS(st) : 128 + (WIFSIGNALED(st) ? WTERMSIG(st) : 0);
							running.erase(running.begin() + static_cast<std::ptrdiff_t>(r));
							break;
						}
				};
				for(size_t k = 0; k < scenarios.size(); ++k)
				{
					while(running.size() >= static_cast<size_t>(scenarioJobs))
						reapOne();
					const pid_t pid = ::fork();
					if(pid == 0)
					{
						mine = k;
						break;
					}
					if(pid < 0)
					{
						std::printf("scenario   : fork failed for %zu: %s\n", k, std::strerror(errno));
						status[k] = 127;
						continue;
					}
					running.emplace_back(pid, k);
				}
				if(mine == scenarios.size())
				{
					while(!running.empty())
						reapOne();
					int worst = 0;
					for(size_t k = 0; k < scenarios.size(); ++k)
					{
						std::printf("scenario   : %zu exit %d -- %s\n", k, status[k], scenarios[k].substr(0, scenarios[k].find(' ')).c_str());
						worst = std::max(worst, status[k]);
					}
					std::fflush(stdout);
					return worst;
				}
				// The child: its own log, its own post-load options.
				std::istringstream is(scenarios[mine]);
				std::vector<std::string> toks{"ot_emu"};
				for(std::string w; is >> w;)
					toks.push_back(w);
				if(toks.size() < 2)
					::_exit(2);
				if(!std::freopen(toks[1].c_str(), "w", stdout))
					::_exit(2);
				::dup2(::fileno(stdout), 2);
				std::vector<char*> av;
				av.push_back(toks[0].data());
				for(size_t w = 2; w < toks.size(); ++w)
					av.push_back(toks[w].data());
				// The block dump is one stream opened at boot, its file offset
				// shared by every child: only a scenario that names the same
				// --block-dump path keeps writing it; the others close their copy.
				const std::string bootBlockDump = blockDump;
				blockDump.clear();
				const std::string bootWatchPc = watchPc, bootDspPcWatch = dspPcWatch;
				if(!parseArgs(static_cast<int>(av.size()), av.data()))
					::_exit(2);
				// The two PC watches are armed before the boot; a child that names one arms it here, from the
				// fork on (16 Nov 2026: until then a child's --watch-pc or --dsp-pcwatch was parsed and never armed,
				// and its report read 0 hits). The hits the parent took before the fork stay in a --watch-pc list.
				if(watchPc != bootWatchPc)
				{
					std::vector<uint32_t> addrs;
					for(size_t q = 0; q < watchPc.size();)
					{
						auto e = watchPc.find(',', q);
						if(e == std::string::npos) e = watchPc.size();
						addrs.push_back(static_cast<uint32_t>(std::strtoul(watchPc.substr(q, e - q).c_str(), nullptr, 0)));
						q = e + 1;
					}
					m.watchPc(addrs);
					std::printf("scenario   : --watch-pc %s armed at the fork\n", watchPc.c_str());
				}
				if(dspPair && dspPcWatch != bootDspPcWatch && !dspPcWatch.empty())
				{
					int core = 0; unsigned pc = 0; unsigned long long from = 0;
					if(std::sscanf(dspPcWatch.c_str(), "%d:%x:%llu", &core, &pc, &from) >= 2)
					{
						dspPair->setPcWatch(core, pc, from);
						std::printf("scenario   : --dsp-pcwatch %s armed at the fork\n", dspPcWatch.c_str());
					}
				}
				if(blockDump.empty() || blockDump != bootBlockDump)
					rtos.closeBlockDump();
				// The card was built before the fork; a child's --card-fail-after applies here.
				if(card && cardFailAfter >= 0)
					card->failWritesAfter(cardFailAfter);

				if(dspPair)
				{
					std::vector<std::pair<uint8_t*, size_t>> ranges;
					dspPair->memoryRanges(ranges);
					std::string why;
					const auto u0 = std::chrono::steady_clock::now();
					size_t bytes = 0;
					for(const auto& r : ranges) bytes += r.second;
					const bool unshared = unshareRanges(ranges, why);
					std::printf("scenario   : DSP memory unshared (%zu MB of address range) in %.0f ms\n", bytes >> 20,
						std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - u0).count());
					if(!unshared)
					{
						std::printf("scenario   : cannot unshare the DSP memory after the fork: %s\n", why.c_str());
						std::fflush(stdout);
						::_exit(3);
					}
				}
				std::printf("scenario   : %zu of %zu, forked from the loaded machine: %s\n", mine, scenarios.size(), scenarios[mine].c_str());
			}

			// The port has no panel: a menu action (Part Reload, a kit
			// reload) is reached by calling its handler from main's spin
			// with the stack a `pea arg; jsr` would leave, on the loaded
			// project. An `illegal` on the way is reported with the
			// registers the unit's exception screen shows (ADDR = PPC, D0).
			const auto pokeBytes = [&m](const std::string& _spec, const char* _when)
			{
				size_t q = 0;
				while(q < _spec.size())
				{
					auto e = _spec.find(';', q); if(e == std::string::npos) e = _spec.size();
					const auto one = _spec.substr(q, e - q); q = e + 1;
					const auto eq = one.find('='); if(eq == std::string::npos) continue;
					const auto addr = static_cast<uint32_t>(std::strtoul(one.c_str(), nullptr, 0));
					const auto val = static_cast<uint32_t>(std::strtoul(one.c_str() + eq + 1, nullptr, 0));
					m.write8(addr, static_cast<uint8_t>(val));
					std::printf("poke       : %#x <- %#x (%s)\n", addr, val, _when);
				}
			};
			// "addr,len=path[;...]": ColdFire memory ranges, raw bytes, to files
			// (the --mem-dump writer at the very end, and a --step dump).
			const auto dumpRanges = [&m](const std::string& _spec)
			{
				size_t q = 0;
				while(q < _spec.size())
				{
					auto e = _spec.find(';', q);
					if(e == std::string::npos) e = _spec.size();
					const auto spec = _spec.substr(q, e - q);
					q = e + 1;
					const auto eq = spec.find('=');
					if(eq == std::string::npos)
						continue;
					const auto range = spec.substr(0, eq);
					const auto path = spec.substr(eq + 1);
					const auto comma = range.find(',');
					if(comma == std::string::npos)
						continue;
					const auto addr = static_cast<uint32_t>(std::strtoul(range.c_str(), nullptr, 0));
					const auto len = static_cast<uint32_t>(std::strtoul(range.c_str() + comma + 1, nullptr, 0));
					std::vector<uint8_t> buf(len);
					for(uint32_t k = 0; k < len; ++k)
						buf[k] = m.read8(addr + k);
					std::ofstream f(path, std::ios::binary);
					f.write(reinterpret_cast<const char*>(buf.data()), static_cast<std::streamsize>(buf.size()));
					std::printf("mem dump   : %#x..%#x (%u bytes) -> %s\n", addr, addr + len - 1, len, path.c_str());
				}
			};
			pokeBytes(pokeEarly, "before the call");
			const auto doCallSpec = [&](const std::string& _callSpec)
			{
				std::vector<uint32_t> args;
				size_t q = 0;
				uint32_t target = 0;
				while(q <= _callSpec.size())
				{
					auto e = _callSpec.find(',', q); if(e == std::string::npos) e = _callSpec.size();
					const auto v = static_cast<uint32_t>(std::strtoul(_callSpec.substr(q, e - q).c_str(), nullptr, 0));
					if(q == 0) target = v; else args.push_back(v);
					q = e + 1;
				}
				uint32_t d0 = 0;
				const auto sp0 = m.getA7();
				const bool ok = rtos.callAsMain(target, args, d0, 200000000);
				if(ok)
					std::printf("call       : %#x(%zu arg%s) returned, d0 = %#x\n",
						target, args.size(), args.size() == 1 ? "" : "s", d0);
				else
					std::printf("call       : %#x(%zu arg%s) DID NOT RETURN -- %s; D0 %#x SP %#x (was %#x)\n",
						target, args.size(), args.size() == 1 ? "" : "s", rtos.why().c_str(),
						m.getD0(), m.getA7(), sp0);	// the address is in why() (PPC has moved on to the exception vector)
			};
			const auto doCall = [&]() { doCallSpec(callSpec); };
			// A --step: "FRAME:kind:spec" -> (frame or -1, kind, spec).
			struct Step { int frame; std::string kind, spec; };
			std::vector<Step> parsedSteps;
			for(const auto& s : steps)
			{
				const auto c1 = s.find(':');
				const auto c2 = c1 == std::string::npos ? c1 : s.find(':', c1 + 1);
				if(c2 == std::string::npos)
				{
					std::printf("step       : malformed '%s' (want FRAME:call|poke|dump:spec)\n", s.c_str());
					continue;
				}
				const auto f = s.substr(0, c1);
				parsedSteps.push_back({f == "-" || f.empty() ? -1 : std::atoi(f.c_str()), s.substr(c1 + 1, c2 - c1 - 1), s.substr(c2 + 1)});
			}
			const auto runStep = [&](const Step& _s, const char* _when)
			{
				if(_s.kind == "call")
				{
					std::printf("step       : call %s (%s)\n", _s.spec.c_str(), _when);
					doCallSpec(_s.spec);
				}
				else if(_s.kind == "poke")
					pokeBytes(_s.spec, _when);
				else if(_s.kind == "dump")
					dumpRanges(_s.spec);
				else
					std::printf("step       : unknown kind '%s'\n", _s.kind.c_str());
			};
			if(!callSpec.empty() && callAt < 0)
				doCall();
			for(const auto& s : parsedSteps)
				if(s.frame < 0)
					runStep(s, "after the load");

			// -- live input: the panel link and MIDI IN from a FIFO ------------
			// The poll runs every 256 stepped or skipped instructions and reads
			// the FIFO at most every 10 ms of wall time; a line is applied the
			// moment it is complete. Key rows are kept here: the parser
			// diffs each row against its last state, so a key is sent as its
			// whole row with the bit set or cleared.
			struct Live
			{
				int fd = -1;
				std::string buf;
				uint8_t rows[8] = {};
				bool quit = false;
				uint64_t events = 0;
				std::chrono::steady_clock::time_point last = std::chrono::steady_clock::now();
			} live;
			auto liveLine = [&](const std::string& _line)
			{
				std::istringstream is(_line);
				std::string what; is >> what;
				if(what.empty() || what[0] == '#')
					return;
				++live.events;
				if(what == "quit")
					live.quit = true;
				else if(what == "key")
				{
					std::string code, edge; is >> code >> edge;
					const auto k = static_cast<uint32_t>(std::strtoul(code.c_str(), nullptr, 0)) & 0x3f;
					const auto bit = static_cast<uint8_t>(1u << (k & 7));
					auto& row = live.rows[k >> 3];
					row = edge == "down" ? static_cast<uint8_t>(row | bit) : static_cast<uint8_t>(row & ~bit);
					rtos.panelIn({static_cast<uint8_t>(0x20 | (k >> 3)), row});
				}
				else if(what == "enc")
				{
					int n = 0, d = 0; is >> n >> d;
					rtos.panelIn({static_cast<uint8_t>(0x30 | (n & 15)), static_cast<uint8_t>(d)});
				}
				else if(what == "pot")
				{
					int v = 0; is >> v;
					rtos.panelIn({0x40, static_cast<uint8_t>(v)});
				}
				else if(what == "midi")
				{
					std::vector<uint8_t> bytes;
					std::string hex;
					while(is >> hex)
						bytes.push_back(static_cast<uint8_t>(std::strtoul(hex.c_str(), nullptr, 16)));
					rtos.midiIn(bytes);
				}
				else if(what == "audio")
				{
					std::string act; is >> act;
					if(act == "start" && dspPair)
					{
						dspPair->startAudioInputNow();
						std::printf("audio in   : started by the live script at frame %llu\n", static_cast<unsigned long long>(rtos.frameCount()));
					}
					else
						std::printf("live       : unknown line '%s' (audio start, with --dsp)\n", _line.c_str());
				}
				else if(what == "poke")
				{
					std::string spec; is >> spec;			// as --poke: "addr=byte[;...]"
					pokeBytes(spec, "live");
				}
				else
					std::printf("live       : unknown line '%s'\n", _line.c_str());
			};
			if(!livePath.empty())
			{
				live.fd = ::open(livePath.c_str(), O_RDONLY | O_NONBLOCK);
				if(live.fd < 0)
				{
					std::printf("live       : cannot open %s\n", livePath.c_str());
					return 1;
				}
				std::printf("live       : reading panel events from %s (panel link %#x, receive interrupt %s)\n",
					livePath.c_str(), ot::g_uartA, (rtos.panelImr() & 2) ? "ENABLED" : "DISABLED");
			}
			if(!livePath.empty() || !lcd.empty())
				rtos.setPoll([&]
				{
					const auto now = std::chrono::steady_clock::now();
					if(!lcd.empty() && lcdDirty && now - lcdLastWall >= std::chrono::milliseconds(30))
						lcdFlush();
					if(live.fd < 0 || now - live.last < std::chrono::milliseconds(10))
						return;
					live.last = now;
					char tmp[512];
					for(;;)
					{
						const auto n = ::read(live.fd, tmp, sizeof tmp);
						if(n <= 0)
							break;
						live.buf.append(tmp, static_cast<size_t>(n));
					}
					size_t nl;
					while((nl = live.buf.find('\n')) != std::string::npos)
					{
						liveLine(live.buf.substr(0, nl));
						live.buf.erase(0, nl + 1);
					}
				}, 256);
			if(!liveScript.empty() && !sequencer)
			{
				// A panel script at emulated times: the frame engine runs and
				// each line is applied when the frame count reaches its time.
				rtos.setFrame(true);
				pokeBytes(pokeAfterLoad, "after the load");
				std::ifstream in(liveScript);
				if(!in)
				{
					std::printf("live script: cannot open %s\n", liveScript.c_str());
					return 1;
				}
				const auto f0 = rtos.frameCount();
				if(pcRing)
					rtos.armPcRingNow(pcRing);
				std::string line;
				size_t n = 0;
				// Where the ColdFire is when a live script's frames stop (the DSP waits on a
				// frame the CPU never takes): PC and SR always -- a read, nothing changes;
				// with OT_STALL_CPU=1 also its next 64 PCs, single-stepped (that moves the
				// machine, so a --mem-dump after it reads 64 instructions later).
				// TRAPS.md trap-first-sector-irq: a loop at 0x4001551e with the mask at 5.
				const auto stallCpu = [&]
				{
					std::printf("stall cpu  : pc=%08x sr=%04x after %llu instructions\n", m.pc(), static_cast<unsigned>(m.sr()),
						static_cast<unsigned long long>(m.instructions()));
					if(const char* e = std::getenv("OT_STALL_CPU"); e && *e && *e != '0')
					{
						std::printf("stall steps:");
						for(int k = 0; k < 64; ++k) { m.step(); std::printf(" %08x", m.pc()); }
						std::printf("\n");
					}
				};
				bool early = false;
				// MIDI OUT with the frame each byte was first seen at (frames since the
				// script start), checked at every event of the run: --midi-out FILE.frames
				std::vector<std::pair<uint64_t, size_t>> txMarks;
				size_t txSeen = rtos.serialTx0().size();
				const auto txMark = [&]
				{
					const auto sz = rtos.serialTx0().size();
					if(sz != txSeen)
					{
						txMarks.emplace_back(rtos.frameCount() - f0, txSeen);
						txSeen = sz;
					}
				};
				// "<ms> wait ADDR HEXBYTES eq|ne|chg CAP_MS": at <ms> (plus the shift so far) run until
				// the bytes at ADDR are (eq), are not (ne) HEXBYTES, or differ from what they were
				// when the wait began (chg; HEXBYTES only gives the length), at most CAP_MS more; the
				// lines after it keep their times as if the wait had taken its whole cap, so a wait
				// that ends early pulls them forward by what it saved (shiftMs). A wait that
				// reaches its cap prints "WAIT TIMEOUT" and the script goes on.
				double shiftMs = 0;
				size_t timeouts = 0;
				const auto msFrames = [](double _ms) { return static_cast<uint64_t>(_ms / 1000.0 * ot::g_sampleHz / ot::g_framePeriod); };
				while(std::getline(in, line) && !live.quit)
				{
					std::istringstream is(line);
					double ms = 0;
					if(!(is >> ms))
						continue;
					std::string rest;
					std::getline(is, rest);
					ms += shiftMs;
					const auto at = f0 + msFrames(ms);
					if(rest.compare(0, 6, " wait ") == 0)
					{
						std::istringstream ws(rest.substr(6));
						std::string addrS, hex, op; double cap = 0;
						ws >> addrS >> hex >> op >> cap;
						const auto addr = static_cast<uint32_t>(std::strtoul(addrS.c_str(), nullptr, 0));
						std::vector<uint8_t> want;
						for(size_t i = 0; i + 1 < hex.size(); i += 2)
							want.push_back(static_cast<uint8_t>(std::strtoul(hex.substr(i, 2).c_str(), nullptr, 16)));
						const bool wantEq = op == "eq";		// ne and chg wait for the bytes to differ
						if(op == "chg")			// the bytes differ from what they were when the wait began
							for(size_t i = 0; i < want.size(); ++i)
								want[i] = m.read8(addr + static_cast<uint32_t>(i));
						const auto holds = [&]
						{
							bool eq = true;
							for(size_t i = 0; i < want.size(); ++i)
								eq = eq && m.read8(addr + static_cast<uint32_t>(i)) == want[i];
							return eq == wantEq;
						};
						if(rtos.runUntil(ms * 5 + 60000.0, [&] { txMark(); return rtos.frameCount() >= at; }, ot::Rtos::Changes::OnEvent) != ot::Rtos::Stop::Gate)
						{
							std::printf("live script: stopped before %.0f ms -- %s\n", ms, rtos.why().c_str());
							stallCpu();
							early = true;
							break;
						}
						const auto end = rtos.frameCount() + msFrames(cap);
						if(rtos.runUntil((ms + cap) * 5 + 60000.0, [&] { txMark(); return holds() || rtos.frameCount() >= end; }, ot::Rtos::Changes::OnEvent) != ot::Rtos::Stop::Gate)
						{
							std::printf("live script: stopped in a wait at %.0f ms -- %s\n", ms, rtos.why().c_str());
							stallCpu();
							early = true;
							break;
						}
						const double waited = static_cast<double>(rtos.frameCount() - at) * ot::g_framePeriod / ot::g_sampleHz * 1000.0;
						if(holds())
						{
							std::printf("live script: wait %s %s %s met after %.0f ms (cap %.0f)\n", addrS.c_str(), hex.c_str(), op.c_str(), waited, cap);
							shiftMs -= cap - waited;
						}
						else
						{
							std::printf("live script: WAIT TIMEOUT %s %s %s after %.0f ms\n", addrS.c_str(), hex.c_str(), op.c_str(), cap);
							++timeouts;
						}
						++n;
						continue;
					}
					if(rtos.runUntil(ms * 5 + 60000.0, [&] { txMark(); return rtos.frameCount() >= at; }, ot::Rtos::Changes::OnEvent) != ot::Rtos::Stop::Gate)
					{
						std::printf("live script: stopped before %.0f ms -- %s\n", ms, rtos.why().c_str());
						stallCpu();
						early = true;
						break;
					}
					liveLine(rest);
					++n;
				}
				if(timeouts)
					std::printf("live script: WAIT TIMEOUT x%zu\n", timeouts);
				std::printf("live script: %zu line(s) from %s over %llu frames, ended %s -- %s\n", n, liveScript.c_str(),
					static_cast<unsigned long long>(rtos.frameCount() - f0), early ? "early" : (live.quit ? "on quit" : "at the end"),
					rtos.why().c_str());
				if(!midiOut.empty())
				{
					// MIDI OUT as the firmware wrote it over the live script (CC FEEDBACK's stream, stock's knob echo)
					const auto& tx = rtos.serialTx0();
					std::ofstream f(midiOut, std::ios::binary);
					f.write(reinterpret_cast<const char*>(tx.data()), static_cast<std::streamsize>(tx.size()));
					std::printf("midi out   : %zu byte(s) on UART0 -> %s\n", tx.size(), midiOut.c_str());
					txMark();
					std::ofstream fl(midiOut + ".frames");
					for(size_t i = 0; i < txMarks.size(); ++i)
					{
						const auto end = i + 1 < txMarks.size() ? txMarks[i + 1].second : tx.size();
						fl << txMarks[i].first;
						for(auto k = txMarks[i].second; k < end; ++k)
						{
							char h[4];
							std::snprintf(h, sizeof h, " %02x", tx[k]);
							fl << h;
						}
						fl << "\n";
					}
				}
				if(pcRing && rtos.pcRingArmed())
				{
					const auto& ring = rtos.pcRing();
					const auto pos = rtos.pcRingPos();
					const size_t k = std::min(ring.size(), pos);
					std::printf("             pc ring (last %zu of %zu instructions since the script start):\n", k, pos);
					for(size_t i = 0; i < k; ++i)
						std::printf("               %#010x\n", ring[(pos - k + i) % ring.size()]);
				}
			}
			else if(!livePath.empty() && !sequencer)
			{
				// The transport is the user's: PLAY is a key. The frame engine
				// runs from here, as on the unit after boot.
				rtos.setFrame(true);
				// SET MAIN LEVEL where --interactive posts it (after the load,
				// before anything plays): without it the gain table 0x80003c60
				// is zero and every voice renders silent (O9b).
				if(mainLevel >= 0)
				{
					const auto g = rtos.setMainLevelLive(static_cast<uint32_t>(mainLevel));
					std::printf("main level : sys command %u posted with %d -> gain table[0] = %#x%s (bit 0 of 0x8000004a = %u)\n",
						ot::g_setMainLevelCase, mainLevel, g, g ? "" : " -- NOT FILLED", m.read8(0x8000004a) & 1);
				}
				pokeBytes(pokeAfterLoad, "after the load");
				std::printf("live       : running until 'quit' (transport stopped; PLAY is key 0x%02x on your panel)\n", 0x3f);
				const auto rs = rtos.runUntil(1e15, [&] { return live.quit; }, ot::Rtos::Changes::OnEvent);	// the live poll wakes
				std::printf("live       : %llu event(s), %zu panel byte(s) still queued, ended %s -- %s\n", static_cast<unsigned long long>(live.events),
					rtos.panelPending(), rs == ot::Rtos::Stop::Gate ? "on quit" : "early", rtos.why().c_str());
			}

			// -- M6c: the sequencer, for real (milestone O6) -----------------
			// Route A's `--sequencer` branch, step for step. The order is
			// load-bearing and every step of it is compensation or detour that
			// route A documents: the bank switch and the sequencer re-select
			// compensate for an emulator ordering defect (the unit comes up on
			// the saved bank and plays it), and the transport start is the
			// "M5 detour" RTOS_FORK.md §5 allows for M6c.
			if(sequencer)
			{
				const int bank = bankOverride >= 0 ? bankOverride : load.savedBank;
				uint32_t finalBank = load.finalBank;
				if(bank >= 0 && finalBank != static_cast<uint32_t>(bank))
					finalBank = rtos.selectBankLive(static_cast<uint32_t>(bank));
				if(mainLevel >= 0)
				{
					const auto g = rtos.setMainLevelLive(static_cast<uint32_t>(mainLevel));
					std::printf("main level : sys command %u posted with %d -> gain table[0] = %#x%s (bit 0 of 0x8000004a = %u)\n",
						ot::g_setMainLevelCase, mainLevel, g, g ? "" : " -- NOT FILLED", m.read8(0x8000004a) & 1);
				}
				const auto pattern = m.peek32(ot::g_curPattern) >> 24;
				const auto seq = rtos.seqSelectLive(finalBank, pattern);
				if(internalClock)
					std::printf("midi byte  : %#04x -> clock receive cleared\n", rtos.internalClock());
				// The frame clock and the exact instruction clock come on
				// HERE, after the boot and the load, exactly as route A turns
				// them on: on hardware the frame exchange runs from boot, and
				// nothing the trig test reads depends on it having done so.
				rtos.setFrame(true);
				// O14: the sentence above was true for the trig tests and FALSE
				// for a recorder armed on step 1: with the DSP started cold at
				// the same instant as the transport, the core-1 read-back the
				// recorder mixes from is zero for its first ~9 frames, and the
				// recorder keeps that silence as the buffer's first ~96
				// samples -- replayed at every retrigger as RTOS_FORK
				// 10.43-10.46's "retrigger gap". Hardware's DSP has been
				// exchanging frames since boot. --pre-roll runs the frame
				// engine N frames before play; the default (0) keeps every
				// earlier report bit-identical.
				// --midi: "pre <hex bytes>" lines go in here, with the frame
				// engine running and the transport stopped (a program change
				// while stopped switches the bank and pattern at once; while
				// playing it waits for the pattern's end), then main gets
				// 200 ms to digest them. Numbered lines follow below.
				struct MidiEvent { bool pre; uint64_t frame; std::vector<uint8_t> bytes; };
				std::vector<MidiEvent> midiEvents;
				if(!midiFile.empty())
				{
					std::ifstream mf(midiFile);
					std::string line;
					while(std::getline(mf, line))
					{
						if(line.empty() || line[0] == '#')
							continue;
						std::istringstream is(line);
						std::string when; is >> when;
						MidiEvent ev{when == "pre", when == "pre" ? 0 : std::strtoull(when.c_str(), nullptr, 10), {}};
						std::string hex;
						while(is >> hex)
							ev.bytes.push_back(static_cast<uint8_t>(std::strtoul(hex.c_str(), nullptr, 16)));
						midiEvents.push_back(std::move(ev));
					}
					size_t pre = 0, nbytes = 0;
					for(const auto& ev : midiEvents) { pre += ev.pre; nbytes += ev.bytes.size(); }
					std::printf("midi in    : %s, %zu event(s) (%zu before the transport start), %zu byte(s) onto UART0 (%#x); receive interrupt %s\n",
						midiFile.c_str(), midiEvents.size(), pre, nbytes, ot::g_uart0, (rtos.midiImr() & 2) ? "ENABLED" : "DISABLED");
					bool any = false;
					for(const auto& ev : midiEvents)
						if(ev.pre) { rtos.midiIn(ev.bytes); any = true; }
					if(any)
						rtos.runUntil(200.0, [&] { return false; }, ot::Rtos::Changes::OnEvent);
				}
				if(preRoll > 0)
				{
					const auto f0 = rtos.frameCount();
					// O15e: the frame count moves only in the ack hook, which
					// wakes the burst loop -- an event condition.
					const auto rsp = rtos.runUntil(preRoll * ot::g_framePeriod / ot::g_sampleHz * 1000.0 * 5 + 2000.0,
						[&] { return rtos.frameCount() >= f0 + static_cast<uint64_t>(preRoll); }, ot::Rtos::Changes::OnEvent);
					std::printf("pre-roll   : %llu frame(s) of the frame engine before the transport start (%s)\n",
						static_cast<unsigned long long>(rtos.frameCount() - f0),
						rsp == ot::Rtos::Stop::Gate ? "REACHED" : rtos.why().c_str());
				}
				for(const auto& c : parseCalls(callBeforePlay, false))
				{
					// The pre-roll stops the instant the last frame's
					// interrupt is taken, never at main's spin, so
					// callAsMain's own guard refused every call here
					// whenever --pre-roll was given (measured 12 Sep 2026 on
					// crosscheck). Run to the spin first; a no-op when the
					// PC is already there.
					rtos.runToMainSpin(1000.0);
					uint32_t d0 = 0;
					const bool ok = rtos.callAsMain(c.addr, {c.arg}, d0, 200000000);
					std::printf("call       : %#x(%#x) before play -> %s, d0 %#x\n", c.addr, c.arg,
						ok ? "returned" : rtos.why().c_str(), d0);
				}
				pokeBytes(pokeBeforePlay, "before play");
				if(!rtos.startTransportLive())
					std::printf("transport  : FAILED -- %s\n", rtos.why().c_str());
				if(pokeTrig)
					std::printf("poke trig  : track 1 step %d -> mask byte 7 = %#04x\n",
						pokeTrig, rtos.pokeTrig(static_cast<uint32_t>(pokeTrig)));
				pokeBytes(pokeAfterLoad, "after the load");
				rtos.installTrigLog();
				if(!coverage.empty() && coverageWindow.empty())
					m.setProfile(1);		// every PC from here: the coverage of the frames phase (a window: the frame hook)
				// Frame 0 = the first frame delivered after the transport
				// start returned, which is what the cold tool calls frame 0:
				// the two reports compare directly.
				const auto frame0 = rtos.frameCount() + 1;
				const auto midiTx0 = rtos.serialTx0().size();	// MIDI OUT bytes before the transport start
				const auto ticks0 = rtos.ticks();
				const auto ackTail = rtos.acks().size();
				if(pcRing)
					rtos.armPcRingNow(pcRing);
				const auto target = frame0 + static_cast<uint64_t>(frames);
				const auto budgetMs = frames * ot::g_framePeriod / ot::g_sampleHz * 1000.0 * 5 + 2000.0;
				// Timed actions while the sequencer runs -- a panel edit
				// (--call-at) or MIDI IN bytes (--midi): the frame engine
				// keeps going underneath them, as on the unit.
				struct Action { uint64_t frame; bool call; std::vector<uint8_t> bytes; int step = -1; uint32_t addr = 0, arg = 0; bool at = false; };
				std::vector<Action> actions;
				if(!callSpec.empty() && callAt >= 0)
					actions.push_back({static_cast<uint64_t>(callAt), true, {}});
				for(size_t k = 0; k < parsedSteps.size(); ++k)
					if(parsedSteps[k].frame >= 0)
						actions.push_back({static_cast<uint64_t>(parsedSteps[k].frame), false, {}, static_cast<int>(k)});
				for(const auto& ev : midiEvents)
					if(!ev.pre)
						actions.push_back({ev.frame, false, ev.bytes});
				for(const auto& c : parseCalls(atFrames, true))
					actions.push_back({c.frame, false, {}, -1, c.addr, c.arg, true});
				std::stable_sort(actions.begin(), actions.end(), [](const Action& x, const Action& y) { return x.frame < y.frame; });
				// MIDI OUT (UART0) and the panel wire (UART A) with the frame each byte was first seen at
				// (frames since the transport start), checked at every event of the run: FILE.frames
				std::vector<std::pair<uint64_t, size_t>> seqMark0, seqMarkA;
				size_t seqSeen0 = rtos.serialTx0().size(), seqSeenA = rtos.serialTxA().size();
				const auto seqMark = [&]
				{
					const auto z = rtos.serialTx0().size();
					if(z != seqSeen0)
					{
						seqMark0.emplace_back(rtos.frameCount() - frame0, seqSeen0);
						seqSeen0 = z;
					}
					const auto a = rtos.serialTxA().size();
					if(a != seqSeenA)
					{
						seqMarkA.emplace_back(rtos.frameCount() - frame0, seqSeenA);
						seqSeenA = a;
					}
				};
				for(const auto& act : actions)
				{
					const auto at = frame0 + act.frame;
					rtos.runUntil(budgetMs, [&] { seqMark(); return rtos.frameCount() >= at; }, ot::Rtos::Changes::OnEvent);	// O15e: the ack hook wakes
					if(act.at)
					{
						const bool spun = rtos.runToMainSpin(1000.0) == ot::Rtos::Stop::Gate;
						uint32_t d0 = 0;
						const bool ok = spun && rtos.callAsMain(act.addr, {act.arg}, d0, 200000000);
						std::printf("call       : %#x(%#x) at frame %llu -> %s, d0 %#x\n", act.addr, act.arg,
							static_cast<unsigned long long>(rtos.frameCount() - frame0),
							ok ? "returned" : rtos.why().c_str(), d0);
					}
					else if(act.step >= 0)
					{
						const auto& s = parsedSteps[static_cast<size_t>(act.step)];
						char when[64];
						std::snprintf(when, sizeof when, "frame %d after the transport start", s.frame);
						if(s.kind != "call" || rtos.runToMainSpin() == ot::Rtos::Stop::Gate)
							runStep(s, when);
						else
							std::printf("step       : main never spun for the call at frame %d -- %s\n", s.frame, rtos.why().c_str());
					}
					else if(act.call)
					{
						if(rtos.runToMainSpin() == ot::Rtos::Stop::Gate)
						{
							std::printf("call-at    : frame %d (%llu since the transport start)\n",
								callAt, static_cast<unsigned long long>(rtos.frameCount() - frame0));
							doCall();
						}
						else
							std::printf("call-at    : main never spun -- %s\n", rtos.why().c_str());
					}
					else
						rtos.midiIn(act.bytes);
				}
				const auto instr0 = m.instructions();
				if(profile)
					m.clearProfile();		// the whole-run table below then covers the frames alone
				const auto wall0 = std::chrono::steady_clock::now();
				const auto rs2 = rtos.runUntil(livePath.empty() ? budgetMs : 1e15, [&] { seqMark(); return rtos.frameCount() >= target || live.quit; },
					ot::Rtos::Changes::OnEvent);	// O15e: the ack hook wakes; the live poll wakes too
				seqMark();
				const auto writeFrames = [](const std::string& path, const std::vector<std::pair<uint64_t, size_t>>& marks,
					const std::vector<uint8_t>& tx)
				{
					std::ofstream fl(path);
					for(size_t i = 0; i < marks.size(); ++i)
					{
						const auto end = i + 1 < marks.size() ? marks[i + 1].second : tx.size();
						fl << marks[i].first;
						for(auto k = marks[i].second; k < end; ++k)
						{
							char h[4];
							std::snprintf(h, sizeof h, " %02x", tx[k]);
							fl << h;
						}
						fl << "\n";
					}
				};
				if(!midiOut.empty())
					writeFrames(midiOut + ".frames", seqMark0, rtos.serialTx0());
				if(!serialOut.empty())
					writeFrames(serialOut + ".a.frames", seqMarkA, rtos.serialTxA());
				const auto wall = std::chrono::duration<double>(std::chrono::steady_clock::now() - wall0).count();
				const auto ran = rtos.frameCount() > frame0 ? static_cast<double>(rtos.frameCount() - frame0) : 0.0;
				std::printf("cpu        : %llu ColdFire instructions over the frames (%.0f per frame of %g samples); %.2f s wall = %.1f M instr/s, %.1fx real time\n",
					static_cast<unsigned long long>(m.instructions() - instr0),
					ran > 0 ? static_cast<double>(m.instructions() - instr0) / ran : 0.0, ot::g_framePeriod,
					wall, static_cast<double>(m.instructions() - instr0) / wall / 1e6,
					ran > 0 ? wall / (ran * ot::g_framePeriod / ot::g_sampleHz) : 0.0);
				if(!midiFile.empty())
					std::printf("midi in    : %zu byte(s) still queued at the end (0 = the firmware took them all)\n", rtos.midiPending());
				if(!midiOut.empty())
				{
					// MIDI OUT as the firmware wrote it: its knob echo and CC FEEDBACK's dumps
					const auto& tx = rtos.serialTx0();
					std::ofstream f(midiOut, std::ios::binary);
					f.write(reinterpret_cast<const char*>(tx.data()), static_cast<std::streamsize>(tx.size()));
					std::printf("midi out   : %zu byte(s) on UART0 (%zu after the transport start) -> %s\n", tx.size(), tx.size() - midiTx0, midiOut.c_str());
				}
				static const char* const g_seqStop[] = {"REACHED", "TIME", "FAULT", "ILLEGAL"};
				std::printf("sequencer  : playing bank %u pattern %u "
					"(re-selected through the load's own last step)\n", seq.first, seq.second);
				std::printf("frames run : %llu since transport start (target %d), run ended %s%s%s\n",
					static_cast<unsigned long long>(rtos.frameCount() - frame0), frames,
					g_seqStop[static_cast<int>(rs2)],
					rs2 == ot::Rtos::Stop::Gate ? "" : " -- ", rs2 == ot::Rtos::Stop::Gate ? "" : rtos.why().c_str());
				// ⚠️ THREE CAUSES, ONE SYMPTOM. A frame that never arrives is a
				// masked source, a source installed at level 0, or a line that
				// is not asserting -- and the eDMA count says whether the
				// handler that did run got as far as kicking its chain.
				std::printf("             INTC0 src 1 (frame): masked %d, icr %u, asserting %d, latch %d; "
					"src 32 (tick): icr %u\n",
					rtos.intc0().masked(1), rtos.intc0().icr(1), rtos.intc0().assertedSource(1),
					rtos.framePending(), rtos.intc0().icr(32));
				{
					std::map<std::pair<uint32_t, uint32_t>, uint64_t> byVec;
					const auto& ks = rtos.acks();
					for(size_t i = ackTail; i < ks.size(); ++i)
						++byVec[{ks[i].vector, ks[i].slot}];
					std::printf("             vectors acknowledged since the transport start (%zu):",
						ks.size() - ackTail);
					for(const auto& [key, cnt] : byVec)
						std::printf(" v%#x->%#x x%llu", key.first, key.second, static_cast<unsigned long long>(cnt));
					std::printf("\n");
					for(size_t i = ks.size() > 8 ? ks.size() - 8 : 0; i < ks.size(); ++i)
						std::printf("               [%9.1f] v%#04x lvl %u in %-10s at pc %#x -> slot %#x\n",
							ks[i].sample, ks[i].vector, ks[i].level, ot::taskName(ks[i].tcb), ks[i].pc, ks[i].slot);
				}
				if(dspPair)
			std::printf("             host port: %llu blocks / %llu words to the DSPs (%llu NON-ZERO), %llu blocks / %llu words back (%llu NON-ZERO, %llu not in time); %llu ticks a burst waited for the DSP to drain\n",
				static_cast<unsigned long long>(rtos.hostBlocksOut()), static_cast<unsigned long long>(rtos.hostWordsOut()),
				static_cast<unsigned long long>(rtos.hostNonZeroOut()),
				static_cast<unsigned long long>(rtos.hostBlocksIn()), static_cast<unsigned long long>(rtos.hostWordsIn()),
				static_cast<unsigned long long>(rtos.hostNonZeroIn()),
				static_cast<unsigned long long>(rtos.hostWordsShort()), static_cast<unsigned long long>(rtos.edma().gatedWaits()));
		// O20: the memory-to-memory copies (the delay rings). Printed only on
		// request: the strict oracle compares the batch log line for line
		// against the frozen references (the reference `render.wav` itself is
		// byte-identical with the copies on, 13 Sep 2026), and the block log
		// is the diagnostic mode that already changes the report.
		if(dspPair && (!blockLog.empty() || (std::getenv("OT_M2M_REPORT") && *std::getenv("OT_M2M_REPORT") == '1')))
			std::printf("             eDMA memory-to-memory (O20): %llu blocks / %llu bytes copied (the delay rings' taps and writes)\n",
				static_cast<unsigned long long>(rtos.memToMemBlocks()), static_cast<unsigned long long>(rtos.memToMemBytes()));
		if(!blockLog.empty())
		{
			std::ofstream b(blockLog);
			for(const auto& l : rtos.blockLog())
				b << l << '\n';
			std::printf("block log  : %s (%zu blocks)\n", blockLog.c_str(), rtos.blockLog().size());
		}
		std::printf("             ticks %llu, eDMA transfers %llu\n",
					static_cast<unsigned long long>(rtos.ticks() - ticks0),
					static_cast<unsigned long long>(rtos.edmaStarted()));
				if(pcRing && rtos.pcRingArmed())
				{
					const auto& ring = rtos.pcRing();
					const auto pos = rtos.pcRingPos();
					const size_t n = std::min(ring.size(), pos);
					std::printf("             pc ring (last %zu of %zu instructions since the transport start):\n",
						n, pos);
					uint32_t last = 0; uint64_t runlen = 0;
					for(size_t i = 0; i < n; ++i)
					{
						const auto v = ring[(pos - n + i) % ring.size()];
						if(v == last) { ++runlen; continue; }
						if(runlen > 1) std::printf(" (x%llu)", static_cast<unsigned long long>(runlen));
						if(i) std::printf("\n");
						std::printf("               %#010x", v);
						last = v; runlen = 1;
					}
					if(runlen > 1) std::printf(" (x%llu)", static_cast<unsigned long long>(runlen));
					std::printf("\n");
				}
				std::printf("FW_LIVE_NIBBLE (%#x) writes (%zu), frames since transport start:\n",
					ot::g_fwLiveNibble, rtos.liveNibbleLog().size());
				for(const auto& w : rtos.liveNibbleLog())
					std::printf("   frame %5lld track %u byte %#04x  nibble %x  flags %#04x  at pc %#x\n",
						static_cast<long long>(w.frame - frame0), w.index, w.value,
						w.value & 0xf, w.value & 0xf0, w.pc);
				std::printf("FW_TRIG_WORDS (%#x) nonzero writes (%zu)\n",
					ot::g_fwTrigWords, rtos.trigWordsLog().size());
				if(!m6cGolden.empty())
				{
					ot::Rtos::M6c f;
					f.frame0 = frame0;
					f.ticks0 = ticks0;
					f.ticks = rtos.ticks();
					f.frames = rtos.frameCount() - frame0;
					f.savedBank = load.savedBank;
					f.finalBank = finalBank;
					f.seqBank = seq.first;
					f.seqPattern = seq.second;
					rtos.writeM6cJson(m6cGolden, f);
					std::printf("m6c golden : %s\n", m6cGolden.c_str());
				}
			}
		}
		// The boot, the load and (if asked) the sequencer run exactly as
		// above; from here the machine is the client's. `quit` exits here,
		// before the batch reports.
		if(interactive)
		{
			// SET MAIN LEVEL where the batch posts it (after the load, before
			// anything plays) unless --sequencer already did: without it the
			// gain table 0x80003c60 is zero and every voice renders silent
			// (O9b). Costs up to 200 ms emulated before `ready`; the line is
			// in the boot log, above `ready`, as in the batch.
			if(mainLevel >= 0 && !sequencer)
			{
				const auto g = rtos.setMainLevelLive(static_cast<uint32_t>(mainLevel));
				std::printf("main level : sys command %u posted with %d -> gain table[0] = %#x%s (bit 0 of 0x8000004a = %u)\n",
					ot::g_setMainLevelCase, mainLevel, g, g ? "" : " -- NOT FILLED", m.read8(0x8000004a) & 1);
			}
			return serveInteractive(m, rtos, dspPair.get(), card.get(), [&] { if(!lcd.empty() && lcdDirty) lcdFlush(); });
		}

		// The bench: hold the machine here, every other phase done, until
		// the host script has connected and hung up (or the cap). A gate
		// that stops the run at 206 ms leaves nothing for a host to talk to.
		if(usb && usb->listening())
		{
			// The cap is WALL time: an idle machine skips through emulated
			// seconds in milliseconds, and the client is a separate process
			// on the wall clock.
			std::printf("usb        : holding for a bench client (up to %.0f wall ms; ends when the client disconnects)\n", usbHoldMs);
			const auto start = std::chrono::steady_clock::now();
			usb->setBenchDeadline(start + std::chrono::milliseconds(static_cast<long long>(usbHoldMs)));
			bool capped = false;
			ot::Rtos::Stop rs;
			for(;;)
			{
				rs = rtos.runUntil(1e15, [&]
				{
					if(usb->hasRequest() || (usb->sawClient() && !usb->connected()))
						return true;
					capped = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count() > usbHoldMs;
					return capped;
				});
				ot::UsbDevice::Request req;
				if(rs != ot::Rtos::Stop::Gate || !usb->takeRequest(req))
					break;
				// Served here, outside the run loop: a borrowed call runs
				// the machine itself.
				if(req.kind == "poke")
				{
					for(size_t i = 0; i < req.bytes.size(); ++i)
						m.write8(req.addr + uint32_t(i), req.bytes[i]);
					usb->answerRequest("poke ok\n");
				}
				else if(req.kind == "peek")
				{
					// `peek <addr> <len>` -> peek <hex> | peek err <why>: guest
					// memory read between run slices (the arena probes).
					const uint64_t len = req.args.empty() ? 0 : req.args[0];
					if(len < 1 || len > 4096 || req.addr + len > 0x100000000ull || !m.mapped(req.addr, uint32_t(len)))
					{
						char line[128];
						std::snprintf(line, sizeof line, "err peek %#x+%llu\n", req.addr, static_cast<unsigned long long>(len));
						usb->answerRequest(line);
					}
					else
					{
						std::string out = "peek ";
						static const char* const hex = "0123456789abcdef";
						for(uint64_t i = 0; i < len; ++i)
						{
							const auto b = m.read8(req.addr + uint32_t(i));
							out += hex[b >> 4];
							out += hex[b & 15];
						}
						usb->answerRequest(out + "\n");
					}
				}
				else
				{
					uint32_t d0 = 0;
					// A borrowed call needs main parked in its idle spin; the
					// request stopped the loop wherever a task was.
					const bool ok = rtos.runToMainSpin() == ot::Rtos::Stop::Gate
						&& rtos.callAsMain(req.addr, req.args, d0, 200000000);
					char line[256];
					if(ok)
						std::snprintf(line, sizeof line, "call %#x\n", d0);
					else
						std::snprintf(line, sizeof line, "call err %s\n", rtos.why().c_str());
					std::printf("usb        : bench %s %#x(%zu arg%s) -> %s", req.kind.c_str(), req.addr, req.args.size(), req.args.size() == 1 ? "" : "s", line);
					usb->answerRequest(line);
				}
			}
			std::printf("usb        : hold ended %s (%.1f s of machine time) -- %s\n", capped ? "on the wall cap" : "on the client's hangup",
				rtos.ms() / 1000.0, rs == ot::Rtos::Stop::Gate ? "ok" : rtos.why().c_str());
		}
		if(!watchPc.empty())
		{
			std::printf("watch-pc   : %zu hit(s) (the timestamp is the instruction count: "
				"the BOOT has no sample clock, and a watch that could not see the boot "
				"reported 0 for a boot address whether it ran or not)\n", m.pcHits().size());
			for(const auto& h : m.pcHits())
				std::printf("   [%12llu] at %#x d0=%#x d1=%#x a0=%#x a1=%#x "
					"[sp %#x: %#x %#x %#x %#x %#x] d2-7 %#x %#x %#x %#x %#x %#x a2-6 %#x %#x %#x %#x %#x\n",
					static_cast<unsigned long long>(h.instruction), h.pc, h.d0, h.d1, h.a0, h.a1,
					h.sp, h.stack[0], h.stack[1], h.stack[2], h.stack[3], h.stack[4],
					h.d[2], h.d[3], h.d[4], h.d[5], h.d[6], h.d[7], h.a[2], h.a[3], h.a[4], h.a[5], h.a[6]);
		}
		if(!watchMem.empty())
		{
			// ⚠️ PRINT THEM ALL (capped only against a flood). A watch that
			// hides its hits is the silent-instrument trap route A records
			// twice over: an address that never fired and one that fired every
			// frame have to look different.
			std::printf("watch-mem  : %zu write(s)\n", rtos.memWrites().size());
			for(const auto& w : rtos.memWrites())
				std::printf("   [%10.1f] [%#x] <- %#x (%u) at pc %#x in %s  i=%llu\n",
					w.sample, w.addr, w.val, w.size, w.pc, ot::taskName(w.tcb), static_cast<unsigned long long>(w.instr));
		}

		if(!foreignFile.empty())
		{
			std::ofstream o(foreignFile);
			o << "count " << rtos.foreignCount() << "\n";
			for(const auto& w : rtos.foreignWrites())
			{
				char line[160];
				std::snprintf(line, sizeof line, "%.1f pc=%#x addr=%#x val=%#x size=%u task=%s\n",
					w.sample, w.pc, w.addr, w.val, w.size, ot::taskName(w.tcb));
				o << line;
			}
			std::printf("foreign    : %llu write(s) -> %s\n",
				static_cast<unsigned long long>(rtos.foreignCount()), foreignFile.c_str());
		}
		if(!serialOut.empty())
		{
			for(const auto& [suffix, tx] : {std::make_pair("a", &rtos.serialTxA()),
				std::make_pair("b", &rtos.serialTxB())})
			{
				std::ofstream o(serialOut + "." + suffix, std::ios::binary);
				o.write(reinterpret_cast<const char*>(tx->data()), static_cast<std::streamsize>(tx->size()));
			}
			std::printf("serial out : %s.a (%zu B), %s.b (%zu B)\n",
				serialOut.c_str(), rtos.serialTxA().size(), serialOut.c_str(), rtos.serialTxB().size());
		}
		if(!golden.empty())
		{
			rtos.writeGoldenJson(golden);
			std::printf("golden     : %s\n", golden.c_str());
		}
		if(!cardOut.empty() && card)
		{
			std::ofstream o(cardOut, std::ios::binary);
			o.write(reinterpret_cast<const char*>(card->image().data()), static_cast<std::streamsize>(card->image().size()));
			std::printf("card out   : %s (%zu bytes, %llu sector(s) written by the firmware)\n", cardOut.c_str(),
				card->image().size(), static_cast<unsigned long long>(card->sectorsWritten()));
		}
		// --cmd-log-end: every ATA command of the whole run, load and take,
		// in --cmd-log's format (STEM REC's card traffic per write call).
		if(!cmdLogEnd.empty() && card)
		{
			std::ofstream t(cmdLogEnd);
			size_t n = 0;
			for(const auto& e : card->log())
			{
				char line[160];
				std::snprintf(line, sizeof line, "%s %u %u | #%zu pc %#010x %s",
					e.what.c_str(), e.lba, e.count, n++, e.pc, ot::taskName(e.tcb));
				t << line << '\n';
			}
			std::printf("cmd log end: %s (%zu commands)\n", cmdLogEnd.c_str(), card->log().size());
		}
	}

	if(!coverage.empty())
	{
		std::ofstream t(coverage);
		std::vector<std::pair<uint32_t, uint64_t>> pcs(m.profile().begin(), m.profile().end());
		std::sort(pcs.begin(), pcs.end());
		for(const auto& e : pcs)
			t << std::hex << e.first << ' ' << std::dec << e.second << '\n';
		std::printf("coverage   : %s (%zu distinct PCs from the transport start%s%s)\n", coverage.c_str(), pcs.size(),
			coverageWindow.empty() ? "" : "; window ms ", coverageWindow.c_str());
		dumpProfileLevels(m);
	}
	if(!frameProfile.empty())
	{
		// One row per frame interrupt taken: the frame count at its start, the emulated ms, then the instructions
		// the ColdFire ran under SR mask 0..7 from that frame's interrupt to the next one's. At the port's --ips
		// (instructions a sample), a frame is ips * 16 instructions; mask 5+ is the frame interrupt's share.
		std::ofstream t(frameProfile);
		t << "# ot_emu --frame-profile; ips " << ips << " (" << ips * ot::g_framePeriod << " instructions a frame)\n";
		t << "# frame ms m0 m1 m2 m3 m4 m5 m6 m7\n";
		for(const auto& r : m.frameRows())
		{
			char b[64];
			std::snprintf(b, sizeof b, "%.3f", r.sample / ot::g_sampleHz * 1000.0);
			t << r.frame << ' ' << b;
			for(const auto c : r.byMask)
				t << ' ' << c;
			t << '\n';
		}
		std::printf("frame prof : %s (%zu frames)\n", frameProfile.c_str(), m.frameRows().size());
	}
	if(dspPair)
	{
		std::printf("dsp        : at the end\n%s", dspPair->report().c_str());
		if(!dspStopwatch.empty())
		{
			const auto& w = dspPair->stopwatch();
			std::printf("dsp stopwatch: %s -- %llu pair(s), instructions per pair mean %.0f min %llu max %llu\n", dspStopwatch.c_str(),
				static_cast<unsigned long long>(w.n), w.n ? static_cast<double>(w.sum) / static_cast<double>(w.n) : 0.0,
				static_cast<unsigned long long>(w.n ? w.min : 0), static_cast<unsigned long long>(w.max));
			std::printf("             last 24:");
			for(size_t k = w.last.size() > 24 ? w.last.size() - 24 : 0; k < w.last.size(); ++k) std::printf(" %u", w.last[k]);
			std::printf("\n");
		}
		if(!dspPcWatch.empty())
		{
			std::printf("dsp pcwatch: %s, last %zu arrival(s): executed a1:a0 b1:b0 x0 x1 y0 y1 r0 r4 r6 n4 sp r2 m2 r1 n1 r7 m7 m0 n7\n", dspPcWatch.c_str(), dspPair->pcWatchHits().size());
			for(const auto& h : dspPair->pcWatchHits())
				std::printf("             %llu %06x:%06x %06x:%06x %06x %06x %06x %06x %06x %06x %06x %06x %02x %06x %06x %06x %06x %06x %06x %06x %06x\n", static_cast<unsigned long long>(h.executed),
					h.a1, h.a0, h.b1, h.b0, h.x0, h.x1, h.y0, h.y1, h.r0, h.r4, h.r6, h.n4, h.sp, h.r2, h.m2, h.r1, h.n1, h.r7, h.m7, h.m0, h.n7);
		}
		if(!dspWatch.empty())
		{
			std::printf("dsp watch  : %s, last %zu writer(s):\n", dspWatch.c_str(), dspPair->writeWatchHits().size());
			for(const auto& h : dspPair->writeWatchHits())
				std::printf("             pc %#07x <- %06x at executed %llu; last pcs %06x %06x %06x %06x; r0 %06x r4 %06x r6 %06x area %u\n", h.pc, h.val, static_cast<unsigned long long>(h.executed),
					h.last[0], h.last[1], h.last[2], h.last[3], h.r0, h.r4, h.r6, h.area);
		}
		if(!dspWrites.empty())
		{
			std::ofstream t(dspWrites);
			for(const auto& l : dspPair->writeMap())
				t << l << '\n';
			std::printf("dsp writes : %s (%zu frame commands)\n", dspWrites.c_str(), dspPair->writeMap().size());
		}
		if(!dspMap.empty())
		{
			std::ofstream t(dspMap);
			for(const auto& l : dspPair->activityMap())
				t << l << '\n';
			std::printf("dsp map    : %s (%zu frame commands)\n", dspMap.c_str(), dspPair->activityMap().size());
		}
		if(!audioOut.empty())
		{
			for(int core = 0; core < 2; ++core)
			{
				const auto& pcm = dspPair->audioOut(core);
				if(pcm.empty())
					continue;
				const auto path = audioOut + "_core" + std::to_string(core) + ".wav";
				const bool ok = ot::writeWav24(path, pcm, ot::DspPair::g_audioSlots);
				std::printf("audio out  : %s%s, %zu frames x 8 slots (24-bit, 44100 Hz), transport start at frame %llu\n",
					path.c_str(), ok ? "" : " COULD NOT BE WRITTEN", pcm.size() / ot::DspPair::g_audioSlots,
					static_cast<unsigned long long>(dspPair->txAtFirstCommand(core)));
			}
		}
		size_t q = 0;
		while(q < dspPeek.size())
		{
			auto e = dspPeek.find(';', q);
			if(e == std::string::npos) e = dspPeek.size();
			const auto spec = dspPeek.substr(q, e - q);
			q = e + 1;
			int core = 0; char space = 'X'; unsigned addr = 0, len = 8;
			if(std::sscanf(spec.c_str(), "%d:%c:%x,%u", &core, &space, &addr, &len) < 3)
				continue;
			std::printf("             core %d %c:%#07x:", core, space, addr);
			for(unsigned k = 0; k < len; ++k)
			{
				const auto w = space == 'P' ? dspPair->peekP(core, addr + k)
					: space == 'Y' ? dspPair->peekY(core, addr + k) : dspPair->peekX(core, addr + k);
				std::printf(" %06x", w);
			}
			std::printf("\n");
		}
		for(const auto& t : dspPair->trace())
			std::printf("             %s\n", t.c_str());
		if(!dspLog.empty())
		{
			std::ofstream t(dspLog);
			for(const auto& e : dspPair->log())
			{
				char line[96];
				std::snprintf(line, sizeof line, "%-8s core %d %06x  due %llu\n", e.kind, e.core, e.val,
					static_cast<unsigned long long>(e.due));
				t << line;
			}
			std::printf("dsp log    : %s (%zu events)\n", dspLog.c_str(), dspPair->log().size());
		}
	}

	if(!hostPortLog.empty())
	{
		// The raw writes, and the 24-bit words reassembled from the
		// 0x14/0x18/0x1c triples the loader sends (high, mid, low -- the order
		// `0x40001d82`.. writes them). ❌ "0x81 to 0x20000000 is start the DSP"
		// (ARCHITECTURE.md §6) is retracted: the window is the HI08 host-side
		// register file, 0x81 is ICR INIT|RREQ, and 0x8c to 0x20000004 is a
		// host command (HC | vector 0x0c) -- see dsp.h (O8, 8 Sep 2026).
		std::ofstream t(hostPortLog);
		uint32_t w = 0; int have = 0; uint64_t words = 0;
		for(const auto& e : m.hostPortLog())
		{
			char line[128];
			std::snprintf(line, sizeof line, "W %08x %u %04x  pc %#010x  #%llu",
				e.addr, e.size, e.val & 0xffff, e.pc,
				static_cast<unsigned long long>(e.instruction));
			t << line;
			// ✅ THE BYTE LANES, from the loader's own code at 0x40001d74..:
			//   movel %d0,%d1 / swap %d1 / extl %d1 / movew %d1,0x20000014
			//   movel %d0,%d1 / asrl #8,%d1        / movew %d1,0x20000018
			//   movew %d0,0x2000001c
			// so only the LOW BYTE of each halfword matters, and it is bits
			// 23:16, 15:8 and 7:0 in that order. ⚠️ Getting the lanes backwards
			// made word 2 read 0x001003 instead of 0x031000 -- which is the
			// LOAD ADDRESS the loader was called with, and the thing that says
			// the decode is right.
			if(e.addr == 0x20000014)      { w = (w & 0x00ffff) | ((e.val & 0xff) << 16); have = 1; }
			else if(e.addr == 0x20000018) { w = (w & 0xff00ff) | ((e.val & 0xff) << 8); have |= 2; }
			else if(e.addr == 0x2000001c)
			{
				w = (w & 0xffff00) | (e.val & 0xff);
				if((have | 4) == 7)
				{
					char word[32];
					std::snprintf(word, sizeof word, "   word %06x", w);
					t << word;
					++words;
				}
				have = 0; w = 0;
			}
			t << '\n';
		}
		std::printf("hostport   : %s (%zu writes, %llu complete 24-bit words)\n",
			hostPortLog.c_str(), m.hostPortLog().size(), static_cast<unsigned long long>(words));
	}

	// ⚠️ Unmapped memory: route A FAULTS here and this machine answers
	// all-ones, so anything in this list is a place the two emulators can
	// disagree without either of them saying so. Grouped by address, with the
	// PC of the first touch, because the address is the work item.
	if(m.unmappedCount())
	{
		std::map<uint32_t, std::pair<uint64_t, ot::Machine::Unmapped>> byAddr;
		for(const auto& u : m.unmapped())
		{
			auto it = byAddr.find(u.addr);
			if(it == byAddr.end())
				byAddr.emplace(u.addr, std::make_pair(uint64_t(1), u));
			else
				++it->second.first;
		}
		if(usb)
		{
			const auto& s = usb->stats();
			std::printf("usb        : USBCMD %#x USBINTR %#x EPLISTADDR %#x DEVICEADDR %#x ENDPTCTRL1..3 %#x %#x %#x; "
				"%llu setup(s), %llu IN (%llu B), %llu OUT (%llu B), %llu stall(s), %llu prime(s), %llu SOF(s), %llu iso poll(s) with no IN waiting%s\n",
				usb->reg(ot::UsbDevice::R_USBCMD), usb->reg(ot::UsbDevice::R_USBINTR), usb->reg(ot::UsbDevice::R_EPLISTADDR),
				usb->reg(ot::UsbDevice::R_DEVICEADDR), usb->reg(ot::UsbDevice::R_EPCTRL0 + 4), usb->reg(ot::UsbDevice::R_EPCTRL0 + 8),
				usb->reg(ot::UsbDevice::R_EPCTRL0 + 12),
				static_cast<unsigned long long>(s.setups), static_cast<unsigned long long>(s.ins), static_cast<unsigned long long>(s.bytesIn),
				static_cast<unsigned long long>(s.outs), static_cast<unsigned long long>(s.bytesOut), static_cast<unsigned long long>(s.stalls),
				static_cast<unsigned long long>(s.primes), static_cast<unsigned long long>(s.sofs),
				static_cast<unsigned long long>(s.isoMissed),
				s.badQh ? " -- UNINITIALIZED dQH primed (see stderr)" : "");
		}
		std::printf("auto-mapped: %llu access(es) outside every declared region and window "
			"(%llu read, %llu written), %zu distinct address(es)%s\n",
			static_cast<unsigned long long>(m.unmappedCount()),
			static_cast<unsigned long long>(m.unmappedReads()),
			static_cast<unsigned long long>(m.unmappedWrites()), byAddr.size(),
			m.unmapped().size() < m.unmappedCount() ? " (log capped at 4096)" : "");
		std::printf("             %llu zero page(s) grown, %llu KB -- route A grows the same "
			"four spans (COLDFIRE_PORT.md O5)\n",
			static_cast<unsigned long long>(m.autoMappedPages()),
			static_cast<unsigned long long>(m.autoMappedPages() * 4));
		// By 64 KB page and by the PC doing it -- uncapped, so a loop that
		// runs millions of times is one line rather than a truncated list.
		// Contiguous 64 KB pages are COALESCED into one span: the interesting
		// number is how far a runaway clear reached, and 700 page lines hide it.
		std::map<uint32_t, uint64_t> pages(m.unmappedPages().begin(), m.unmappedPages().end());
		std::printf("             spans:");
		uint32_t runFirst = 0, runLast = 0;
		uint64_t runCount = 0;
		bool inRun = false;
		const auto flush = [&]()
		{
			if(!inRun)
				return;
			std::printf(" %#010x-%#010x x%llu", runFirst << 16, ((runLast + 1) << 16) - 1,
				static_cast<unsigned long long>(runCount));
		};
		for(const auto& [page, count] : pages)
		{
			if(inRun && page == runLast + 1)
			{
				runLast = page;
				runCount += count;
				continue;
			}
			flush();
			runFirst = runLast = page;
			runCount = count;
			inRun = true;
		}
		flush();
		std::printf("\n");
		std::vector<std::pair<uint32_t, uint64_t>> pcs(m.unmappedPcs().begin(), m.unmappedPcs().end());
		std::sort(pcs.begin(), pcs.end(), [](const auto& _a, const auto& _b) { return _a.second > _b.second; });
		std::printf("             pcs:");
		for(size_t i = 0; i < pcs.size() && i < 6; ++i)
			std::printf(" %#010x x%llu", pcs[i].first, static_cast<unsigned long long>(pcs[i].second));
		std::printf("%s\n", pcs.size() > 6 ? " ..." : "");
		std::vector<std::pair<uint32_t, uint64_t>> rpcs(m.unmappedReadPcs().begin(), m.unmappedReadPcs().end());
		std::sort(rpcs.begin(), rpcs.end(), [](const auto& _a, const auto& _b) { return _a.second > _b.second; });
		std::printf("             read pcs:");
		for(size_t i = 0; i < rpcs.size() && i < 6; ++i)
			std::printf(" %#010x x%llu", rpcs[i].first, static_cast<unsigned long long>(rpcs[i].second));
		std::printf("%s\n", rpcs.size() > 6 ? " ..." : "");
		size_t n = 0;
		for(const auto& [addr, e] : byAddr)
		{
			if(n++ == 8)
			{
				std::printf("   ... %zu more logged\n", byAddr.size() - 8);
				break;
			}
			std::printf("   %c%u %#010x  x%llu  first at pc %#010x -> %#x\n",
				e.second.kind, e.second.size, addr, static_cast<unsigned long long>(e.first),
				e.second.pc, e.second.val);
		}
	}

	if(!m.autoPokes().empty())
	{
		std::printf("auto-pokes (completion flags no model answers, %zu):\n", m.autoPokes().size());
		for(const auto& p : m.autoPokes())
			std::printf("   loop %#08x -> wrote %#x to %#08x\n", p.pc, p.value, p.addr);
	}

	if(showPeripherals)
	{
		std::printf("peripheral touches (%zu logged):\n", m.peripheralLog().size());
		size_t n = 0;
		for(const auto& a : m.peripheralLog())
		{
			if(++n > 60)
			{
				std::printf("   ... %zu more\n", m.peripheralLog().size() - 60);
				break;
			}
			std::printf("   %c %#08x size %u = %#x   (pc %#06x)\n", a.kind, a.addr, a.size, a.val, a.pc);
		}
	}
	if(profile)
	{
		std::vector<std::pair<uint32_t, uint64_t>> hot(m.profile().begin(), m.profile().end());
		std::sort(hot.begin(), hot.end(), [](const auto& _a, const auto& _b){ return _a.second > _b.second; });
		dumpAllProfile(hot);
		dumpProfileLevels(m);
		std::printf("hottest addresses over the frames (PC sampled every 64 instructions; the boot table above is the boot alone):\n");
		uint64_t total = 0;
		for(const auto& h : hot) total += h.second;
		for(size_t i = 0; i < hot.size() && i < 24; ++i)
		{
			char buf[256] = {};
			m.disassemble(hot[i].first, buf);
			std::printf("   %#08x  %8llu  %s\n", hot[i].first,
				static_cast<unsigned long long>(hot[i].second), buf);
		}
		// The same samples by 1 KB of code, which names the loop, not the
		// instruction: a busy-wait shows as one bucket holding most of them.
		std::map<uint32_t, uint64_t> byKb;
		for(const auto& h : hot) byKb[h.first & ~0x3ffu] += h.second;
		std::vector<std::pair<uint32_t, uint64_t>> kb(byKb.begin(), byKb.end());
		std::sort(kb.begin(), kb.end(), [](const auto& _a, const auto& _b){ return _a.second > _b.second; });
		std::printf("by 1 KB of code (%llu samples in all):\n", static_cast<unsigned long long>(total));
		for(size_t i = 0; i < kb.size() && i < 16; ++i)
			std::printf("   %#08x..  %8llu  %5.1f%%\n", kb[i].first, static_cast<unsigned long long>(kb[i].second),
				100.0 * static_cast<double>(kb[i].second) / static_cast<double>(total ? total : 1));
	}
	if(!lcd.empty())
	{
		if(lcdDirty)
			lcdFlush();
		std::printf("lcd        : %llu frames -> %s\n", static_cast<unsigned long long>(lcdFrames), lcd.c_str());
	}
	if(!memDump.empty())
	{
		size_t q = 0;
		while(q < memDump.size())
		{
			auto e = memDump.find(';', q);
			if(e == std::string::npos) e = memDump.size();
			const auto spec = memDump.substr(q, e - q);
			q = e + 1;
			const auto eq = spec.find('=');
			if(eq == std::string::npos)
				continue;
			const auto range = spec.substr(0, eq);
			const auto path = spec.substr(eq + 1);
			const auto comma = range.find(',');
			if(comma == std::string::npos)
				continue;
			const auto addr = static_cast<uint32_t>(std::strtoul(range.c_str(), nullptr, 0));
			const auto len = static_cast<uint32_t>(std::strtoul(range.c_str() + comma + 1, nullptr, 0));
			std::vector<uint8_t> buf(len);
			for(uint32_t k = 0; k < len; ++k)
				buf[k] = m.read8(addr + k);
			std::ofstream f(path, std::ios::binary);
			f.write(reinterpret_cast<const char*>(buf.data()), static_cast<std::streamsize>(buf.size()));
			std::printf("mem dump   : %#x..%#x (%u bytes) -> %s\n", addr, addr + len - 1, len, path.c_str());
		}
	}

	return stop == ot::Machine::Stop::Handoff ? 0 : 1;
}
