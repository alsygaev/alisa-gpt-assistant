#include "daemon.hpp"
#include <iostream>

using namespace std::chrono_literals;

int main(int argc, char **argv) {
    fs::path state = fs::path(argv[1]) / "synthetic";
    fs::create_directories(state);
    VoiceDaemon daemon(state, true);
    if (argc == 4) {
        ControlServer panel(std::stoi(argv[3]), state, [&]{ return daemon.status(); },
                            [&](const json &cmd){ return daemon.submit(cmd); });
        panel.run();
        return 0;
    }
    auto wait_for = [&](const std::string &phase) {
        auto until = Clock::now() + 3s;
        while (daemon.status()["phase"] != phase) {
            assert(Clock::now() < until);
            std::this_thread::sleep_for(2ms);
        }
    };
    delay_first = true;
    daemon.submit({{"action", "open"}});
    assert(waiting.get_future().wait_for(3s) == std::future_status::ready);
    assert(daemon.status()["phase"] == "connecting");
    assert(daemon.submit({{"action", "open"}}).at("already_open") == true);
    daemon.submit({{"action", "close"}});
    release_callback.set_value();
    assert(callback_done.get_future().wait_for(3s) == std::future_status::ready);
    // Pause the old call inside run() so cleanup cannot hide a late activation.
    assert(daemon.status()["phase"] == "stopping");
    finish_call.set_value();
    wait_for("idle");
    daemon.submit({{"action", "open"}});
    wait_for("active");
    assert(daemon.status()["calls"] == 2);
    daemon.submit({{"action", "close"}});
    wait_for("idle");
    std::cout << "Late connection ignored, subsequent call active and closed" << std::endl;
}
