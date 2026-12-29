// OT Gate plugins: the note channel between OT Gate Source and every OT Gate.
// One POSIX shared-memory block per machine (/otgate.v2): 16 MIDI channels, each a ring of note-ons.
// Any number of Sources write and every Gate reads with its own index; neither waits for the other.
// Live loads plugins in its own process, so this is plain memory between instances of two bundles.
//
// A writer can overwrite an entry while a reader copies it (the reader was held up for a whole ring), and
// a writer held up that long can still be filling an entry that a newer note has taken. So every field is
// atomic, seq says which note an entry holds, and check covers the note's fields: a reader takes a note
// whole or counts it as lost.
#pragma once
#include <atomic>
#include <cstdint>
#include <initializer_list>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef __APPLE__
#include <mach/mach_time.h>
#else
#include <time.h>
#endif

namespace otgate {

constexpr int kRing = 1024;

constexpr uint64_t kBusy = 1ull << 63;

struct Event {
    std::atomic<uint64_t> seq;        // index + 1 once written, that with kBusy while being written
    std::atomic<int64_t> samplePos;   // the song position of the note when the transport played, else -1
    std::atomic<int64_t> wallNs;      // monotonic time of the note
    std::atomic<uint64_t> noteVel;    // note | velocity << 8
    std::atomic<uint64_t> check;      // checkOf() of the index and the three fields above
};
static_assert(std::atomic<uint64_t>::is_always_lock_free && std::atomic<int64_t>::is_always_lock_free,
              "the block is shared between processes");

struct Channel {
    std::atomic<uint64_t> widx;
    Event ev[kRing];
};

struct Block {
    Channel ch[16];
    std::atomic<int64_t> offsetNs;   // the Source's Offset: notes are stamped this much later (audio after notes > 0)
    std::atomic<int64_t> laneNs;     // the Source's Lane delay: gates write Gate this much later while recording
};

struct Note { int64_t samplePos, wallNs; uint8_t note; };

inline int64_t nowNs() {
#ifdef __APPLE__
    static const mach_timebase_info_data_t tb = [] { mach_timebase_info_data_t t; mach_timebase_info(&t); return t; }();
    return (int64_t) (mach_absolute_time() * tb.numer / tb.denom);
#else
    timespec t {};
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (int64_t) t.tv_sec * 1000000000 + t.tv_nsec;
#endif
}

// Maps the block behind fd, growing a new object to size first; closes fd. nullptr when the object cannot be
// read or is still too small: touching pages past its end would crash the host.
inline Block* mapBlock(int fd) {
    if (fd < 0) return nullptr;
    const auto bigEnough = [fd] {
        struct stat st {};
        return fstat(fd, &st) == 0 && st.st_size >= (off_t) sizeof(Block);
    };
    // macOS sizes a shared-memory object only once, so ftruncate also fails when another process has just
    // done it: the size after the call decides, not its result.
    bool ok = bigEnough();
    if (!ok) { const int r = ftruncate(fd, (off_t) sizeof(Block)); (void) r; ok = bigEnough(); }
    void* p = ok ? mmap(nullptr, sizeof(Block), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0) : MAP_FAILED;
    close(fd);
    return p == MAP_FAILED ? nullptr : static_cast<Block*>(p);
}

inline Block* block() {
    static Block* const b = mapBlock(shm_open("/otgate.v2", O_RDWR | O_CREAT, 0600));
    return b;
}

inline uint64_t checkOf(uint64_t i, int64_t samplePos, int64_t wallNs, uint64_t noteVel) {
    uint64_t h = i + 1;
    for (uint64_t v : { (uint64_t) samplePos, (uint64_t) wallNs, noteVel }) {
        h = (h ^ v) * 0x9e3779b97f4a7c15ull;
        h ^= h >> 32;
    }
    return h;
}

// Writes note i. A writer held up for a whole ring leaves the entry to the newer note that has it.
inline void write(Channel& c, uint64_t i, uint8_t note, uint8_t vel, int64_t samplePos, int64_t wallNs) {
    Event& e = c.ev[i % kRing];
    uint64_t s = e.seq.load(std::memory_order_relaxed);
    do {
        if ((s & ~kBusy) > i) return;
    } while (!e.seq.compare_exchange_weak(s, (i + 1) | kBusy, std::memory_order_relaxed));
    std::atomic_thread_fence(std::memory_order_release);   // whoever sees a field below sees the claim above
    const uint64_t nv = (uint64_t) note | (uint64_t) vel << 8;
    e.samplePos.store(samplePos, std::memory_order_relaxed);
    e.wallNs.store(wallNs, std::memory_order_relaxed);
    e.noteVel.store(nv, std::memory_order_relaxed);
    e.check.store(checkOf(i, samplePos, wallNs, nv), std::memory_order_relaxed);
    uint64_t mine = (i + 1) | kBusy;
    e.seq.compare_exchange_strong(mine, i + 1, std::memory_order_release, std::memory_order_relaxed);
}

inline void push(Channel& c, uint8_t note, uint8_t vel, int64_t samplePos, int64_t wallNs) {
    write(c, c.widx.fetch_add(1, std::memory_order_acq_rel), note, vel, samplePos, wallNs);
}

inline void push(int ch, uint8_t note, uint8_t vel, int64_t samplePos, int64_t wallNs) {
    Block* b = block();
    if (b && ch >= 0 && ch < 16) push(b->ch[ch], note, vel, samplePos, wallNs);
}

enum class Got { note, notYet, lost };

// Copies note i. held() runs in the middle of the copy: the ring test holds the reader up there.
template <typename H> inline Got read(const Channel& c, uint64_t i, Note& n, H&& held) {
    const Event& e = c.ev[i % kRing];
    const uint64_t s = e.seq.load(std::memory_order_acquire);
    if ((s & ~kBusy) > i + 1) return Got::lost;       // a newer note has the entry
    if (s != i + 1) return Got::notYet;
    const int64_t samplePos = e.samplePos.load(std::memory_order_relaxed);
    held();
    const int64_t wallNs = e.wallNs.load(std::memory_order_relaxed);
    const uint64_t nv = e.noteVel.load(std::memory_order_relaxed);
    const uint64_t check = e.check.load(std::memory_order_relaxed);
    std::atomic_thread_fence(std::memory_order_acquire);
    if (e.seq.load(std::memory_order_relaxed) != i + 1) return Got::lost;   // overwritten while copying
    if (check != checkOf(i, samplePos, wallNs, nv)) return Got::lost;       // a held-up writer wrote over it
    n = { samplePos, wallNs, (uint8_t) nv };
    return Got::note;
}

// Reads what was written on the channel since *r; calls f(Note) for each, in order. Skips what the ring lost.
template <typename F, typename H> inline void drain(const Channel& c, uint64_t* r, F&& f, H&& held) {
    const uint64_t w = c.widx.load(std::memory_order_acquire);
    if (*r > w) *r = w;                       // the block was recreated
    if (w - *r > (uint64_t) kRing) *r = w - kRing;
    for (; *r < w; ++*r) {
        Note n;
        const Got got = read(c, *r, n, held);
        if (got == Got::notYet) break;
        if (got == Got::note) f(n);
    }
}

template <typename F> inline void drain(int ch, uint64_t* r, F&& f) {
    const Block* b = block();
    if (b && ch >= 0 && ch < 16) drain(b->ch[ch], r, f, [] {});
}

inline uint64_t head(int ch) {
    Block* b = block();
    return (b && ch >= 0 && ch < 16) ? b->ch[ch].widx.load(std::memory_order_acquire) : 0;
}

} // namespace otgate
