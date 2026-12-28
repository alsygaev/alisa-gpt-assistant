# Карта требований и исходников

Каждая строка указывает, где в [выбранном коммите](https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/tree/a0850352a1ad289e318019927ffba51de6da6953) искать реализацию и примеры её проверки. Заголовки ведут к локальным спецификациям. Буквы A–G обозначают разделы [плана приёмки](../acceptance.md).

Ссылки на тесты означают, что в файле есть относящиеся к теме фикстуры или проверки. Они могут покрывать только часть требования. Фактически выполненная выборка описана в [отчёте](verification.md).


## [cli-profiles](../specs/cli-profiles/spec.md)

| Требование | Реализация | Тесты и приёмка |
|---|---|---|
| CLI-1 Выбор режима и первый запуск | [`cli.py L305`][s1] · [`cli.py L243`][s2] | [`test_installation_flow.py`][s3] |
| CLI-2 Управление из терминала | [`ui.py L92`][s4] · [`menus.py L61`][s5] | [`test_terminal_ui.py`][s6] |
| CLI-3 Изоляция профилей | [`devices.py L41`][s7] · [`state.py L4`][s8] | [`test_native_devices.py`][s9] · [`test_state_encoding.py`][s10] |
| CLI-4 Совместимость компонентов | [`devices.py L126`][s11] | [`test_native_devices.py`][s12] |

## [station-install](../specs/station-install/spec.md)

| Требование | Реализация | Тесты и приёмка |
|---|---|---|
| INS-1 Проверенное подключение | [`ssh_setup.py L40`][s13] · [`winssh.py L8`][s14] | [`test_ssh_setup.py`][s15] · [`test_credential_broker.py`][s16] |
| INS-2 Допуск модели и прошивки | [`firmware.py L9`][s17] · [`doctor.py L11`][s18] | [`test_firmware_policy.py`][s19] · [`test_doctor_models.py`][s20] |
| INS-3 Обязательные ресурсы | [`storage.py L40`][s21] · [`doctor.py L55`][s22] | [`test_storage_and_remove.py`][s23] · [`test_dependencies.py`][s24] |
| INS-4 Предпросмотр и целостность | [`install.py L16`][s25] · [`deploy.py L37`][s26] · [`bridge.py L116`][s27] | [`test_firmware_policy.py`][s28] |
| INS-5 Замена комплекта и восстановление | [`install.py L39`][s29] · [`ssh.py L50`][s30] | [`test_native_update.py`][s31] · [`test_bridge_update.py`][s32] · [`test_atomic_upload.py`][s33] |

## [account-session](../specs/account-session/spec.md)

| Требование | Реализация | Тесты и приёмка |
|---|---|---|
| ACC-1 Вход владельца | [`login_browser.py L80`][s34] · [`accounts.py L92`][s35] | [`test_login_browser.py`][s36] |
| ACC-2 Проверка нативной сессии | [`accounts.py L51`][s37] · [`web_auth.hpp`][s38] | [`test_login_browser.py`][s39] · [`unit.cpp`][s40] |
| ACC-3 Отдельный профиль моста | [`accounts.py L91`][s41] · [`browser_login.py`][s42] | [`test_login_browser.py`][s43] |
| ACC-4 Явный выход | [`accounts.py L146`][s44] | Проверить выход с двумя аккаунтами по B |

## [voice-control](../specs/voice-control/spec.md)

| Требование | Реализация | Тесты и приёмка |
|---|---|---|
| CTL-1 Четыре настраиваемых действия | [`state.py L47`][s45] · [`native_agent.c L213`][s46] · [`custom_commands.h`][s47] | [`test_cli.py`][s48] · [`test_native_switching.py`][s49] |
| CTL-2 Единственный владелец | [`runtime.py L165`][s50] · [`run.sh`][s51] · [`profile.sh L39`][s52] | [`test_runtime_status.py`][s53] · Стенд C для тайм-аута профиля |
| CTL-3 Приоритет Алисы и аудиофокус | [`children.hpp L54`][s54] · [`tts_gate.c L23`][s55] · [`voice.py L84`][s56] | [`test_native_music.py`][s57] · [`test_native_focus.py`][s58] · [`test_tts_gate.py`][s59] |
| CTL-4 Автозапуск | [`autostart.py L42`][s60] · [`boot.sh`][s61] | [`test_vpn_startup.py`][s62] · [`test_cli.py`][s63] |

