// OT Gate: on each split track. Opens while the last note-on on its Track (MIDI channel) is one of its
// slots, closes on a note-on of any other slot; nothing chosen = open on every note. Notes come from
// OT Gate Source (Shared.h), already moved by the Source's Offset. When the audio has to wait for its
// notes (Offset below one block), the gate delays its audio and reports that latency to the host.
// Follow: Notes = the notes drive the gate, and while the host records it writes its state to the Gate
// parameter (only then, so playback never overrides a lane); Automation = the gate plays the Gate parameter
// only (its lane), no Source needed, no latency.
// Memory: while the transport plays with Follow notes, the gate remembers each of its switches by song position
// (saved with the set; a replayed stretch replaces what it held there). An offline render (Bounce, Freeze,
// Export), where the Source does not run, plays that memory with Follow notes, or the lane with Follow
// automation (or when nothing is remembered). Live's own recording of the Gate lane was not reliable (its
// timing moved by tens of ms between takes, a touch recorded nothing), so the lane is for viewing and drawing.
#include <juce_audio_utils/juce_audio_utils.h>
#include "Shared.h"

namespace {
constexpr int kSlots = 8;
juce::StringArray slotNames() {
    juce::StringArray a { "-" };
    for (int i = 1; i <= 128; ++i) a.add(juce::String(i));
    return a;
}
juce::String slotId(int i) { return "slot" + juce::String(i + 1); }
}

class GateProcessor : public juce::AudioProcessor, private juce::Timer {
public:
    GateProcessor()
        : AudioProcessor(BusesProperties().withInput("Input", juce::AudioChannelSet::stereo(), true)
                                          .withOutput("Output", juce::AudioChannelSet::stereo(), true)),
          state(*this, nullptr, "OTGate", layout()) {
        track = state.getRawParameterValue("track");
        learn = state.getRawParameterValue("learn");
        fadeIn = state.getRawParameterValue("fadein");
        fadeOut = state.getRawParameterValue("fadeout");
        follow = state.getRawParameterValue("follow");
        gateRaw = state.getRawParameterValue("gate");
        gateParam = state.getParameter("gate");
        for (int i = 0; i < kSlots; ++i) slot[i] = state.getRawParameterValue(slotId(i));
        otgate::block();
        startTimerHz(20);
    }
    ~GateProcessor() override { stopTimer(); }

    static juce::AudioProcessorValueTreeState::ParameterLayout layout() {
        juce::AudioProcessorValueTreeState::ParameterLayout l;
        l.add(std::make_unique<juce::AudioParameterInt>(juce::ParameterID { "track", 1 }, "Track", 1, 16, 1));
        for (int i = 0; i < kSlots; ++i)
            l.add(std::make_unique<juce::AudioParameterChoice>(juce::ParameterID { slotId(i), 1 },
                                                               "Slot " + juce::String(i + 1), slotNames(), 0));
        l.add(std::make_unique<juce::AudioParameterBool>(juce::ParameterID { "learn", 1 }, "Learn", false));
        l.add(std::make_unique<juce::AudioParameterFloat>(juce::ParameterID { "fadein", 1 }, "Fade In",
            juce::NormalisableRange<float>(0.0f, 100.0f, 0.1f), 5.0f, juce::AudioParameterFloatAttributes().withLabel("ms")));
        l.add(std::make_unique<juce::AudioParameterFloat>(juce::ParameterID { "fadeout", 1 }, "Fade Out",
            juce::NormalisableRange<float>(0.0f, 100.0f, 0.1f), 3.0f, juce::AudioParameterFloatAttributes().withLabel("ms")));
        l.add(std::make_unique<juce::AudioParameterChoice>(juce::ParameterID { "follow", 1 }, "Follow",
            juce::StringArray { "Notes", "Automation" }, 0));
        l.add(std::make_unique<juce::AudioParameterBool>(juce::ParameterID { "gate", 1 }, "Gate", false,
            juce::AudioParameterBoolAttributes().withStringFromValueFunction(
                [](bool v, int) { return juce::String(v ? "open" : "closed"); })));
        return l;
    }

    const juce::String getName() const override { return "OT Gate"; }

