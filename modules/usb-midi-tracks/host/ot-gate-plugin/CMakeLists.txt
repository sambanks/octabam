cmake_minimum_required(VERSION 3.22)
project(OTGatePlugins VERSION 0.1.0)
set(CMAKE_OSX_ARCHITECTURES "arm64;x86_64" CACHE STRING "")
set(CMAKE_OSX_DEPLOYMENT_TARGET "11.0" CACHE STRING "")

# the note ring's test: Shared.h alone, no JUCE. With -DOTGATE_RING_ONLY=ON nothing else is built.
option(OTGATE_TEST "build the test host and the ring test" OFF)
option(OTGATE_RING_ONLY "build only the ring test" OFF)
if(OTGATE_TEST OR OTGATE_RING_ONLY)
  enable_testing()
  find_package(Threads REQUIRED)
  add_executable(OTGateRingTest test/RingTest.cpp)
  target_include_directories(OTGateRingTest PRIVATE src)
  target_compile_features(OTGateRingTest PRIVATE cxx_std_17)
  target_link_libraries(OTGateRingTest PRIVATE Threads::Threads)
  add_test(NAME ring COMMAND OTGateRingTest)
endif()
if(OTGATE_RING_ONLY)
  return()
endif()

include(FetchContent)
FetchContent_Declare(juce GIT_REPOSITORY https://github.com/juce-framework/JUCE.git GIT_TAG 8.0.4 GIT_SHALLOW TRUE)
FetchContent_MakeAvailable(juce)

function(otgate_target tgt name code synth src)
  juce_add_plugin(${tgt}
    COMPANY_NAME siddely
    PLUGIN_MANUFACTURER_CODE Sdly
    PLUGIN_CODE ${code}
    PRODUCT_NAME "${name}"
    FORMATS AU VST3
    IS_SYNTH ${synth}
    NEEDS_MIDI_INPUT ${synth}
    COPY_PLUGIN_AFTER_BUILD TRUE)
  target_sources(${tgt} PRIVATE ${src})
  target_include_directories(${tgt} PRIVATE src)
  target_compile_features(${tgt} PRIVATE cxx_std_17)
  target_compile_definitions(${tgt} PUBLIC JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0 JUCE_VST3_CAN_REPLACE_VST2=0
)
  target_link_libraries(${tgt} PRIVATE juce::juce_audio_utils
    PUBLIC juce::juce_recommended_config_flags juce::juce_recommended_lto_flags juce::juce_recommended_warning_flags)
endfunction()

otgate_target(OTGate       "OT Gate"        OtGt FALSE src/Gate.cpp)
otgate_target(OTGateSource "OT Gate Source" OtGs TRUE  src/Source.cpp)

# a test host: loads the built VST3s in one process and checks the gate edges (not shipped)
if(OTGATE_TEST)
  juce_add_console_app(OTGateHostTest PRODUCT_NAME "OTGateHostTest")
  target_sources(OTGateHostTest PRIVATE test/HostTest.cpp)
  target_compile_definitions(OTGateHostTest PRIVATE JUCE_PLUGINHOST_VST3=1 JUCE_WEB_BROWSER=0 JUCE_USE_CURL=0)
  target_link_libraries(OTGateHostTest PRIVATE juce::juce_audio_utils PUBLIC juce::juce_recommended_config_flags)
endif()