## [native-voice](../specs/native-voice/spec.md)

| Требование | Реализация | Тесты и приёмка |
|---|---|---|
| NAT-1 Последовательность вызовов | [`daemon.hpp L32`][s64] · [`daemon.hpp L154`][s65] | [`voice_state.cpp`][s66] · Стенд C для гонок |
| NAT-2 История и выбор чатов | [`settings.hpp L14`][s67] · [`daemon.hpp L56`][s68] | [`unit.cpp`][s69] |
| NAT-3 Голос и поток аудио | [`voice_call.hpp L267`][s70] · [`voice_call.hpp L450`][s71] · [`deploy.py L46`][s72] | [`test_native_vqe_gain.py`][s73] · [`audio.cpp`][s74] · [`neteq.cpp`][s75] |
| NAT-4 Завершение со стороны Voice | [`voice_state.hpp`][s76] · [`voice_call.hpp L420`][s77] | [`voice_state.cpp`][s78] |
| NAT-5 Защищённое управление в локальной сети | [`http_server.hpp L49`][s79] · [`daemon.hpp L123`][s80] | [`unit.cpp`][s81] · Стенд C для HTTP |

## [browser-bridge](../specs/browser-bridge/spec.md)

| Требование | Реализация | Тесты и приёмка |
|---|---|---|
| BRG-1 Готовность голосового окна | [`browser_control.py L187`][s82] · [`bridge.py L296`][s83] | [`test_browser_health.py`][s84] · [`test_browser_audio.py`][s85] · [`test_voice_intro.py`][s86] |
| BRG-2 Указатели разговора | [`browser_control.py L19`][s87] · [`browser_control.py L231`][s88] | [`test_gain_and_resume.py`][s89] |
| BRG-3 Свежесть аудио | [`microphone_transport.py`][s90] · [`bridge.py L402`][s91] · [`audio_gain.py`][s92] | [`test_microphone_transport.py`][s93] · [`test_gain_and_resume.py`][s94] |
| BRG-4 Защита потока воспроизведения | [`packet_audio.py`][s95] · [`packet_playback.c`][s96] | [`test_packet_audio.py`][s97] |
| BRG-5 Завершение диалога | [`voice.py L162`][s98] · [`voice.py L339`][s99] · [`bridge.py L583`][s100] | [`test_voice_lifecycle.py`][s101] |

## [station-feedback](../specs/station-feedback/spec.md)

| Требование | Реализация | Тесты и приёмка |
|---|---|---|
| LED-1 Стили и паузы | [`effects.hpp`][s102] · [`lighting.py L17`][s103] · [`indicator.sh L98`][s104] | [`test_lighting_scope.py`][s105] · [`test_native_indicator.py`][s106] |
| LED-2 Особенности моделей | [`indicator.sh L30`][s107] · [`clock-eyes.sh`][s108] · [`midi-clock.sh`][s109] | [`test_mini2_mute_indicator.py`][s110] · [`test_mini3_display.py`][s111] · [`test_midi_indicator.py`][s112] · [`test_station2_integration.py`][s113] |
| LED-3 Предпросмотр | [`lighting.py L30`][s114] · [`display.py L16`][s115] | [`test_lighting_preview.py`][s116] · [`test_display_settings.py`][s117] |
| LED-4 Применение изменений | [`cli.py L90`][s118] · [`runtime.py L114`][s119] | [`test_live_preferences.py`][s120] · [`test_combined_preferences.py`][s121] |

## [gpt-network](../specs/gpt-network/spec.md)

