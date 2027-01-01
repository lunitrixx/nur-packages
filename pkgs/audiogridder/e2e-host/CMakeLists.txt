cmake_minimum_required(VERSION 3.22)

project(AudioGridderE2EHost VERSION 1.0.0)

# Built next to the JUCE checkout of the AudioGridder source tree, so the host runs the same JUCE 9 as the plugin.
add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../JUCE JUCE)

juce_add_console_app(AudioGridderE2EHost PRODUCT_NAME "AudioGridderE2EHost")
juce_generate_juce_header(AudioGridderE2EHost)

target_sources(AudioGridderE2EHost PRIVATE main.cpp)

target_compile_definitions(AudioGridderE2EHost PRIVATE
  JUCE_WEB_BROWSER=0
  JUCE_USE_CURL=0
  JUCE_PLUGINHOST_VST3=1
  JUCE_PLUGINHOST_VST=0
  JUCE_PLUGINHOST_LV2=0
  JUCE_PLUGINHOST_LADSPA=0
  JUCE_DISABLE_ASSERTIONS=1
  JUCE_MODAL_LOOPS_PERMITTED=1)

target_link_libraries(AudioGridderE2EHost PRIVATE
  juce::juce_audio_processors
  juce::juce_recommended_config_flags
  juce::juce_recommended_warning_flags)