    void prepareToPlay(double sr, int maxBlock) override {
        rate = sr;
        safety = juce::jmax(64, maxBlock);
        const int cap = (int) (sr * 0.6) + 2 * safety + 1;
        delay.setSize(2, cap);
        delay.clear();
        wpos = 0;
        pending.clear();
        pending.reserve(4096);
        { const juce::SpinLock::ScopedLockType sl(memLock); mem.reserve(1 << 16); }
        laneQ.clear(); laneQ.reserve(256); written = -1;
        latency = -1;
        updateLatency(follow->load() > 0.5f);
    }
    void releaseResources() override {}
    bool isBusesLayoutSupported(const BusesLayout& l) const override {
        auto i = l.getMainInputChannelSet(), o = l.getMainOutputChannelSet();
        return i == o && (o == juce::AudioChannelSet::mono() || o == juce::AudioChannelSet::stereo());
    }

    void processBlock(juce::AudioBuffer<float>& buf, juce::MidiBuffer&) override {
        juce::ScopedNoDenormals nd;
        const int n = buf.getNumSamples(), nch = juce::jmin(buf.getNumChannels(), 2);
        const bool laneMode = follow->load() > 0.5f;
        const bool offline = isNonRealtime();
        bool haveMem;
        { const juce::SpinLock::ScopedLockType sl(memLock); haveMem = !mem.empty(); }
        const bool byMem = offline && !laneMode && haveMem;
        const bool byLane = laneMode || (offline && !byMem);
        updateLatency(laneMode);
        const int D = latency;

        // the clocks: the song position while playing, else the time
        const int64_t wall0 = otgate::nowNs();
        int64_t pos0 = -1;
        bool recording = false;
        if (auto* ph = getPlayHead())
            if (auto p = ph->getPosition()) {
                if (p->getIsPlaying() && p->getTimeInSamples().hasValue()) pos0 = *p->getTimeInSamples();
                recording = p->getIsRecording();
            }
        if (pos0 >= 0 && pos0 != nextPos) dropPlayed();              // a jump, a loop or a start
        nextPos = pos0 >= 0 ? pos0 + n : -1;

        // the new notes
        const int ch = (int) track->load() - 1;
        if (ch != readCh) { readCh = ch; readIdx = otgate::head(ch); pending.clear(); }
        // the slots
        bool any = false;
        uint64_t want[2] = { 0, 0 };
        for (int i = 0; i < kSlots; ++i) {
            const int s = (int) slot[i]->load();                     // 0 = "-", k = note k-1
            if (s > 0) { any = true; want[(s - 1) >> 6] |= 1ull << ((s - 1) & 63); }
        }

        // Notes: Gate follows the gate whenever the transport plays (Live did not report recording to the AU;
        // the lane is for viewing: bounces play the memory). Each switch is written Lane delay from when its
        // audio leaves the gate; it is known when its note arrives (Offset ahead), so the delay may be negative.
        const bool writing = !byLane && pos0 >= 0;
        seenPlaying.store(pos0 >= 0); seenRecording.store(recording); seenPos.store(pos0);
        if (!writing) { laneQ.clear(); written = -1; predicted = -1; }
        const auto* blk = otgate::block();
        const int64_t laneSm = blk ? (int64_t) std::llround((double) blk->laneNs.load(std::memory_order_relaxed) * rate / 1e9) : 0;

        otgate::drain(ch, &readIdx, [&](const otgate::Note& e) {
            if (learn->load() > 0.5f) learned.store(e.note);
            if (byLane) return;
            if (pending.size() >= 4096) pending.erase(pending.begin());
            pending.push_back(e);
            if (writing && e.samplePos >= 0) {
                const int st = (!any || ((want[e.note >> 6] >> (e.note & 63)) & 1ull)) ? 1 : 0;
                if (predicted < 0) predicted = open ? 1 : 0;
                if (st != predicted && laneQ.size() < 256) laneQ.push_back({ e.samplePos + D + laneSm, st != 0 });
                predicted = st;
            }
        });
        const float upStep = stepFor(fadeIn->load()), downStep = stepFor(fadeOut->load());

        if (byLane || byMem) pending.clear();
        if (byLane) open = gateRaw->load() > 0.5f;
        const bool remembering = !offline && !laneMode && pos0 >= 0;
        bool memLocked = false;
        size_t mi = 0;
        if (byMem || remembering) {
            memLock.enter(); memLocked = true;
            if (byMem && pos0 >= 0) {          // the switch in force at the block's first audio sample
                mi = (size_t) (std::upper_bound(mem.begin(), mem.end(), std::make_pair(pos0 - D, (uint8_t) 255)) - mem.begin());
                open = mi > 0 && mem[mi - 1].second;
            }
            if (remembering) {                 // this stretch is played again: forget what it held
                const auto a = std::lower_bound(mem.begin(), mem.end(), std::make_pair(pos0 - D, (uint8_t) 0));
                const auto b = std::lower_bound(a, mem.end(), std::make_pair(pos0 - D + n, (uint8_t) 0));
                mem.erase(a, b);
                memAt = (size_t) (a - mem.begin());
                const bool before = memAt > 0 && mem[memAt - 1].second;
                if (before != open) { mem.insert(mem.begin() + (long) memAt, { pos0 - D, (uint8_t) open }); ++memAt; }
            }
        }
        size_t next = 0;
        auto* L = buf.getWritePointer(0);
        auto* R = nch > 1 ? buf.getWritePointer(1) : nullptr;
        const int cap = delay.getNumSamples();
        auto* dl = delay.getWritePointer(0);
        auto* dr = delay.getWritePointer(1);
        for (int i = 0; i < n; ++i) {
            // the notes due for the audio leaving now: its time is (now + i - D)
            const int64_t tPos = pos0 >= 0 ? pos0 + i - D : -1;
            const int64_t tWall = wall0 + (int64_t) ((i - D) * 1e9 / rate);
            if (byMem && pos0 >= 0)
                while (mi < mem.size() && mem[mi].first <= tPos) open = mem[mi++].second;
            while (next < pending.size()) {
                const auto& e = pending[next];
                const bool due = (e.samplePos >= 0 && tPos >= 0) ? e.samplePos <= tPos : e.wallNs <= tWall;
                if (!due) break;
                const bool was = open;
                open = !any || ((want[e.note >> 6] >> (e.note & 63)) & 1ull);
                if (remembering && open != was && mem.size() < kMemMax) { mem.insert(mem.begin() + (long) memAt, { tPos, (uint8_t) open }); ++memAt; }
                lastNote.store(e.note);
                ++next;
            }
            float xl = L[i], xr = R ? R[i] : xl;
            if (D > 0) {
                dl[wpos] = xl; dr[wpos] = xr;
                int rp = wpos - D; if (rp < 0) rp += cap;
                xl = dl[rp]; xr = dr[rp];
                if (++wpos == cap) wpos = 0;
            }
            if (open) gain = juce::jmin(1.0f, gain + upStep); else gain = juce::jmax(0.0f, gain - downStep);
            L[i] = xl * gain;
            if (R) R[i] = xr * gain;
        }
        if (next) pending.erase(pending.begin(), pending.begin() + (long) next);
        if (memLocked) { memCount.store((int) mem.size()); memLock.exit(); }
        isOpen.store(open);
        // the writes due by the end of this block; the first block writes the state it starts in
        if (writing) {
            if (written < 0) { written = open ? 1 : 0; gateParam->setValueNotifyingHost(written ? 1.0f : 0.0f); }
            size_t k = 0;
            while (k < laneQ.size() && laneQ[k].first < pos0 + n) {
                if ((int) laneQ[k].second != written) { written = laneQ[k].second; gateParam->setValueNotifyingHost(written ? 1.0f : 0.0f); }
                ++k;
            }
            if (k) laneQ.erase(laneQ.begin(), laneQ.begin() + (long) k);
        }
    }