| Требование | Реализация | Тесты и приёмка |
|---|---|---|
| NET-1 Место проверки сети | [`network.py L25`][s122] | [`test_country_check.py`][s123] |
| NET-2 Выбор независимых серверов | [`vless.py L208`][s124] · [`vpn.py L9`][s125] | [`test_vpn_auto_nodes.py`][s126] · [`test_cli.py`][s127] |
| NET-3 Применение сети | [`vpn.py L27`][s128] · [`vpn.py L113`][s129] | [`test_vpn_management.py`][s130] |
| NET-4 Изоляция маршрутов | [`vpn.sh L34`][s131] · [`vpn.sh L100`][s132] · [`mark.c`][s133] | [`test_vpn_startup.py`][s134] |
| NET-5 Выбор ICE и STUN | [`run.sh L64`][s135] · [`voice_call.hpp L246`][s136] · [`cli.py L143`][s137] | [`test_native_ice_binding.py`][s138] · [`test_stun_retry.py`][s139] |

## [voice-diagnostics](../specs/voice-diagnostics/spec.md)

| Требование | Реализация | Тесты и приёмка |
|---|---|---|
| DIA-1 Достоверный статус | [`runtime.py L19`][s140] · [`errors.py`][s141] | [`test_runtime_status.py`][s142] |
| DIA-2 Ограниченный отчёт захвата | [`runtime.py L57`][s143] · [`accounts.py L30`][s144] · [`web_auth.hpp`][s145] | [`test_cli.py`][s146] · [`voice_diagnostics.cpp`][s147] |
| DIA-3 Проверка native | [`cli.py L117`][s148] · [`voice_call.hpp L299`][s149] | [`test_stun_retry.py`][s150] · [`test_installation_flow.py`][s151] · Порог проверяется по E |
| DIA-4 Проверка bridge | [`cli.py L102`][s152] · [`voice_probe.py`][s153] | [`test_voice_probe.py`][s154] · Порог проверяется по E |
| DIA-5 Изолированная проверка разработчика | [`probe-isolated.sh`][s155] · [`probe_audio.hpp`][s156] · [`main.cpp L67`][s157] | [`test_isolated_voice_probe.py`][s158] · [`voice_diagnostics.cpp`][s159] |

## [release-lifecycle](../specs/release-lifecycle/spec.md)

| Требование | Реализация | Тесты и приёмка |
|---|---|---|
| REL-1 Комплект поставки | [`release.py L10`][s160] · [`bundle_windows.py`][s161] · [`app_install.py L63`][s162] | [`test_bootstrap.py`][s163] · [`test_updates.py`][s164] |
| REL-2 Предложение обновления | [`updates.py L92`][s165] · [`updates.py L282`][s166] | [`test_updates.py`][s167] |
| REL-3 Границы транзакции | [`updates.py L211`][s168] · [`update_worker.py L66`][s169] | [`test_updates.py`][s170] · [`test_native_devices.py`][s171] |
| REL-4 Восстановление | [`update_worker.py L108`][s172] · [`app_install.py L113`][s173] | [`test_updates.py`][s174] · [`test_update_worker.py`][s175] |
| REL-5 Удаление режима | [`uninstall.py L7`][s176] · [`uninstall.py L24`][s177] | [`test_storage_and_remove.py`][s178] |

## Сборка и происхождение

- [Сборка Linux и ARMhf][build] и [точные ревизии зависимостей][deps].
- [Комплект ARMhf из репозитория][manifest], [сценарий его сборки][pack] и [устаревший корневой манифест][old].
- [Зависимости и лицензии][third], [границы проверки прошивок][fw], [экспериментальная поддержка Миди][midi] и [отдельный исходник Street][street].

