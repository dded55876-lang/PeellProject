# Dota2Helper v1.0

Windows-помощник для Dota 2: Live Stats через Game State Integration, Draft Helper, Counter Pick, Synergy и Build Helper на данных OpenDota.

## Скачать Windows EXE

Откройте раздел [Releases](https://github.com/dded55876-lang/PeellProject/releases/latest) и скачайте **Dota2Helper.exe**. Сборка публикуется автоматически после успешного запуска workflow.

## Что умеет

- Net Worth (прямое значение GSI, если доступно; иначе оценка по золоту и видимым предметам).
- Золото, KDA, уровень, last hits, denies, таймер и инвентарь.
- Draft Helper: рекомендации героев по контрпикам, синергии и ролям.
- Ситуационные предметы против выбранного пика.
- Популярные сборки героев по статистике OpenDota.
- Прозрачность окна и режим поверх остальных окон.

## Live Stats: настройка Dota 2

1. Запустите Dota2Helper.exe — рядом с программой будет создан файл `gamestate_integration_dota2helper.cfg`.
2. Скопируйте его в `game\\dota\\cfg\\gamestate_integration\\` внутри папки Dota 2.
3. В параметрах запуска Dota 2 укажите `-gamestateintegration`.
4. Перезапустите игру.

Первый запуск требует интернет для загрузки справочников героев и предметов. Кэш хранится рядом с EXE.

## Сборка локально

Установите Python 3.11+, затем запустите `build_exe.bat`. Готовый файл появится в `dist/Dota2Helper.exe`.

## Ограничения

Это MVP. Пики вводятся вручную; таблицы контрпиков и синергии покрывают часть героев. Net Worth может быть приблизительным, если игра не передаёт готовое значение. Приложение использует GSI и публичные данные OpenDota, не читает память игры и не автоматизирует действия.

## Источники данных

- [OpenDota API](https://www.opendota.com/)
- [Dota 2 Game State Integration](https://developer.valvesoftware.com/wiki/Dota_2_Workshop_Tools/Game_State_Integration)
