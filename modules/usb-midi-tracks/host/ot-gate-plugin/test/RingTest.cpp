// The note ring in Shared.h under the cases that lose notes: a reader held up while the ring wraps, a writer
// held up for a whole ring, several writers at once, and a shared-memory object that cannot be sized.
// A note may be lost; a note that arrives must be one that was sent, whole and in order.
#include "Shared.h"
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <string>
#include <sys/resource.h>
#include <thread>
#include <vector>

using namespace otgate;

static int failures = 0;
static void check(bool ok, const char* what) {
    std::printf("%s  %s\n", ok ? "ok  " : "FAIL", what);
    if (!ok) ++failures;
}

// note k carries fields that all follow from k, so a mix of two notes shows
static void send(Channel& c, int64_t k) { push(c, (uint8_t) (k % 128), 100, k, k * 7 + 3); }
static bool whole(const Note& n) { return n.wallNs == n.samplePos * 7 + 3 && n.note == (uint8_t) (n.samplePos % 128); }
static const auto noHold = [] {};

static void readerBehind() {
    auto c = std::make_unique<Channel>();
    uint64_t r = 0;
    std::vector<Note> got;
    const auto take = [&](const Note& n) { got.push_back(n); };
    for (int k = 0; k < 10; ++k) send(*c, k);
    drain(*c, &r, take, noHold);
    check(got.size() == 10 && r == 10, "a reader that keeps up gets every note");

    got.clear();
    const int total = 10 + 2 * kRing + 37;
    for (int k = 10; k < total; ++k) send(*c, k);
    drain(*c, &r, take, noHold);
    bool ok = got.size() == (size_t) kRing && r == (uint64_t) total;
    for (size_t k = 0; ok && k < got.size(); ++k) ok = whole(got[k]) && got[k].samplePos == total - kRing + (int64_t) k;
    check(ok, "a reader two rings behind gets the newest ring of notes, in order");
}

static void readerHeldMidCopy() {
    auto c = std::make_unique<Channel>();
    for (int k = 0; k < 5; ++k) send(*c, k);
    uint64_t r = 0;
    std::vector<Note> got;
    bool held = false;
    drain(*c, &r, [&](const Note& n) { got.push_back(n); }, [&] {
        if (!held) { held = true; for (int k = 5; k < 5 + kRing; ++k) send(*c, k); }   // laps the note being copied
    });
    bool ok = true;
    for (auto& n : got) ok = ok && whole(n);
    check(held && ok && got.empty() && r == 5, "a note overwritten in the middle of its copy is lost, not mixed");
    drain(*c, &r, [&](const Note& n) { got.push_back(n); }, noHold);
    ok = got.size() == (size_t) kRing;
    for (size_t k = 0; ok && k < got.size(); ++k) ok = whole(got[k]) && got[k].samplePos == 5 + (int64_t) k;
    check(ok, "the reader then goes on with every note after it");
}

static void writerHeld() {
    auto c = std::make_unique<Channel>();
    const uint64_t late = c->widx.fetch_add(1);       // takes index 0, then is held up before it writes
    uint64_t r = 0;
    int calls = 0;
    drain(*c, &r, [&](const Note&) { ++calls; }, noHold);
    check(calls == 0 && r == 0, "a note not written yet is waited for");

    for (int k = 1; k <= kRing; ++k) send(*c, k);     // the last one takes the late writer's entry
    write(*c, late, 0, 100, 0, 3);
    Note n {};
    check(read(*c, kRing, n, noHold) == Got::note && whole(n) && n.samplePos == kRing,
          "a writer a whole ring late leaves the newer note alone");

    // the same writer held up after its claim instead: it still stores into the newer note's entry
    c->ev[0].wallNs.store(3);
    check(read(*c, kRing, n, noHold) == Got::lost, "an entry a late writer wrote into is lost, not mixed");
    r = kRing - 1;
    std::vector<Note> got;
    send(*c, kRing + 1);
    drain(*c, &r, [&](const Note& x) { got.push_back(x); }, noHold);
    check(got.size() == 2 && got[0].samplePos == kRing - 1 && got[1].samplePos == kRing + 1,
          "the reader steps over it to the next note");
}

static void threads() {
    constexpr int kWriters = 3;
    constexpr int64_t kEach = 300000;
    auto c = std::make_unique<Channel>();
    std::atomic<int> running { kWriters };
    std::vector<std::thread> ws;
    for (int t = 0; t < kWriters; ++t)
        ws.emplace_back([&, t] {
            for (int64_t k = 0; k < kEach; ++k) send(*c, k * kWriters + t);
            running.fetch_sub(1);
        });
    uint64_t r = 0;
    int64_t last[kWriters] = { -1, -1, -1 }, got = 0, bad = 0, turns = 0;
    const auto take = [&](const Note& n) {
        ++got;
        if (!whole(n)) { ++bad; return; }
        int64_t& l = last[n.samplePos % kWriters];
        if (n.samplePos <= l) ++bad;
        l = n.samplePos;
    };
    while (running.load() > 0) {
        drain(*c, &r, take, [&] { if (++turns % 5000 == 0) std::this_thread::sleep_for(std::chrono::microseconds(200)); });
        if (turns % 3 == 0) std::this_thread::yield();
    }
    for (auto& w : ws) w.join();
    drain(*c, &r, take, noHold);
    std::printf("      %lld of %lld notes read, %lld bad\n", (long long) got, (long long) (kWriters * kEach), (long long) bad);
    check(bad == 0 && got > 0, "three writers lapping a slow reader: every note read is whole and in order");
    check(r == (uint64_t) (kWriters * kEach), "the reader ends at the newest note");
}

static void mapping() {
    check(mapBlock(-1) == nullptr, "no object: no block");
    std::string path = (std::getenv("TMPDIR") ? std::getenv("TMPDIR") : "/tmp") + std::string("/otgate-ring-XXXXXX");
    const int fd = mkstemp(path.data());
    check(fd >= 0, "a scratch file");
    if (fd < 0) return;
    rlimit was {};
    getrlimit(RLIMIT_FSIZE, &was);
    rlimit small = was;
    small.rlim_cur = 4096;                            // ftruncate past this fails
    std::signal(SIGXFSZ, SIG_IGN);
    setrlimit(RLIMIT_FSIZE, &small);
    Block* const tooSmall = mapBlock(dup(fd));
    setrlimit(RLIMIT_FSIZE, &was);
    check(tooSmall == nullptr, "an object that cannot be sized: no block");
    int gone = dup(fd);
    close(gone);
    check(mapBlock(gone) == nullptr, "an object that cannot be read: no block");
    Block* a = mapBlock(dup(fd));
    Block* b = mapBlock(dup(fd));
    check(a && b, "a new object is sized and mapped, and mapped again as it is");
    if (a && b) {
        send(a->ch[15], 42);
        uint64_t r = 0;
        int64_t pos = -1;
        drain(b->ch[15], &r, [&](const Note& n) { pos = n.samplePos; }, noHold);
        check(pos == 42, "a note sent through one mapping is read through the other");
    }
    if (a) munmap(a, sizeof(Block));
    if (b) munmap(b, sizeof(Block));
    close(fd);
    unlink(path.c_str());
}

int main() {
    readerBehind();
    readerHeldMidCopy();
    writerHeld();
    threads();
    mapping();
    if (failures) std::printf("%d failed\n", failures); else std::printf("all pass\n");
    return failures ? 1 : 0;
}