[build]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/docs/development.md
[deps]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/docs/native-dependencies.json
[manifest]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/assets/native/manifest.json
[pack]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/scripts/package.py
[old]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/package-manifest.json
[third]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/THIRD-PARTY.md
[fw]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/docs/firmware-compatibility.md
[midi]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/docs/station-midi.md
[street]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/station/vqe_tap_mango_dsp.c
[s1]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/cli.py#L305
[s2]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/cli.py#L243
[s3]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_installation_flow.py#L1
[s4]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/ui.py#L92
[s5]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/menus.py#L61
[s6]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_terminal_ui.py#L1
[s7]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/devices.py#L41
[s8]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/state.py#L4
[s9]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_native_devices.py#L1
[s10]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_state_encoding.py#L1
[s11]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/devices.py#L126
[s12]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_native_devices.py#L1
[s13]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/ssh_setup.py#L40
[s14]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/winssh.py#L8
[s15]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_ssh_setup.py#L1
[s16]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/windows/tests/test_credential_broker.py#L1
[s17]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/firmware.py#L9
[s18]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/doctor.py#L11
[s19]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_firmware_policy.py#L1
[s20]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_doctor_models.py#L1
[s21]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/storage.py#L40
[s22]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/doctor.py#L55
[s23]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_storage_and_remove.py#L1
[s24]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_dependencies.py#L1
[s25]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/install.py#L16
[s26]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tools/deploy.py#L37
[s27]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/bridge.py#L116
[s28]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_firmware_policy.py#L1
[s29]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/install.py#L39
[s30]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/ssh.py#L50
[s31]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_native_update.py#L1
[s32]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_bridge_update.py#L1
[s33]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_atomic_upload.py#L1
[s34]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/login_browser.py#L80
[s35]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/accounts.py#L92
[s36]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_login_browser.py#L1
[s37]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/accounts.py#L51
[s38]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/web_auth.hpp#L1
[s39]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_login_browser.py#L1
[s40]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tests/unit.cpp#L1
[s41]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/accounts.py#L91
[s42]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/browser_login.py#L1
[s43]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_login_browser.py#L1
[s44]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/accounts.py#L146
[s45]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/state.py#L47
[s46]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/station/native_agent.c#L213
[s47]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/station/custom_commands.h#L1
[s48]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_cli.py#L1
[s49]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/tests/test_native_switching.py#L1
[s50]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/runtime.py#L165
[s51]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/station/run.sh#L1
[s52]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/station/profile.sh#L39
[s53]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_runtime_status.py#L1
[s54]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/children.hpp#L54
[s55]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/station/tts_gate.c#L23
[s56]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/voice.py#L84
[s57]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_native_music.py#L1
[s58]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/tests/test_native_focus.py#L1
[s59]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/tests/test_tts_gate.py#L1
[s60]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/autostart.py#L42
[s61]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/station/boot.sh#L1
[s62]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_vpn_startup.py#L1
[s63]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_cli.py#L1
[s64]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/daemon.hpp#L32
[s65]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/daemon.hpp#L154
[s66]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tests/voice_state.cpp#L1
[s67]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/settings.hpp#L14
[s68]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/daemon.hpp#L56
[s69]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tests/unit.cpp#L1
[s70]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/voice_call.hpp#L267
[s71]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/voice_call.hpp#L450
[s72]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tools/deploy.py#L46
[s73]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_native_vqe_gain.py#L1
[s74]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tests/audio.cpp#L1
[s75]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tests/neteq.cpp#L1
[s76]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/voice_state.hpp#L1
[s77]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/voice_call.hpp#L420
[s78]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tests/voice_state.cpp#L1
[s79]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/http_server.hpp#L49
[s80]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/daemon.hpp#L123
[s81]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tests/unit.cpp#L1
[s82]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/browser_control.py#L187
[s83]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/bridge.py#L296
[s84]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/tests/test_browser_health.py#L1
[s85]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/tests/test_browser_audio.py#L1
[s86]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/tests/test_voice_intro.py#L1
[s87]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/browser_control.py#L19
[s88]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/browser_control.py#L231
[s89]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/tests/test_gain_and_resume.py#L1
[s90]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/microphone_transport.py#L1
[s91]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/bridge.py#L402
[s92]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/audio_gain.py#L1
[s93]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/tests/test_microphone_transport.py#L1
[s94]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/tests/test_gain_and_resume.py#L1
[s95]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/packet_audio.py#L1
[s96]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/station/packet_playback.c#L1
[s97]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/tests/test_packet_audio.py#L1
[s98]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/voice.py#L162
[s99]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/voice.py#L339
[s100]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/bridge.py#L583
[s101]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/bridge/tests/test_voice_lifecycle.py#L1
[s102]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/effects.hpp#L1
[s103]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/lighting.py#L17
[s104]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/station/indicator.sh#L98
[s105]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_lighting_scope.py#L1
[s106]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_native_indicator.py#L1
[s107]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/station/indicator.sh#L30
[s108]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/station/clock-eyes.sh#L1
[s109]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/station/midi-clock.sh#L1
[s110]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_mini2_mute_indicator.py#L1
[s111]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_mini3_display.py#L1
[s112]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_midi_indicator.py#L1
[s113]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_station2_integration.py#L1
[s114]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/lighting.py#L30
[s115]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/display.py#L16
[s116]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_lighting_preview.py#L1
[s117]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_display_settings.py#L1
[s118]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/cli.py#L90
[s119]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/runtime.py#L114
[s120]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_live_preferences.py#L1
[s121]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_combined_preferences.py#L1
[s122]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/network.py#L25
[s123]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_country_check.py#L1
[s124]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/vless.py#L208
[s125]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/vpn.py#L9
[s126]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_vpn_auto_nodes.py#L1
[s127]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_cli.py#L1
[s128]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/vpn.py#L27
[s129]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/vpn.py#L113
[s130]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_vpn_management.py#L1
[s131]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/station/vpn.sh#L34
[s132]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/station/vpn.sh#L100
[s133]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/station/mark.c#L1
[s134]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_vpn_startup.py#L1
[s135]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/station/run.sh#L64
[s136]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/voice_call.hpp#L246
[s137]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/cli.py#L143
[s138]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_native_ice_binding.py#L1
[s139]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_stun_retry.py#L1
[s140]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/runtime.py#L19
[s141]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/errors.py#L1
[s142]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_runtime_status.py#L1
[s143]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/runtime.py#L57
[s144]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/accounts.py#L30
[s145]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/web_auth.hpp#L1
[s146]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_cli.py#L1
[s147]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tests/voice_diagnostics.cpp#L1
[s148]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/cli.py#L117
[s149]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/voice_call.hpp#L299
[s150]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_stun_retry.py#L1
[s151]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_installation_flow.py#L1
[s152]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/cli.py#L102
[s153]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/voice_probe.py#L1
[s154]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_voice_probe.py#L1
[s155]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tools/probe-isolated.sh#L1
[s156]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/probe_audio.hpp#L1
[s157]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/native/main.cpp#L67
[s158]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_isolated_voice_probe.py#L1
[s159]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/engines/native/tests/voice_diagnostics.cpp#L1
[s160]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/scripts/release.py#L10
[s161]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/scripts/bundle_windows.py#L1
[s162]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/app_install.py#L63
[s163]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_bootstrap.py#L1
[s164]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_updates.py#L1
[s165]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/updates.py#L92
[s166]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/updates.py#L282
[s167]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_updates.py#L1
[s168]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/updates.py#L211
[s169]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/scripts/update_worker.py#L66
[s170]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_updates.py#L1
[s171]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_native_devices.py#L1
[s172]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/scripts/update_worker.py#L108
[s173]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/app_install.py#L113
[s174]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_updates.py#L1
[s175]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/windows/tests/test_update_worker.py#L1
[s176]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/uninstall.py#L7
[s177]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/alisa_cli/uninstall.py#L24
[s178]: https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/blob/a0850352a1ad289e318019927ffba51de6da6953/tests/test_storage_and_remove.py#L1
