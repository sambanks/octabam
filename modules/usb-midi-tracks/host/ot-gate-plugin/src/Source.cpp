// OT Gate Source: an instrument for the MIDI track that hears the Octatrack (live, or its recorded clips).
// It makes no sound; it hands every note-on to the OT Gates through Shared.h, stamped with the song
// position (transport playing) and the time, both moved by Offset: how much later the audio arrives than
// its note. One Offset for every gate. Lane delay: Live records a plugin's own parameter changes late by a
// steady amount (76 ms on the owner's set, 21 Dec 2026, Live 12.2.7, AU); the gates write Gate this much
// after each switch, so a negative value writes ahead and the lane lands on the audio. A note reaches the
// gates Offset before its audio, so up to that much ahead is possible.
#include <juce_audio_utils/juce_audio_utils.h>
#include "Shared.h"

class SourceProcessor : public juce::AudioProcessor {
public:
    SourceProcessor()
        : AudioProcessor(BusesProperties().withOutput("Output", juce::AudioChannelSet::stereo(), true)),
          state(*this, nullptr, "OTGateSource",
                { std::make_unique<juce::AudioParameterFloat>(juce::ParameterID { "offset", 1 }, "Offset",
                      juce::NormalisableRange<float>(-500.0f, 500.0f, 0.1f), 0.0f,
                      juce::AudioParameterFloatAttributes().withLabel("ms")),
                  std::make_unique<juce::AudioParameterFloat>(juce::ParameterID { "lane", 1 }, "Lane delay",
                      juce::NormalisableRange<float>(-300.0f, 200.0f, 0.1f), -76.0f,
                      juce::AudioParameterFloatAttributes().withLabel("ms")) }) {
        lane = state.getRawParameterValue("lane");
        loadDefaults();
        offset = state.getRawParameterValue("offset");
        otgate::block();
    }
    const juce::String getName() const override { return "OT Gate Source"; }
    void prepareToPlay(double sr, int) override { rate = sr; }
    void releaseResources() override {}
    bool isBusesLayoutSupported(const BusesLayout& l) const override {
        auto o = l.getMainOutputChannelSet();
        return o == juce::AudioChannelSet::mono() || o == juce::AudioChannelSet::stereo();
    }

    void processBlock(juce::AudioBuffer<float>& buf, juce::MidiBuffer& midi) override {
        buf.clear();
        const double offMs = offset->load();
        const int64_t offNs = (int64_t) (offMs * 1e6), offSm = (int64_t) std::llround(offMs * rate / 1000.0);
        if (auto* b = otgate::block()) {
            b->offsetNs.store(offNs, std::memory_order_relaxed);
            b->laneNs.store((int64_t) (lane->load() * 1e6), std::memory_order_relaxed);
        }
        const int64_t wall0 = otgate::nowNs();
        int64_t pos0 = -1;
        if (auto* ph = getPlayHead())
            if (auto p = ph->getPosition())
                if (p->getIsPlaying() && p->getTimeInSamples().hasValue()) pos0 = *p->getTimeInSamples();
        for (const auto m : midi) {
            const auto msg = m.getMessage();
            if (!msg.isNoteOn()) continue;                 // a note-on with velocity 0 is not one
            const int at = m.samplePosition;
            otgate::push(msg.getChannel() - 1, (uint8_t) msg.getNoteNumber(), (uint8_t) msg.getVelocity(),
                         pos0 >= 0 ? pos0 + at + offSm : -1, wall0 + (int64_t) (at * 1e9 / rate) + offNs);
            last.store(msg.getChannel() * 1000 + msg.getNoteNumber());
        }
        midi.clear();
    }

