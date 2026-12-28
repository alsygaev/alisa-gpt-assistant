#pragma once
// Test-only substitutes for the remote service, WebRTC and sound device.
// The real daemon, settings, command queue and HTTP server run unchanged.
#include "common.hpp"
#include "effects.hpp"
#include <cassert>
#include <deque>
#include <functional>
#include <future>
#include <thread>
#include <curl/curl.h>

inline size_t http_body(char *, size_t, size_t, void *) { std::abort(); }

inline json ensure_web_auth(const fs::path &, std::atomic<bool> *) {
    return {{"account_id", "synthetic-owner"}};
}

struct PcmOutput {
    explicit PcmOutput(const char *) { throw std::logic_error("unexpected real playback"); }
    void write(short *, int) {}
    void drain() {}
};

struct CallOptions {
    std::string voice, device, microphone, conversation_id, parent_message_id, voice_session_id;
    std::function<void()> connected;
    std::function<void(const json &)> update;
};

inline std::atomic<bool> delay_first{false};
inline std::promise<void> waiting, callback_done, release_callback, finish_call;

class VoiceCall {
    CallOptions options;
    std::atomic<bool> stopped{false};
public:
    explicit VoiceCall(CallOptions opts) : options(std::move(opts)) {}
    void check() {}
    void interrupt() {}
    bool speaking() { return false; }
    void stop() { stopped = true; }
    json stats() { return json::object(); }
    json run(const json &) {
        assert(options.device == "null" && options.microphone.empty());
        if (delay_first.exchange(false)) {
            waiting.set_value();
            release_callback.get_future().wait();
            assert(stopped);
            options.connected();
            callback_done.set_value();
            finish_call.get_future().wait();
        } else {
            options.update({{"conversation_id", "synthetic-conversation"},
                            {"voice_session_id", "synthetic-voice"},
                            {"parent_message_id", "synthetic-parent"}});
            options.connected();
            while (!stopped) std::this_thread::sleep_for(std::chrono::milliseconds(2));
        }
        return json::object();
    }
};
