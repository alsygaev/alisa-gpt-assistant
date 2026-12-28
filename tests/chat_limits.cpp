// Compile against the exact runtime headers. No account or network is needed.
#include "settings.hpp"
#include <cassert>
#include <iostream>

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    const auto path = fs::path(argv[1]) / "chat-test.json";
    Settings chats(path);
    auto first = chats.select("open");
    assert(first.at("confirmed") == false);
    auto id = first.at("id").get<std::string>();
    chats.update(id, {{"conversation_id", "synthetic-conversation"},
                      {"parent_message_id", "synthetic-parent"}}, "synthetic-account");
    chats.rename(id, "Тестовый разговор");
    for (int i = 1; i < 64; ++i) chats.select("new");
    const auto before = chats.view();
    assert(before.at("chats").size() == 64);
    try {
        chats.select("new");
        return 3;
    } catch (const std::runtime_error &error) {
        assert(std::string(error.what()) == "chat_limit");
    }
    Settings restored(path);
    assert(restored.view() == before);
    auto selected = restored.select("select", id);
    assert(selected.at("account_id") == "synthetic-account");
    assert(selected.at("confirmed") == true);
    assert(selected.at("title") == "Тестовый разговор");
    assert(restored.select("previous").at("id") == before.at("selected"));
    assert(restored.select("previous").at("id") == id);
    std::cout << "64 conversations, refused 65th, state restored" << std::endl;
}
