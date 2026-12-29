// Loads the built OT Gate Source and OT Gate (VST3) in one process, as Live does, and checks the gate edges.
#include <juce_audio_utils/juce_audio_utils.h>
#include <thread>

struct Head : juce::AudioPlayHead {
    bool playing = true, recording = false; int64_t pos = 0;
    juce::Optional<PositionInfo> getPosition() const override {
        PositionInfo p; p.setIsPlaying(playing); p.setIsRecording(recording); p.setTimeInSamples(pos); return p;
    }
};

static std::unique_ptr<juce::AudioPluginInstance> load(juce::AudioPluginFormatManager& fm, const juce::String& path, double sr, int bs) {
    juce::OwnedArray<juce::PluginDescription> d; juce::VST3PluginFormat f;
    f.findAllTypesForFile(d, path);
    if (d.isEmpty()) { std::printf("no plugin in %s\n", path.toRawUTF8()); return nullptr; }
    juce::String err; auto p = fm.createPluginInstance(*d[0], sr, bs, err);
    if (!p) std::printf("load failed: %s\n", err.toRawUTF8());
    return p;
}
static void setParam(juce::AudioPluginInstance& p, const juce::String& name, float plain) {
    for (auto* q : p.getParameters())
        if (q->getName(64) == name) {
            auto* r = dynamic_cast<juce::HostedAudioProcessorParameter*>(q);
            float v = plain;
            if (name.startsWith("Slot")) v = plain / 128.0f;               // choice: index / (count-1)
            else if (name == "Track") v = (plain - 1) / 15.0f;
            else if (name == "Offset") v = (plain + 500.0f) / 1000.0f;
            else if (name == "Lane delay") v = (plain + 300.0f) / 500.0f;
            else if (name.startsWith("Fade")) v = plain / 100.0f;
            else if (name == "Follow" || name == "Gate") v = plain;
            q->setValueNotifyingHost(v); (void) r; return;
        }
    std::printf("no param %s\n", name.toRawUTF8());
}

// notes: (input sample, note). Returns the output sample indices where the gain crosses 0.5 up and down.
static void run(juce::AudioPluginInstance& src, juce::AudioPluginInstance& gate, Head& head, bool playing,
                float offsetMs, std::vector<std::pair<int, int>> notes, int total, double sr, int bs) {
    setParam(src, "Offset", offsetMs);
    head.playing = playing; head.pos = 1000000;
    juce::AudioBuffer<float> sb(2, bs), gb(2, bs);
    std::vector<float> out; out.reserve(total);
    for (int b = 0; b * bs < total; ++b) {
        juce::MidiBuffer m;
        for (auto& [at, nt] : notes) if (at >= b * bs && at < (b + 1) * bs) m.addEvent(juce::MidiMessage::noteOn(1, nt, (juce::uint8) 100), at - b * bs);
        sb.clear(); src.processBlock(sb, m);
        for (int c = 0; c < 2; ++c) for (int i = 0; i < bs; ++i) gb.setSample(c, i, 1.0f);
        juce::MidiBuffer none; gate.processBlock(gb, none);
        for (int i = 0; i < bs; ++i) out.push_back(gb.getSample(0, i));
        head.pos += bs;
        if (!playing) std::this_thread::sleep_for(std::chrono::microseconds((int) (bs * 1e6 / sr)));
    }
    const int lat = gate.getLatencySamples();
    std::printf("%s offset %+6.1f ms, gate latency %d samples:", playing ? "playing" : "stopped", offsetMs, lat);
    for (size_t i = 1; i < out.size(); ++i) {
        if (out[i - 1] < 0.5f && out[i] >= 0.5f) std::printf("  opens %zu", i);
        if (out[i - 1] >= 0.5f && out[i] < 0.5f) std::printf("  closes %zu", i);
    }
    std::printf("   (expected edge = note + offset + latency)\n");
}

