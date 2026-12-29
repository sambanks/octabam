// OT Gate plugins: the note channel between OT Gate Source and every OT Gate.
// One POSIX shared-memory block per machine (/otgate.v1): 16 MIDI channels, each a ring of note-ons.
// Any number of Sources write (multi-producer, a seqlock per entry); every Gate reads with its own index.
// Live loads plugins in its own process, so this is plain memory between instances of two bundles.
#pragma once
#include <atomic>
#include <cstdint>
#include <cstring>
#include <fcntl.h>
#include <mach/mach_time.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

namespace otgate {

constexpr int kRing = 1024;

struct Event {
    std::atomic<uint64_t> seq;   // index + 1 once written, 0 while being written
    int64_t samplePos;           // the song position of the note when the transport played, else -1
    int64_t wallNs;              // monotonic time of the note
    uint8_t note, vel, pad[6];
};

struct Channel {
    std::atomic<uint64_t> widx;
    Event ev[kRing];
};

struct Block {
    Channel ch[16];
    std::atomic<int64_t> offsetNs;   // the Source's Offset: notes are stamped this much later (audio after notes > 0)
    std::atomic<int64_t> laneNs;     // the Source's Lane delay: gates write Gate this much later while recording
};

inline int64_t nowNs() {
    static const mach_timebase_info_data_t tb = [] { mach_timebase_info_data_t t; mach_timebase_info(&t); return t; }();
    return (int64_t) (mach_absolute_time() * tb.numer / tb.denom);
}

inline Block* block() {
    static Block* const b = []() -> Block* {
        int fd = shm_open("/otgate.v1", O_RDWR | O_CREAT, 0600);
        if (fd < 0) return nullptr;
        struct stat st {};
        if (fstat(fd, &st) == 0 && st.st_size < (off_t) sizeof(Block)) ftruncate(fd, sizeof(Block));
        void* p = mmap(nullptr, sizeof(Block), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
        close(fd);
        return p == MAP_FAILED ? nullptr : static_cast<Block*>(p);
    }();
    return b;
}

inline void push(int ch, uint8_t note, uint8_t vel, int64_t samplePos, int64_t wallNs) {
    Block* b = block();
    if (!b || ch < 0 || ch > 15) return;
    Channel& c = b->ch[ch];
    uint64_t i = c.widx.fetch_add(1, std::memory_order_acq_rel);
    Event& e = c.ev[i % kRing];
    e.seq.store(0, std::memory_order_release);
    e.samplePos = samplePos; e.wallNs = wallNs; e.note = note; e.vel = vel;
    e.seq.store(i + 1, std::memory_order_release);
}

struct Note { int64_t samplePos, wallNs; uint8_t note; };

// Reads what was written on channel ch since *r; calls f(Note) for each, in order. Skips what the ring lost.
template <typename F> inline void drain(int ch, uint64_t* r, F&& f) {
    Block* b = block();
    if (!b || ch < 0 || ch > 15) return;
    Channel& c = b->ch[ch];
    uint64_t w = c.widx.load(std::memory_order_acquire);
    if (*r > w) *r = w;                       // the block was recreated
    if (w - *r > (uint64_t) kRing) *r = w - kRing;
    while (*r < w) {
        Event& e = c.ev[*r % kRing];
        if (e.seq.load(std::memory_order_acquire) != *r + 1) break;   // still being written
        Note n { e.samplePos, e.wallNs, e.note };
        if (e.seq.load(std::memory_order_acquire) != *r + 1) break;   // overwritten while copying
        f(n);
        ++*r;
    }
}

inline uint64_t head(int ch) {
    Block* b = block();
    return (b && ch >= 0 && ch < 16) ? b->ch[ch].widx.load(std::memory_order_acquire) : 0;
}

} // namespace otgate