    juce::AudioProcessorEditor* createEditor() override;
    bool hasEditor() const override { return true; }
    bool acceptsMidi() const override { return true; }
    bool producesMidi() const override { return false; }
    double getTailLengthSeconds() const override { return 0; }
    int getNumPrograms() override { return 1; }
    int getCurrentProgram() override { return 0; }
    void setCurrentProgram(int) override {}
    const juce::String getProgramName(int) override { return {}; }
    void changeProgramName(int, const juce::String&) override {}
    void getStateInformation(juce::MemoryBlock& d) override {
        if (auto x = state.copyState().createXml()) copyXmlToBinary(*x, d);
    }
    void setStateInformation(const void* d, int n) override {
        if (auto x = getXmlFromBinary(d, n)) state.replaceState(juce::ValueTree::fromXml(*x));
    }

    // The machine's defaults (Save as default): a new Source starts from them; a Source in a set keeps its own.
    static juce::File defaultsFile() {
        return juce::File::getSpecialLocation(juce::File::userApplicationDataDirectory)
            .getChildFile("Application Support/siddely/OT Gate/defaults.xml");
    }
    void loadDefaults() {
        if (auto x = juce::XmlDocument::parse(defaultsFile()))
            for (auto id : { "offset", "lane" })
                if (x->hasAttribute(id))
                    if (auto* p = state.getParameter(id))
                        p->setValueNotifyingHost(p->convertTo0to1((float) x->getDoubleAttribute(id)));
    }
    bool saveDefaults() {
        juce::XmlElement x("OTGateDefaults");
        x.setAttribute("offset", offset->load());
        x.setAttribute("lane", lane->load());
        auto f = defaultsFile();
        return f.getParentDirectory().createDirectory() && x.writeTo(f);
    }

    juce::AudioProcessorValueTreeState state;
    std::atomic<int> last { -1 };
private:
    std::atomic<float>* offset = nullptr;
    std::atomic<float>* lane = nullptr;
    double rate = 48000;
};

class SourceEditor : public juce::AudioProcessorEditor, private juce::Timer {
public:
    explicit SourceEditor(SourceProcessor& p)
        : AudioProcessorEditor(p), proc(p), attach(p.state, "offset", knob), attachLane(p.state, "lane", laneKnob) {
        for (auto* k : { &knob, &laneKnob }) {
            k->setSliderStyle(juce::Slider::LinearBar);
            k->setTextValueSuffix(" ms");
            addAndMakeVisible(*k);
        }
        saveBtn.setButtonText("Save as default");
        saveBtn.onClick = [this] {
            saved = proc.saveDefaults() ? "saved: new Sources start here" : "could not save";
            repaint();
        };
        addAndMakeVisible(saveBtn);
        setSize(280, 154);
        startTimerHz(10);
    }
    void paint(juce::Graphics& g) override {
        g.fillAll(juce::Colour(0xff202020));
        g.setColour(juce::Colours::white);
        g.setFont(15.0f);
        g.drawText("OT Gate Source", 10, 6, 260, 20, juce::Justification::left);
        g.setColour(juce::Colours::lightgrey);
        g.setFont(13.0f);
        g.drawText("Offset", 10, 34, 50, 20, juce::Justification::left);
        g.drawText("Lane", 10, 62, 50, 20, juce::Justification::left);
        const int l = shown;
        g.drawText(l < 0 ? "waiting for notes"
                         : "last: slot " + juce::String(l % 1000 + 1) + " on channel " + juce::String(l / 1000),
                   10, 94, 260, 20, juce::Justification::left);
        g.setColour(juce::Colours::grey);
        g.drawText(saved, 128, 124, 150, 20, juce::Justification::left);
    }
    void resized() override { knob.setBounds(64, 34, 206, 20); laneKnob.setBounds(64, 62, 206, 20); saveBtn.setBounds(10, 122, 112, 24); }
private:
    void timerCallback() override { int l = proc.last.load(); if (l != shown) { shown = l; repaint(); } }
    SourceProcessor& proc;
    juce::Slider knob, laneKnob;
    juce::TextButton saveBtn;
    juce::String saved;
    juce::AudioProcessorValueTreeState::SliderAttachment attach, attachLane;
    int shown = -1;
};

juce::AudioProcessorEditor* SourceProcessor::createEditor() { return new SourceEditor(*this); }
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new SourceProcessor(); }