    juce::AudioProcessorEditor* createEditor() override;
    bool hasEditor() const override { return true; }
    bool acceptsMidi() const override { return false; }
    bool producesMidi() const override { return false; }
    double getTailLengthSeconds() const override { return 0; }
    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram(int) override {}
    const juce::String getProgramName(int) override { return {}; }
    void changeProgramName(int, const juce::String&) override {}
    void getStateInformation(juce::MemoryBlock& d) override {
        auto t = state.copyState();
        juce::MemoryBlock m;
        {
            const juce::SpinLock::ScopedLockType sl(memLock);
            for (auto& [p, v] : mem) { int64_t q = p; m.append(&q, 8); m.append(&v, 1); }
        }
        t.setProperty("memory", m.toBase64Encoding(), nullptr);
        if (auto x = t.createXml()) copyXmlToBinary(*x, d);
    }
    void setStateInformation(const void* d, int n) override {
        auto x = getXmlFromBinary(d, n);
        if (!x) return;
        auto t = juce::ValueTree::fromXml(*x);
        juce::MemoryBlock m;
        std::vector<std::pair<int64_t, uint8_t>> got;
        if (m.fromBase64Encoding(t.getProperty("memory").toString()))
            for (size_t i = 0; i + 9 <= m.getSize(); i += 9) {
                int64_t p; uint8_t v;
                std::memcpy(&p, (const char*) m.getData() + i, 8); std::memcpy(&v, (const char*) m.getData() + i + 8, 1);
                got.push_back({ p, v });
            }
        std::sort(got.begin(), got.end());
        t.removeProperty("memory", nullptr);
        state.replaceState(t);
        const juce::SpinLock::ScopedLockType sl(memLock);
        mem.swap(got);
        memCount.store((int) mem.size());
    }
    void forget() { const juce::SpinLock::ScopedLockType sl(memLock); mem.clear(); memCount.store(0); }
    std::atomic<int> memCount { 0 };
    std::atomic<bool> seenPlaying { false }, seenRecording { false };
    std::atomic<int64_t> seenPos { -1 };