int main() {
    juce::ScopedJuceInitialiser_GUI init;
    juce::AudioPluginFormatManager fm; fm.addDefaultFormats();
    const double sr = 48000; const int bs = 256;
    const juce::String dir = juce::File::getSpecialLocation(juce::File::userHomeDirectory).getFullPathName() + "/Library/Audio/Plug-Ins/VST3/";
    auto src = load(fm, dir + "OT Gate Source.vst3", sr, bs), gate = load(fm, dir + "OT Gate.vst3", sr, bs);
    if (!src || !gate) return 1;
    Head head; src->setPlayHead(&head); gate->setPlayHead(&head);
    src->prepareToPlay(sr, bs); gate->prepareToPlay(sr, bs);
    setParam(*gate, "Track", 1); setParam(*gate, "Slot 1", 17); setParam(*gate, "Fade In", 0); setParam(*gate, "Fade Out", 0);
    // slot 17 = note 16 at 4000, slot 28 = note 27 at 12000, slot 17 again at 20000
    std::vector<std::pair<int, int>> notes { { 4000, 16 }, { 12000, 27 }, { 20000, 16 } };
    for (float off : { 0.0f, 31.0f, -30.0f, 302.0f }) {
        for (int k = 0; k < 2; ++k) { juce::AudioBuffer<float> b(2, bs); juce::MidiBuffer m; src->processBlock(b, m); gate->processBlock(b, m); }
        run(*src, *gate, head, true, off, notes, 48000, sr, bs);
    }
    run(*src, *gate, head, false, 0.0f, notes, 30000, sr, bs);
    // Follow notes: the Gate parameter follows; Follow automation: only the parameter opens the gate
    {
        auto gateVal = [&] { for (auto* q : gate->getParameters()) if (q->getName(64) == "Gate") return q->getValue(); return -1.0f; };
        setParam(*src, "Offset", 302.0f); setParam(*src, "Lane delay", -76.0f); setParam(*gate, "Follow", 0); setParam(*gate, "Gate", 0);
        head.playing = true; head.recording = false;
        { juce::MidiBuffer m; m.addEvent(juce::MidiMessage::noteOn(1, 27, (juce::uint8) 100), 0); juce::AudioBuffer<float> z(2, bs);
          for (int k = 0; k < 80; ++k) { juce::MidiBuffer mm = k == 0 ? m : juce::MidiBuffer(); z.clear(); src->processBlock(z, mm); juce::MidiBuffer none; gate->processBlock(z, none); head.pos += bs; } }
        head.playing = true; head.recording = true; head.pos = 5000000;
        juce::AudioBuffer<float> b(2, bs); std::vector<float> seen;
        for (int k = 0; k < 120; ++k) {
            juce::MidiBuffer m;
            if (k == 10) m.addEvent(juce::MidiMessage::noteOn(1, 16, (juce::uint8) 100), 0);
            if (k == 60) m.addEvent(juce::MidiMessage::noteOn(1, 27, (juce::uint8) 100), 0);
            b.clear(); src->processBlock(b, m); juce::MidiBuffer none; gate->processBlock(b, none);
            seen.push_back(gateVal()); head.pos += bs;
        }
        for (int k = 120; k < 140; ++k) { juce::MidiBuffer m; b.clear(); src->processBlock(b, m); juce::MidiBuffer none; gate->processBlock(b, none); seen.push_back(gateVal()); head.pos += bs; }
        head.recording = false;
        std::printf("follow notes, Lane delay -76 ms: Gate parameter");
        for (size_t k = 1; k < seen.size(); ++k) if (seen[k] != seen[k - 1]) std::printf("  block %zu -> %.0f", k, seen[k]);
        std::printf("   (expected: the blocks holding note + Offset - 76 ms: opens (2560 + 14496 - 3648) / 256 = 52.4 -> block 52, closes 102.4 -> block 102)\n");
        setParam(*gate, "Follow", 1);
        int opened = -1, closed = -1;
        for (int k = 0; k < 60; ++k) {
            juce::MidiBuffer m;
            if (k == 5) m.addEvent(juce::MidiMessage::noteOn(1, 16, (juce::uint8) 100), 0);   // ignored now
            if (k == 20) setParam(*gate, "Gate", 1);
            if (k == 40) setParam(*gate, "Gate", 0);
            b.clear(); src->processBlock(b, m);
            for (int c = 0; c < 2; ++c) for (int i = 0; i < bs; ++i) b.setSample(c, i, 1.0f);
            juce::MidiBuffer none; gate->processBlock(b, none);
            float o = b.getSample(0, bs - 1);
            if (o >= 0.5f && opened < 0) opened = k;
            if (o < 0.5f && opened >= 0 && closed < 0) closed = k;
            head.pos += bs;
        }
        std::printf("follow automation: opens at block %d, closes at block %d, latency %d   (expected 20, 40, 0)\n",
                    opened, closed, gate->getLatencySamples());
        // follow notes, playing, not recording: the parameter must not move
        setParam(*gate, "Follow", 0); setParam(*gate, "Gate", 0);
        float moved = 0;
        for (int k = 0; k < 120; ++k) {
            juce::MidiBuffer m;
            if (k == 10) m.addEvent(juce::MidiMessage::noteOn(1, 16, (juce::uint8) 100), 0);
            b.clear(); src->processBlock(b, m); juce::MidiBuffer none; gate->processBlock(b, none);
            moved = juce::jmax(moved, gateVal()); head.pos += bs;
        }
        std::printf("follow notes, playing only: Gate parameter max %.0f   (now 1: Gate follows whenever playing)\n", moved);
        // offline render, follow notes: plays the lane
        gate->setNonRealtime(true);
        opened = -1; closed = -1;
        for (int k = 0; k < 60; ++k) {
            if (k == 20) setParam(*gate, "Gate", 1);
            if (k == 40) setParam(*gate, "Gate", 0);
            for (int c = 0; c < 2; ++c) for (int i = 0; i < bs; ++i) b.setSample(c, i, 1.0f);
            juce::MidiBuffer none; gate->processBlock(b, none);
            float o = b.getSample(0, bs - 1);
            if (o >= 0.5f && opened < 0) opened = k;
            if (o < 0.5f && opened >= 0 && closed < 0) closed = k;
            head.pos += bs;
        }
        gate->setNonRealtime(false);
        std::printf("offline render, follow notes: opens at block %d, closes at block %d   (the gate remembers switches from the passes above, so it plays those, not the lane)\n", opened, closed);
    }
    // memory: play once in real time (Follow notes), then render offline with no notes: same output
    {
        setParam(*src, "Offset", 302.0f); setParam(*gate, "Follow", 0); setParam(*gate, "Gate", 0);
        head.playing = true; head.recording = false;
        std::vector<std::pair<int, int>> ns { { 3000, 16 }, { 9000, 27 }, { 15000, 16 }, { 15500, 28 }, { 26000, 16 } };
        auto pass = [&](bool feed, bool offline) {
            gate->setNonRealtime(offline);
            head.pos = 9000000;
            std::vector<float> out;
            juce::AudioBuffer<float> sb(2, bs), gb(2, bs);
            for (int k = 0; k * bs < 48000; ++k) {
                juce::MidiBuffer m;
                if (feed) for (auto& [at, nt] : ns) if (at >= k * bs && at < (k + 1) * bs) m.addEvent(juce::MidiMessage::noteOn(1, nt, (juce::uint8) 100), at - k * bs);
                sb.clear(); src->processBlock(sb, m);
                for (int c = 0; c < 2; ++c) for (int i = 0; i < bs; ++i) gb.setSample(c, i, 1.0f);
                juce::MidiBuffer none; gate->processBlock(gb, none);
                for (int i = 0; i < bs; ++i) out.push_back(gb.getSample(0, i));
                head.pos += bs;
            }
            gate->setNonRealtime(false);
            return out;
        };
        auto edges = [](const std::vector<float>& o) { std::string e; for (size_t i = 1; i < o.size(); ++i) {
            if (o[i-1] < 0.5f && o[i] >= 0.5f) e += " opens " + std::to_string(i);
            if (o[i-1] >= 0.5f && o[i] < 0.5f) e += " closes " + std::to_string(i); } return e; };
        auto live = pass(true, false);
        auto off = pass(false, true);
        double maxd = 0; for (size_t i = 0; i < live.size(); ++i) maxd = std::max(maxd, (double) std::abs(live[i] - off[i]));
        std::printf("memory: real time%s\n        offline  %s\n        max sample difference %.6f   (expected the same edges, 0)\n",
                    edges(live).c_str(), edges(off).c_str(), maxd);
        // state round trip: the memory survives save and load
        juce::MemoryBlock st; gate->getStateInformation(st);
        auto g2 = load(fm, dir + "OT Gate.vst3", sr, bs); g2->setPlayHead(&head); g2->prepareToPlay(sr, bs);
        g2->setStateInformation(st.getData(), (int) st.getSize());
        std::swap(gate, g2);
        auto off2 = pass(false, true);
        std::swap(gate, g2);
        double maxd2 = 0; for (size_t i = 0; i < live.size(); ++i) maxd2 = std::max(maxd2, (double) std::abs(live[i] - off2[i]));
        std::printf("        after save and load into a new instance: max difference %.6f   (expected 0)\n", maxd2);
    }
    // defaults: a defaults file sets a new Source's Offset and Lane delay; a Source with saved state keeps its own
    {
        auto f = juce::File::getSpecialLocation(juce::File::userApplicationDataDirectory).getChildFile("Application Support/siddely/OT Gate/defaults.xml");
        juce::String keep = f.existsAsFile() ? f.loadFileAsString() : juce::String();
        f.getParentDirectory().createDirectory();
        f.replaceWithText("<OTGateDefaults offset=\"31\" lane=\"-92\"/>");
        auto s2 = load(fm, dir + "OT Gate Source.vst3", sr, bs);
        auto get = [](juce::AudioPluginInstance& p, const juce::String& n) { for (auto* q : p.getParameters()) if (q->getName(64) == n) return q->getCurrentValueAsText(); return juce::String("?"); };
        std::printf("defaults file offset 31, lane -92: a new Source shows Offset %s, Lane delay %s\n", get(*s2, "Offset").toRawUTF8(), get(*s2, "Lane delay").toRawUTF8());
        juce::MemoryBlock st; src->getStateInformation(st);
        auto s3 = load(fm, dir + "OT Gate Source.vst3", sr, bs); s3->setStateInformation(st.getData(), (int) st.getSize());
        std::printf("   a Source loaded from a set keeps its own: Offset %s (the set's), Lane delay %s\n", get(*s3, "Offset").toRawUTF8(), get(*s3, "Lane delay").toRawUTF8());
        if (keep.isEmpty()) f.deleteFile(); else f.replaceWithText(keep);
    }
    // CPU: 10 gates, idle, one block each, timed
    std::vector<std::unique_ptr<juce::AudioPluginInstance>> many;
    for (int i = 0; i < 10; ++i) { many.push_back(load(fm, dir + "OT Gate.vst3", sr, bs)); many.back()->setPlayHead(&head); many.back()->prepareToPlay(sr, bs); }
    juce::AudioBuffer<float> b(2, bs); juce::MidiBuffer m; head.playing = true;
    auto t0 = juce::Time::getHighResolutionTicks(); const int blocks = 2000;
    for (int k = 0; k < blocks; ++k) { for (auto& g : many) g->processBlock(b, m); head.pos += bs; }
    double s = juce::Time::highResolutionTicksToSeconds(juce::Time::getHighResolutionTicks() - t0);
    std::printf("10 gates: %.2f%% of one core in real time\n", 100.0 * s / (blocks * bs / sr));
    return 0;
}
