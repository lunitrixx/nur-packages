// Headless end-to-end check for the AudioGridder VST3 plugin.
//
// The plugin is restored from a state that asks the AudioGridder server to load one remote effect. A 1 kHz
// sine is rendered through the plugin, and the program fails unless the output is non-silent and differs from
// the input. Usage: AudioGridderE2EHost <plugin.vst3> <state.json>
#include <juce_audio_processors/juce_audio_processors.h>
#include <cmath>
#include <iostream>
#include <vector>

namespace {

constexpr double sampleRate = 48000.0;
constexpr int blockSize = 256;
constexpr double sineFrequency = 1000.0;
constexpr float sineAmplitude = 0.5f;
constexpr int warmUpTimeoutMs = 90000;
constexpr int measureBlocks = 400;
// Real-time pacing: the remote effect answers within one block period, a host that renders faster than real time
// makes the plugin time out on its server requests and pass silence.
constexpr int blockPeriodMs = (int) (1000.0 * blockSize / sampleRate);

double rmsOf (const std::vector<float>& samples)
{
    double sum = 0.0;
    for (auto s : samples)
        sum += (double) s * (double) s;
    return std::sqrt (sum / (double) juce::jmax<size_t> (1, samples.size()));
}

} // namespace

int main (int argc, char* argv[])
{
    juce::ScopedJuceInitialiser_GUI juceInitialiser;

    if (argc != 3)
    {
        std::cerr << "usage: " << argv[0] << " <plugin.vst3> <state.json>" << std::endl;
        return 2;
    }

    const juce::File pluginFile (argv[1]);
    const juce::File stateFile (argv[2]);

    juce::AudioPluginFormatManager formats;
    formats.addFormat (new juce::VST3PluginFormat());

    juce::OwnedArray<juce::PluginDescription> descriptions;
    formats.getFormat (0)->findAllTypesForFile (descriptions, pluginFile.getFullPathName());

    if (descriptions.isEmpty())
    {
        std::cerr << "no plugin found in " << pluginFile.getFullPathName() << std::endl;
        return 1;
    }

    juce::String error;
    auto plugin = formats.createPluginInstance (*descriptions[0], sampleRate, blockSize, error);

    if (plugin == nullptr)
    {
        std::cerr << "failed to create plugin: " << error << std::endl;
        return 1;
    }

    // A JUCE VST3 instance takes its state as XML: the plugin's own state bytes (JSON) are the base64 text of the
    // IComponent element, as JUCE writes them in getStateInformation.
    const auto json = stateFile.loadFileAsString();
    juce::XmlElement vst3State ("VST3PluginState");
    vst3State.createNewChildElement ("IComponent")->addTextElement (juce::MemoryBlock (json.toRawUTF8(), json.getNumBytesAsUTF8()).toBase64Encoding());

    juce::MemoryBlock stateBlock;
    juce::AudioProcessor::copyXmlToBinary (vst3State, stateBlock);
    plugin->setStateInformation (stateBlock.getData(), (int) stateBlock.getSize());

    plugin->prepareToPlay (sampleRate, blockSize);

    const int numChannels = juce::jmax (plugin->getTotalNumInputChannels(), plugin->getTotalNumOutputChannels());
    juce::AudioBuffer<float> buffer (numChannels, blockSize);
    juce::MidiBuffer midi;

    std::vector<float> inputLeft;
    std::vector<float> outputLeft;
    std::vector<float> outputRight;
    std::vector<float> difference;
    double phase = 0.0;
    const double phaseIncrement = 2.0 * juce::MathConstants<double>::pi * sineFrequency / sampleRate;

    auto renderBlock = [&] (std::vector<float>* collectInput, std::vector<float>* collectOutputLeft,
                            std::vector<float>* collectOutputRight, std::vector<float>* collectDifference)
    {
        buffer.clear();
        for (int i = 0; i < blockSize; ++i)
        {
            const auto sample = (float) (sineAmplitude * std::sin (phase));
            phase += phaseIncrement;
            for (int ch = 0; ch < juce::jmin (2, numChannels); ++ch)
                buffer.setSample (ch, i, sample);
            if (collectInput != nullptr)
                collectInput->push_back (sample);
        }

        const auto input = juce::AudioBuffer<float> (buffer);
        plugin->processBlock (buffer, midi);

        for (int i = 0; i < blockSize; ++i)
        {
            const auto out = buffer.getSample (0, i);
            if (collectOutputLeft != nullptr)
                collectOutputLeft->push_back (out);
            if (collectOutputRight != nullptr && numChannels > 1)
                collectOutputRight->push_back (buffer.getSample (1, i));
            if (collectDifference != nullptr)
                collectDifference->push_back (out - input.getSample (0, i));
        }
    };

    // The server loads the remote effect asynchronously: render until the output has been non-silent for a
    // full window of blocks, which only happens once the remote effect processes the signal.
    const auto start = juce::Time::getMillisecondCounter();
    bool connected = false;
    std::vector<float> recent;
    constexpr size_t warmUpWindow = 50 * (size_t) blockSize;

    while (juce::Time::getMillisecondCounter() - start < (juce::uint32) warmUpTimeoutMs)
    {
        std::vector<float> probe;
        renderBlock (nullptr, &probe, nullptr, nullptr);
        recent.insert (recent.end(), probe.begin(), probe.end());
        if (recent.size() > warmUpWindow)
            recent.erase (recent.begin(), recent.end() - (std::ptrdiff_t) warmUpWindow);

        if (recent.size() == warmUpWindow && rmsOf (recent) > 0.05)
        {
            connected = true;
            break;
        }
        juce::Thread::sleep (blockPeriodMs);
    }

    if (! connected)
    {
        std::cerr << "output stayed silent for " << warmUpTimeoutMs << " ms: the remote effect did not load"
                  << std::endl;
        return 1;
    }

    for (int i = 0; i < measureBlocks; ++i)
    {
        renderBlock (&inputLeft, &outputLeft, &outputRight, &difference);
        juce::Thread::sleep (blockPeriodMs);
    }

    const double inputRms = rmsOf (inputLeft);
    const double outputRms = rmsOf (outputLeft);
    const double differenceRms = rmsOf (difference);

    std::cout << "plugin: " << descriptions[0]->name << " (" << descriptions[0]->pluginFormatName << ")" << std::endl;
    std::cout << "input RMS (left): " << inputRms << std::endl;
    std::cout << "output RMS (left): " << outputRms << std::endl;
    std::cout << "output minus input RMS (left): " << differenceRms << std::endl;

    if (outputRms < 0.05)
    {
        std::cerr << "FAIL: output is silent or nearly silent" << std::endl;
        return 1;
    }

    if (differenceRms < 0.02)
    {
        std::cerr << "FAIL: output is unchanged by the remote effect" << std::endl;
        return 1;
    }

    std::cout << "PASS: the remote effect changed a non-silent output" << std::endl;
    return 0;
}
