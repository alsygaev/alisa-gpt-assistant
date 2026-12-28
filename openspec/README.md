# Alisa Voice · комплект OpenSpec

**Эталон для Alisa GPT Assistant — Alisa Voice 0.3.12.** Зафиксирован [коммит a0850352](https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/tree/a0850352a1ad289e318019927ffba51de6da6953) репозитория `rison1337/Alisa-ChatGPT-voice-assistant`. Все документы описывают один срез кода.

В изменении `recreate-alisa-voice` 10 спецификаций, 46 требований, 148 сценариев и 48 задач. Реализация находится в [корне репозитория](../README.md). Изменение активно. В [отчёте об испытаниях](../docs/testing.md) приведены текущие результаты и ограничения стенда.

## Пульт Android

В отдельном изменении [android-remote](changes/android-remote/proposal.md) описано приложение Android для управления через локальный API Native. Для него добавлены [четыре требования](changes/android-remote/specs/android-remote/spec.md), [проектирование](changes/android-remote/design.md), [задачи](changes/android-remote/tasks.md) и [результаты испытаний](../android/testing.md). Для проверки всего проекта выполните `openspec validate --all --strict --no-interactive`.

## С чего начать

1. Прочитайте [цель и границы](changes/recreate-alisa-voice/proposal.md) и [архитектуру](changes/recreate-alisa-voice/design.md). В архитектуре приведены матрица устройств, жизненный цикл вызова, интерфейсы, форматы состояния и ограничения сборки.
2. Выполните `python3 alisa.py prepare` и `python3 alisa.py selftest` из корня проекта для проверки реализации. Если проверяете только документы OpenSpec, этот шаг можно пропустить.
3. Проверьте комплект из корня проекта. Для проверки использован CLI `@fission-ai/openspec@2.4.2`.

```bash
openspec validate recreate-alisa-voice --strict --no-interactive
openspec status --change recreate-alisa-voice
openspec instructions apply --change recreate-alisa-voice --json
```

Первая команда должна подтвердить корректность изменения. Вторая показывает четыре готовые части плана. Третья возвращает пути к документам и прогресс задач. Если CLI не установлен, замените `openspec` в начале команды на `npx --yes --package=@fission-ai/openspec@2.4.2 openspec`.

4. Следуйте [задачам](changes/recreate-alisa-voice/tasks.md) и [плану приёмки](changes/recreate-alisa-voice/acceptance.md). Отмечайте реализацию по мере прохождения проверок. Спецификации пока находятся внутри активного изменения как `ADDED Requirements`. Каталог `openspec/specs/` заполняется при архивировании завершённой реализации.

## Спецификации

| Область | Требования | Сценарии |
|---|---:|---:|
| [CLI и профили](changes/recreate-alisa-voice/specs/cli-profiles/spec.md) | 4 | 13 |
| [Совместимость и установка](changes/recreate-alisa-voice/specs/station-install/spec.md) | 5 | 16 |
| [Вход и смена аккаунта](changes/recreate-alisa-voice/specs/account-session/spec.md) | 4 | 10 |
| [Команды, аудиофокус и автозапуск](changes/recreate-alisa-voice/specs/voice-control/spec.md) | 4 | 16 |
| [Нативный клиент и панель](changes/recreate-alisa-voice/specs/native-voice/spec.md) | 5 | 22 |
| [Браузерный мост Linux](changes/recreate-alisa-voice/specs/browser-bridge/spec.md) | 5 | 16 |
| [Подсветка и дисплеи](changes/recreate-alisa-voice/specs/station-feedback/spec.md) | 4 | 12 |
| [Сеть и VPN](changes/recreate-alisa-voice/specs/gpt-network/spec.md) | 5 | 14 |
| [Диагностика голоса](changes/recreate-alisa-voice/specs/voice-diagnostics/spec.md) | 5 | 14 |
| [Выпуск, откат и удаление](changes/recreate-alisa-voice/specs/release-lifecycle/spec.md) | 5 | 15 |
| Всего | 46 | 148 |

## Проверка происхождения

- [Карта требований](changes/recreate-alisa-voice/evidence/sources.md) содержит ссылки на конкретные файлы и строки выбранной ревизии.
- [Эталонные данные](changes/recreate-alisa-voice/evidence/reference.json) включают 44 примера, коды моделей, пары хешей, допустимые голоса, стили и начальные настройки. [Скрипт сверки](changes/recreate-alisa-voice/evidence/check_reference.py) использует локальную копию исходного репозитория.
- [Отчёт](changes/recreate-alisa-voice/evidence/verification.md) разделяет выполненные тесты, проверки с адаптацией окружения и оставшиеся испытания на оборудовании.

**Важная особенность сборки.** Корневой манифест эталона устарел. Формируйте манифест выпуска из содержимого собираемого пакета. В готовом наборе native проверены все 29 файлов ревизии 14, хотя сценарий повторной сборки записывает 13.
