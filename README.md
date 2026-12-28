# Alisa GPT Assistant

Цель проекта — дать владельцу Яндекс Станции возможность переключаться между Алисой и ChatGPT Voice одной фразой. По команде «Алиса, открой чат» Станция должна продолжить выбранный разговор. После команды «Алиса, закрой чат» или при обрыве связи управление звуком должно вернуться к Алисе.

**Статус проекта — спецификации OpenSpec готовы, реализация ещё не начата.** Установщика, голосового клиента и готовых сборок здесь пока нет. Эталон для независимой реализации — [Alisa Voice 0.3.12](https://github.com/rison1337/Alisa-ChatGPT-voice-assistant/tree/a0850352a1ad289e318019927ffba51de6da6953), коммит `a0850352`.

[Все спецификации](openspec/README.md) · [Архитектура](openspec/changes/recreate-alisa-voice/design.md) · [Задачи](openspec/changes/recreate-alisa-voice/tasks.md) · [План приёмки](openspec/changes/recreate-alisa-voice/acceptance.md) · [Результаты проверки эталона](openspec/changes/recreate-alisa-voice/evidence/verification.md)

## Как должен работать ассистент

Для каждой колонки выбирают один из двух режимов. В обоих пользователь говорит в микрофон Станции и слышит ответ через её динамик. Для разговора нужны интернет и доступ к ChatGPT Voice. В эталоне владелец [входит в аккаунт через браузер](openspec/changes/recreate-alisa-voice/specs/account-session/spec.md) без отдельного API-ключа.

| Режим | Где работает клиент | Когда нужен компьютер | Какие модели допускает установщик эталона |
|---|---|---|---|
| [Нативный (`native`)](openspec/changes/recreate-alisa-voice/specs/native-voice/spec.md) | На Станции, связь с Voice через WebRTC | Для настройки с Linux x86_64 или Windows x64. Затем ПК можно выключить | Лайт 1, Лайт 2, Мини 2, Мини 3, Станция 2. Для Миди поддержка экспериментальная |
| [Браузерный мост (`bridge`)](openspec/changes/recreate-alisa-voice/specs/browser-bridge/spec.md) | В отдельном браузере Chromium на ПК | Постоянно. Нужен Linux x86_64 с PulseAudio или совместимым интерфейсом PipeWire | Лайт 2 и Мини 2 |

Допуск модели установщиком ещё не подтверждает работу конкретной прошивки. Для каждой комбинации модели, прошивки, ОС и режима предусмотрены [испытания на устройстве](openspec/changes/recreate-alisa-voice/acceptance.md). В этом проекте их пока не проводили.

### Голосовые команды по умолчанию

| Фраза | Ожидаемый результат |
|---|---|
| «Алиса, открой чат» | Открыть выбранный разговор. Повторная команда не создаёт второй вызов. |
| «Алиса, создай новый чат» | Начать новый разговор и запомнить предыдущий. |
| «Алиса, открой предыдущий чат» | Вернуться к предыдущему разговору. Повторная команда переключает обратно. |
| «Алиса, закрой чат» | Завершить вызов и вернуть звук Алисе. Клиент остаётся готов к следующей команде. |

Фразы можно будет менять. [Правила распознавания](openspec/changes/recreate-alisa-voice/specs/voice-control/spec.md) описывают точное совпадение, обработку повторов и прерывание ответа. [Подсветка и дисплей](openspec/changes/recreate-alisa-voice/specs/station-feedback/spec.md) должны показывать состояние диалога с учётом возможностей модели. Аппаратное отключение микрофона имеет приоритет в обоих режимах.

## Быстрый старт без колонки

Для чтения достаточно открыть [описание проекта](openspec/changes/recreate-alisa-voice/proposal.md) и [каталог требований](openspec/README.md). Для проверки на компьютере понадобятся Git, доступ к репозиторию и Node.js **22.20.0 или новее** с `npm` и `npx`. При первом запуске `npx` загрузит OpenSpec CLI 2.4.2 из npm. Аккаунт ChatGPT и SSH для этой проверки не нужны.

Клонируйте репозиторий. Если он уже есть на диске, откройте его корневую папку и переходите к проверке.

```bash
git clone https://github.com/alsygaev/alisa-gpt-assistant.git
cd alisa-gpt-assistant
```

Проверьте активное изменение `recreate-alisa-voice` и посмотрите состояние разработки.

```bash
npx --yes --package=@fission-ai/openspec@2.4.2 openspec validate recreate-alisa-voice --strict --no-interactive
npx --yes --package=@fission-ai/openspec@2.4.2 openspec status --change recreate-alisa-voice
npx --yes --package=@fission-ai/openspec@2.4.2 openspec instructions apply --change recreate-alisa-voice --json
```

| Команда | Что проверить в выводе |
|---|---|
| `validate` | Сообщение `Change 'recreate-alisa-voice' is valid` подтверждает корректность структуры OpenSpec. |
| `status` | `4/4 artifacts complete` означает, что готовы описание, спецификации, архитектура и задачи. |
| `instructions apply` | В JSON поле `progress` показывает ход реализации. На старте открыты все 48 задач. Команда выводит инструкции и сама код не меняет. |

## С чего начать разработку

В активном изменении **10 спецификаций, 46 требований и 148 сценариев**. Они лежат в [папке изменения](openspec/changes/recreate-alisa-voice/specs/). Каталог `openspec/specs/` заполняется при архивировании завершённого изменения.

1. Прочитайте [цели и границы](openspec/changes/recreate-alisa-voice/proposal.md), затем [схему компонентов и матрицу устройств](openspec/changes/recreate-alisa-voice/design.md). В [карте источников](openspec/changes/recreate-alisa-voice/evidence/sources.md) можно найти код эталона по идентификатору требования.
2. Начните с задачи **1.1** в [плане работ](openspec/changes/recreate-alisa-voice/tasks.md). Для требований [CLI-1 и CLI-2](openspec/changes/recreate-alisa-voice/specs/cli-profiles/spec.md) проверьте первый запуск на Linux, выбор режима, отказ при выборе моста на Windows и отмену действия в меню.
3. Реализуйте общие компоненты из разделов 1–4. Для тестов используйте временные профили, управляемые часы и имитаторы Станции и сервиса Voice. После этого нативный клиент и мост можно разрабатывать независимо.
4. Для каждой задачи сопоставьте условия `WHEN` и результат `THEN` с тестом. Отмечайте пункт в `tasks.md` после проверки. Для сквозных проверок пройдите разделы A–F [плана приёмки](openspec/changes/recreate-alisa-voice/acceptance.md), затем заполните таблицу испытаний на оборудовании в разделе G.

## Как сверить данные с исходным проектом

Этот шаг нужен, если вы проверяете происхождение требований или меняете [эталонные данные](openspec/changes/recreate-alisa-voice/evidence/reference.json). Потребуются Python 3.10+ и отдельная копия исходного проекта. Скрипт импортирует Python-модули эталона, поэтому используйте доверенную копию без локальных правок.

Выполните команды из корня `alisa-gpt-assistant` на Linux. Первые две команды создают соседнюю папку `alisa-voice-reference` и выбирают нужную версию. Если эта версия уже есть на диске, выполните только последнюю команду, указав путь к ней.

```bash
git clone --no-checkout --filter=blob:none -c core.autocrlf=false https://github.com/rison1337/Alisa-ChatGPT-voice-assistant.git ../alisa-voice-reference
git -C ../alisa-voice-reference checkout --detach a0850352a1ad289e318019927ffba51de6da6953
python3 -B openspec/changes/recreate-alisa-voice/evidence/check_reference.py ../alisa-voice-reference
```

Ожидаемый результат — `Проверено примеров — 44. Данные совпали с ревизией a0850352`. При ошибке версии проверьте коммит командой `git -C ../alisa-voice-reference rev-parse HEAD`.

Сверка подтверждает соответствие сохранённых примеров и метаданных исходному коду. Работу микрофона, голосовой ответ и возврат Алисы проверяют отдельно. Подробности и известные расхождения в манифестах сборки приведены в [отчёте](openspec/changes/recreate-alisa-voice/evidence/verification.md).

## Перед испытаниями на Станции

- Используйте своё устройство с уже настроенным доступом `root` по SSH. Получение такого доступа выходит за рамки проекта. Сохраните резервную копию настроек, проверьте [условия установки](openspec/changes/recreate-alisa-voice/specs/station-install/spec.md) и [порядок отката](openspec/changes/recreate-alisa-voice/specs/release-lifecycle/spec.md).
- Держите локальную панель управления в доверенной сети. В эталоне она использует HTTP на порту `18080` без TLS. Не открывайте этот порт в интернет.
- Если для GPT [обязателен VPN](openspec/changes/recreate-alisa-voice/specs/gpt-network/spec.md), проверьте отказ туннеля. Голосовой сеанс должен закрыться без перехода на прямое соединение, а Алиса и SSH должны остаться доступны.
- Для автоматических тестов используйте синтетические данные. Не добавляйте в Git и отчёты ключи SSH, пароли, файлы cookie, данные аккаунтов, записи разговоров или дампы устройств.
- Сопоставьте [результат диагностики](openspec/changes/recreate-alisa-voice/specs/voice-diagnostics/spec.md) с реальным разговором. Проверьте двустороннюю речь, физическое отключение микрофона, прерывание ответа, возврат Алисы после сбоя и запуск после перезагрузки.