    juce::AudioProcessorValueTreeState state;
    std::atomic<int> lastNote { -1 };
    std::atomic<bool> isOpen { false };
    int latencyMs() const { return (int) std::lround(juce::jmax(0, latency) * 1000.0 / rate); }

private:
    float stepFor(float ms) const { return ms <= 0.0f ? 1.0f : (float) (1000.0 / (ms * rate)); }

    // The audio leaving now is checked against notes stamped D samples ago; a note stamped at most one block
    // ahead of its own block is then always already here.
    void updateLatency(bool byLane) {
        const auto* b = otgate::block();
        const int64_t offNs = b ? b->offsetNs.load(std::memory_order_relaxed) : 0;
        if (byLane) { if (latency != 0) { latency = 0; setLatencySamples(0); } return; }
        const int off = (int) std::llround((double) offNs * rate / 1e9);
        const int want = juce::jlimit(0, delay.getNumSamples() - safety - 1, safety - off);
        if (want != latency) { latency = want; setLatencySamples(want); }
    }

    void dropPlayed() {
        laneQ.clear(); predicted = -1;
        pending.erase(std::remove_if(pending.begin(), pending.end(),
                                     [](const otgate::Note& e) { return e.samplePos >= 0; }), pending.end());
    }

    // Learn, on the message thread: the next note fills the first empty slot (or finds itself), then Learn ends.
    void timerCallback() override {
        const int nte = learned.exchange(-1);
        if (nte < 0 || learn->load() < 0.5f) return;
        int empty = -1, have = -1;
        for (int i = 0; i < kSlots; ++i) {
            const int s = (int) slot[i]->load();
            if (s == nte + 1) have = i;
            if (s == 0 && empty < 0) empty = i;
        }
        if (have < 0 && empty >= 0)
            if (auto* p = state.getParameter(slotId(empty))) p->setValueNotifyingHost(p->convertTo0to1((float) (nte + 1)));
        if (auto* p = state.getParameter("learn")) p->setValueNotifyingHost(0.0f);
    }

    std::atomic<float>* track = nullptr;
    std::atomic<float>* learn = nullptr;
    std::atomic<float>* fadeIn = nullptr;
    std::atomic<float>* fadeOut = nullptr;
    std::atomic<float>* follow = nullptr;
    std::atomic<float>* gateRaw = nullptr;
    juce::RangedAudioParameter* gateParam = nullptr;
    std::atomic<float>* slot[kSlots] {};
    std::atomic<int> learned { -1 };
    std::vector<otgate::Note> pending;
    static constexpr size_t kMemMax = 1 << 20;
    std::vector<std::pair<int64_t, uint8_t>> mem;   // (song position of the audio, switched to), sorted
    juce::SpinLock memLock;
    size_t memAt = 0;
    std::vector<std::pair<int64_t, bool>> laneQ;   // Gate writes due at a song position
    int written = -1, predicted = -1;
    juce::AudioBuffer<float> delay;
    double rate = 48000;
    int safety = 512, latency = -1, wpos = 0, readCh = -1;
    uint64_t readIdx = 0;
    int64_t nextPos = -1;
    bool open = false;
    float gain = 0.0f;
};

class GateEditor : public juce::AudioProcessorEditor, private juce::Timer {
public:
    explicit GateEditor(GateProcessor& p) : AudioProcessorEditor(p), proc(p) {
        auto& st = p.state;
        add(trackBox, "Track"); trackBox.setSliderStyle(juce::Slider::IncDecButtons);
        trackBox.setIncDecButtonsMode(juce::Slider::incDecButtonsDraggable_Vertical);
        sliders.push_back(std::make_unique<SA>(st, "track", trackBox));
        for (int i = 0; i < kSlots; ++i) {
            slotBox[i].addItemList(slotNames(), 1);
            addAndMakeVisible(slotBox[i]);
            combos.push_back(std::make_unique<CA>(st, slotId(i), slotBox[i]));
        }
        learnBtn.setButtonText("Learn");
        learnBtn.setClickingTogglesState(true);
        addAndMakeVisible(learnBtn);
        buttons.push_back(std::make_unique<BA>(st, "learn", learnBtn));
        add(fin, "Fade In"); fin.setSliderStyle(juce::Slider::LinearBar); fin.setTextValueSuffix(" ms");
        add(fout, "Fade Out"); fout.setSliderStyle(juce::Slider::LinearBar); fout.setTextValueSuffix(" ms");
        sliders.push_back(std::make_unique<SA>(st, "fadein", fin));
        sliders.push_back(std::make_unique<SA>(st, "fadeout", fout));
        forgetBtn.setButtonText("Forget");
        forgetBtn.onClick = [this] { proc.forget(); };
        addAndMakeVisible(forgetBtn);
        followBox.addItemList({ "Follow notes", "Follow automation" }, 1);
        addAndMakeVisible(followBox);
        combos.push_back(std::make_unique<CA>(st, "follow", followBox));
        setSize(360, 240);
        startTimerHz(15);
    }
    void paint(juce::Graphics& g) override {
        g.fillAll(juce::Colour(0xff202020));
        g.setColour(juce::Colours::white);
        g.setFont(15.0f);
        g.drawText("OT Gate", 10, 6, 120, 20, juce::Justification::left);
        g.setColour(open ? juce::Colour(0xff4cd964) : juce::Colour(0xff555555));
        g.fillEllipse(80.0f, 10.0f, 12.0f, 12.0f);
        g.setColour(juce::Colours::lightgrey);
        g.setFont(13.0f);
        for (auto& [c, t] : labels) g.drawText(t, c->getX() - 64, c->getY(), 60, c->getHeight(), juce::Justification::right);
        g.drawText("Slots", 150, 34, 60, 20, juce::Justification::left);
        juce::String s = shown < 0 ? "no note yet" : "last slot " + juce::String(shown + 1);
        if (lat > 0) s << "   latency " << lat << " ms";
        s << "   remembers " << mc << " switches";
        g.drawText(s, 10, 194, 340, 20, juce::Justification::left);
        juce::String t = "host: ";
        t << (pl ? "playing" : "stopped") << (rc ? ", recording" : "") << ", position " << (pos < 0 ? juce::String("-") : juce::String(pos));
        g.setColour(juce::Colours::grey);
        g.drawText(t, 10, 214, 340, 18, juce::Justification::left);
    }
    void resized() override {
        trackBox.setBounds(74, 34, 66, 22);
        fin.setBounds(74, 64, 66, 20);
        fout.setBounds(74, 92, 66, 20);
        learnBtn.setBounds(10, 124, 130, 26);
        followBox.setBounds(10, 160, 140, 24);
        forgetBtn.setBounds(160, 160, 70, 24);
        for (int i = 0; i < kSlots; ++i) slotBox[i].setBounds(150 + (i % 2) * 102, 58 + (i / 2) * 26, 96, 22);
    }
private:
    using SA = juce::AudioProcessorValueTreeState::SliderAttachment;
    using CA = juce::AudioProcessorValueTreeState::ComboBoxAttachment;
    using BA = juce::AudioProcessorValueTreeState::ButtonAttachment;
    void add(juce::Slider& s, const juce::String& t) {
        s.setTextBoxStyle(juce::Slider::TextBoxLeft, false, 40, 20);
        addAndMakeVisible(s);
        labels.push_back({ &s, t });
    }
    void timerCallback() override {
        const int l = proc.lastNote.load(); const bool o = proc.isOpen.load(); const int la = proc.latencyMs();
        const int m = proc.memCount.load();
        const bool p2 = proc.seenPlaying.load(), r2 = proc.seenRecording.load(); const int64_t q = proc.seenPos.load();
        if (l != shown || o != open || la != lat || m != mc || p2 != pl || r2 != rc || q != pos) {
            shown = l; open = o; lat = la; mc = m; pl = p2; rc = r2; pos = q; repaint();
        }
    }
    GateProcessor& proc;
    juce::Slider trackBox, fin, fout;
    juce::ComboBox slotBox[kSlots], followBox;
    juce::TextButton learnBtn, forgetBtn;
    std::vector<std::pair<juce::Component*, juce::String>> labels;
    std::vector<std::unique_ptr<SA>> sliders;
    std::vector<std::unique_ptr<CA>> combos;
    std::vector<std::unique_ptr<BA>> buttons;
    int shown = -1, lat = 0, mc = 0;
    bool pl = false, rc = false;
    int64_t pos = -1;
    bool open = false;
};

juce::AudioProcessorEditor* GateProcessor::createEditor() { return new GateEditor(*this); }
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new GateProcessor(); }
