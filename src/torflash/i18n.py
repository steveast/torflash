"""TorFlash: интернационализация (RU→EN) и переводимые константы."""


_LANG = "ru"


_EN: dict[str, str] = {
    # -- tabs & window --
    "Поиск": "Search",
    "Моя раздача": "Library",
    "Флешка": "Flash drive",
    "Настройки": "Settings",
    # -- search tab --
    "Искать": "Search",
    "Источники:": "Sources:",
    "Дублировать на флешку (Movies)": "Copy to flash drive (Movies)",
    "Название фильма, игры, дистрибутива…": "Movie, game, distro name\u2026",
    # -- flash check tooltip --
    "Загрузка всегда идёт в ~/Storage. При включении дополнительно копируем на флешку в /Movies с разбиением для FAT32.": "Download always goes to ~/Storage. When enabled, additionally copies to the flash drive in /Movies with FAT32 splitting.",
    "Папка, куда дополнительно копируем (флешка)": "Folder for additional copy (flash drive)",
    "Найти флешку заново": "Re-detect flash drive",
    "Безопасно извлечь флешку": "Safely eject flash drive",
    # -- library tab --
    "Название": "Name",
    "Размер": "Size",
    "Прогресс": "Progress",
    "Пиров": "Peers",
    "Выберите торрент в списке слева": "Select a torrent from the list on the left",
    "Выберите торрент из списка слева": "Select a torrent from the list on the left",
    "Отмена": "Cancel",
    # -- flash tab --
    "Флешка не подключена": "Flash drive not connected",
    "Обновить": "Refresh",
    "Открыть папку": "Open folder",
    "Безопасно извлечь": "Safely eject",
    "Удалить выбранное": "Delete selected",
    "Удалить все фильмы": "Delete all movies",
    "Отформатировать": "Format",
    "Фильм": "Movie",
    "Частей": "Parts",
    "Изменён": "Modified",
    # -- flash context menu --
    "Открыть": "Open",
    "Удалить с флешки": "Delete from flash drive",
    # -- settings tab --
    "<b>Приложение</b>": "<b>Application</b>",
    "Сворачивать в трей при закрытии окна": "Minimize to tray on window close",
    "Запускать при входе в систему": "Start on login",
    "Скрытый старт (только иконка в трее)": "Hidden start (tray icon only)",
    "Автоматически проверять обновления (раз в сутки)": "Automatically check for updates (daily)",
    "Тема:": "Theme:",
    "Язык:": "Language:",
    "Системная": "System",
    "Светлая": "Light",
    "Тёмная": "Dark",
    "<b>Лимиты скорости</b> (КБ/с, 0 — без ограничений):": "<b>Speed limits</b> (KB/s, 0 = unlimited):",
    " КБ/с": " KB/s",
    "Скачивание ↓:": "Download \u2193:",
    "Раздача ↑:": "Upload \u2191:",
    "<b>Сеть</b>": "<b>Network</b>",
    "socks5://127.0.0.1:1080 или http://proxy:8080": "socks5://127.0.0.1:1080 or http://proxy:8080",
    "Используется для всех запросов (поиск, постеры, обновления)": "Used for all requests (search, posters, updates)",
    "<b>RuTracker</b> (требуется аккаунт):": "<b>RuTracker</b> (account required):",
    "логин на rutracker.org": "rutracker.org username",
    "пароль": "password",
    "Логин:": "Username:",
    "Пароль:": "Password:",
    "Прокси:": "Proxy:",
    "Скачивание всегда идёт в <b>~/Storage</b>. Файлы хранятся там до ручного удаления из вкладки «Моя раздача».": "Downloads always go to <b>~/Storage</b>. Files are stored there until manually removed from the Library tab.",
    # -- library detail --
    "Статус:": "Status:",
    "Размер:": "Size:",
    "Скачано:": "Downloaded:",
    "Скорости:": "Speeds:",
    "Время:": "Time:",
    "Пиры:": "Peers:",
    "Папка:": "Folder:",
    "Отдано:": "Uploaded:",
    "На флешку:": "To flash:",
    "Медиа:": "Media:",
    "Пауза": "Pause",
    "Проверить": "Check",
    "Принудительная проверка пиров на диске": "Force recheck on disk",
    "Файлы": "Files",
    "Выбрать файлы для скачивания (приоритеты)": "Select files for download (priorities)",
    "Папка": "Folder",
    "На флешку": "To flash",
    "Запланировать копирование на флешку (произойдёт при появлении флешки)": "Schedule copy to flash drive (will happen when flash drive is detected)",
    "Удалить": "Remove",
    "Убрать из раздачи (файлы оставить)": "Remove from seeding (keep files)",
    "Удалить + файлы": "Remove + files",
    # -- search detail --
    "Дата:": "Date:",
    "Сиды:": "Seeds:",
    "Личеры:": "Leechers:",
    "Скопировать magnet-ссылку в буфер обмена": "Copy magnet link to clipboard",
    "Скачать .torrent": "Save .torrent",
    "Сохранить .torrent-файл на диск": "Save the .torrent file to disk",
    "Сохранить .torrent": "Save .torrent",
    "Torrent-файлы (*.torrent)": "Torrent files (*.torrent)",
    "У этого источника нет .torrent — используйте magnet": "This source has no .torrent — use magnet",
    "Скачиваю .torrent…": "Downloading .torrent…",
    ".torrent сохранён: {}": ".torrent saved: {}",
    "Не удалось скачать .torrent: {}": "Failed to download .torrent: {}",
    "Сервер вернул не .torrent (нужна авторизация?)": "Server returned non-.torrent (login required?)",
    "Страница": "Page",
    "Скачать → на флешку": "Download \u2192 to flash",
    # -- search table headers --
    "Дата": "Date",
    "Источник": "Source",
    # -- DL states (used in UI) --
    "в очереди": "queued",
    "проверка": "checking",
    "получение метаданных": "fetching metadata",
    "скачивание": "downloading",
    "завершено": "finished",
    "раздача": "seeding",
    "выделение места": "allocating",
    "проверка fastresume": "checking fastresume",
    # -- download progress --
    "Получение метаданных…": "Fetching metadata\u2026",
    "Отменено": "Cancelled",
    "Получение метаданных… пиров: {}": "Fetching metadata\u2026 peers: {}",
    "Метаданные не получены за 3 мин (пиров: {})": "Metadata not received in 3 min (peers: {})",
    "Нет файлов для копирования": "No files to copy",
    "Ошибка: {}": "Error: {}",
    "Ошибка ввода-вывода: {}": "I/O error: {}",
    "Загрузка обновления: {}": "Downloading update: {}",
    # -- tray --
    "Показать": "Show",
    "Настройки…": "Settings\u2026",
    "Проверить обновление… (v{})": "Check for updates\u2026 (v{})",
    "Выход": "Quit",
    "Свёрнуто в трей. Правый клик по иконке — настройки и выход.": "Minimized to tray. Right-click icon for settings and quit.",
    # -- status bar messages --
    "Magnet скопирован": "Magnet copied",
    "KTorrent не найден в PATH": "KTorrent not found in PATH",
    "Открыто в KTorrent": "Opened in KTorrent",
    "Ошибка запуска KTorrent: {}": "KTorrent launch error: {}",
    "Уже скачивается": "Already downloading",
    "Не удалось создать {}: {}": "Failed to create {}: {}",
    "Загрузка отменена": "Download cancelled",
    "Ошибка загрузки: {}": "Download error: {}",
    "Ошибка загрузки": "Download error",
    "Загрузка завершена": "Download complete",
    "Скачано в {}, продолжаю раздачу": "Downloaded to {}, seeding continues",
    "Готово: файлы в {}, раздаются. Управление — на вкладке «Моя раздача».": "Done: files in {}, seeding. Manage in the Library tab.",
    "Скопировано на флешку. Оригинал в ~/Storage, раздаётся.": "Copied to flash drive. Original in ~/Storage, seeding.",
    "Скопировано на флешку": "Copied to flash drive",
    "Ошибка копирования: {}. Файлы скачаны в ~/Storage, раздача идёт.": "Copy error: {}. Files downloaded to ~/Storage, seeding continues.",
    "Копирование отменено": "Copy cancelled",
    "Нет прав на запись в {}": "No write permission for {}",
    "Подготовка…": "Preparing\u2026",
    "Скачивание торрента": "Downloading torrent",
    "Копирование → {}": "Copying \u2192 {}",
    "Поиск в {} источниках…": "Searching in {} sources\u2026",
    "Не выбран ни один источник": "No sources selected",
    "Найдено: {}": "Found: {}",
    "Найдено: {} · ошибок: {}": "Found: {} \u00b7 errors: {}",
    "Поиск не удался: ": "Search failed: ",
    "Флешка не обнаружена — выключаю": "Flash drive not detected \u2014 disabling",
    "Куда копировать": "Copy destination",
    "Найдена флешка: {}": "Flash drive found: {}",
    "Флешка не обнаружена": "Flash drive not detected",
    "Идёт загрузка — дождитесь завершения перед извлечением": "Download in progress \u2014 wait for it to finish before ejecting",
    "Идёт копирование на флешку — дождитесь завершения": "Copy to flash drive in progress \u2014 wait for it to finish",
    "Флешка не смонтирована": "Flash drive not mounted",
    "Не удалось определить устройство для {}": "Failed to determine device for {}",
    "Не удалось размонтировать: {}": "Failed to unmount: {}",
    "Держат: {}": "Held by: {}",
    "Размонтировано, но power-off не сработал: {}. Можно вынимать.": "Unmounted, but power-off failed: {}. Safe to remove.",
    "Флешка извлечена ({}) — можно вынимать": "Flash drive ejected ({}) \u2014 safe to remove",
    "Утилита не найдена: {}": "Utility not found: {}",
    "Флешка безопасно извлечена": "Flash drive safely ejected",
    "⏏ Синхронизация буферов…": "⏏ Syncing buffers…",
    "⏏ Размонтирование…": "⏏ Unmounting…",
    "⏏ Отключение питания устройства…": "⏏ Powering off device…",
    # -- flash tab status messages --
    "Ошибка чтения: {}": "Read error: {}",
    "Идёт загрузка — дождитесь завершения": "Download in progress \u2014 wait for it to finish",
    "Идёт копирование — дождитесь завершения": "Copy in progress \u2014 wait for it to finish",
    "Папка Movies не найдена — нечего удалять": "Movies folder not found \u2014 nothing to delete",
    "Movies пуста": "Movies is empty",
    "Подтвердите: удалить ВСЁ": "Confirm: delete ALL",
    "Удалено все фильмы ({} файлов)": "All movies deleted ({} files)",
    "Удалено файлов: {}": "Files deleted: {}",
    "Удалено {}, ошибок {}: ": "Deleted {}, errors {}: ",
    "Идёт загрузка — дождитесь завершения перед форматированием": "Download in progress \u2014 wait before formatting",
    "Идёт копирование — дождитесь завершения перед форматированием": "Copy in progress \u2014 wait before formatting",
    "Ошибка форматирования: ": "Formatting error: ",
    "Отформатировано, но не удалось примонтировать: ": "Formatted, but failed to mount: ",
    "Флешка отформатирована (FAT32, метка «{}»)": "Flash drive formatted (FAT32, label \u00ab{}\u00bb)",
    "Подтвердите удаление ({})": "Confirm deletion ({})",
    "Будет удалено фильмов: {} ({} файлов, {}). Нажмите ещё раз для подтверждения.": "Movies to delete: {} ({} files, {}). Click again to confirm.",
    "Будут удалены ВСЕ фильмы в {} ({} файлов, {}). Нажмите ещё раз для подтверждения.": "ALL movies in {} ({} files, {}) will be deleted. Click again to confirm.",
    "Будут стёрты ВСЕ данные на {} ({}, {}). После форматирования: FAT32, метка «{}». Нажмите ещё раз для подтверждения.": "ALL data on {} ({}, {}) will be erased. After formatting: FAT32, label \u00ab{}\u00bb. Click again to confirm.",
    "Подтвердите: форматировать {}": "Confirm: format {}",
    "Не удалось размонтировать: ": "Failed to unmount: ",
    # -- library detail statuses --
    "На паузе": "Paused",
    "Раздаётся": "Seeding",
    "Возобновить": "Resume",
    "✓ запланировано": "\u2713 scheduled",
    "(метаданные…)": "(metadata\u2026)",
    "(получение метаданных…)": "(fetching metadata\u2026)",
    "метаданные…": "metadata\u2026",
    "(файл недоступен)": "(file unavailable)",
    "загружаю…": "loading\u2026",
    "Перепроверка пиров запущена": "Peer recheck started",
    "recheck недоступен: {}": "recheck unavailable: {}",
    "Не открыть {}: {}": "Cannot open {}: {}",
    "Не удалось открыть {}": "Failed to open {}",
    "Удалено вместе с файлами": "Removed with files",
    "Убрано из раздачи": "Removed from seeding",
    "Запланировано — скопируем при появлении флешки": "Scheduled \u2014 will copy when flash drive appears",
    "Метаданные ещё не получены": "Metadata not yet received",
    "Выбор файлов": "File selection",
    "Выбрать все": "Select all",
    "Снять все": "Deselect all",
    "Приоритеты файлов обновлены": "File priorities updated",
    # -- library info --
    "прошло {}": "elapsed {}",
    "скачано за {}": "downloaded in {}",
    "осталось ~{}": "remaining ~{}",
    "раздача {}": "seeding {}",
    "сидов: {}": "seeds: {}",
    # -- flash info --
    "Флешка не подключена — копирование пропустим": "Flash drive not connected \u2014 skipping copy",
    "Ошибка чтения {}: {}": "Read error {}: {}",
    "Флешка подключена": "Flash drive connected",
    "Размер торрента: <b>{}</b>": "Torrent size: <b>{}</b>",
    " — <b>не помещается</b>, не хватает {}": " \u2014 <b>does not fit</b>, need {} more",
    " — после копирования останется {}": " \u2014 after copying {} will remain",
    # -- speed graph --
    "пик: {}/с": "peak: {}/s",
    # -- updater --
    "Проверяю обновление…": "Checking for updates\u2026",
    "Доступна версия v{}. Кликните в меню «Установить обновление».": "Version v{} available. Click Install update in menu.",
    "Установить обновление v{}": "Install update v{}",
    "Запущена python-версия — обновление возможно только для бинарника. Запустите через ярлык TorFlash и попробуйте снова.": "Running Python version \u2014 update only works for the binary. Launch via TorFlash shortcut and try again.",
    "Обновление до v{}": "Updating to v{}",
    "Скачивание обновления…": "Downloading update\u2026",
    "Не удалось заменить бинарник: {}": "Failed to replace binary: {}",
    "Обновление установлено. Перезапуск…": "Update installed. Restarting\u2026",
    "Не удалось скачать обновление: {}": "Failed to download update: {}",
    "Установлена последняя версия (v{})": "Latest version installed (v{})",
    "Проверка обновлений не удалась: {}": "Update check failed: {}",
    # -- copy stat_line (these are format templates used in copy phase) --
    "Копирую на флешку: {}": "Copying to flash: {}",
    "Флешка: {}": "Flash: {}",
    # -- library tab info label --
    "Все скачанные торренты лежат в <b>{}</b> и раздаются, пока приложение открыто. Файлы не удаляются автоматически.": "All downloaded torrents are stored in <b>{}</b> and seeded while the app is open. Files are not deleted automatically.",
    "Всего: ↓{} ↑{} · Сегодня: ↓{} ↑{}": "Total: \u2193{} \u2191{} \u00b7 Today: \u2193{} \u2191{}",
    # -- flash tab: delete context menu with count --
    "Удалить с флешки ({} частей)": "Delete from flash ({} parts)",
    # -- copy report prefixes --
    "уже на флешке": "already on flash",
    # -- screenshots --
    "Клик для увеличения": "Click to enlarge",
    "Скриншот": "Screenshot",
    # -- library context --
    "Удалить вместе с файлами": "Remove with files",
    "Не удалось скопировать на флешку: {}": "Failed to copy to flash drive: {}",
    # -- eject --
    "Не удалось размонтировать: {}\nДержат: {}": "Failed to unmount: {}\nHeld by: {}",
    # -- flash summary with device info --
    "свободно": "free",
    # -- download progress fragments --
    "пиров:": "peers:",
    "прошло": "elapsed",
    # -- copy progress fragments --
    "копирую": "copying",
    "пропускаю": "skipping",
    "режу": "splitting",
    "часть": "part",
    "частей по": "parts of",
    "проигрываемых MKV-частей через mkvmerge": "playable MKV parts via mkvmerge",
    # -- updater errors --
    "Релиз без tag_name": "Release without tag_name",
    "Не найден бинарный asset в релизе": "Binary asset not found in release",
    "Сеть: {}": "Network: {}",
    "Ответ GitHub: {}": "GitHub response: {}",
    "Запись на диск: {}": "Disk write: {}",
    # -- flash copy / eject / format (v1.11.2) --
    "Нажмите, чтобы скрыть": "Click to dismiss",
    "Форматирование…": "Formatting…",
    "Монтирование…": "Mounting…",
    "записываю на носитель": "flushing to the drive",
    "Загрузка завершена, но флешка не подключена — скопируем, когда она появится.": "Download finished, but the flash drive is not connected — it will be copied once the drive appears.",
    "Не удалось скопировать на флешку «{}»: {}": "Failed to copy “{}” to the flash drive: {}",
    "Повторить — кнопкой «На флешку» во вкладке «Моя раздача».": "To retry, use the “To flash drive” button on the Library tab.",
    # -- pause / torrent errors --
    "пауза": "paused",
    "ошибка записи на диск": "disk write error",
    "{}. Закачка остановлена — устраните причину и нажмите «Возобновить» во вкладке «Моя раздача».": "{}. The download has stopped — fix the cause and press “Resume” on the Library tab.",
    # -- tray / updates --
    "Системный трей недоступен — при закрытии окна приложение завершается": "No system tray available — closing the window quits the application",
    "Доступна версия v{} (сейчас v{}). Установить: «Настройки» → «Установить обновление» или меню значка в трее. Бинарник заменится, приложение перезапустится.": "Version v{} is available (current v{}). To install: Settings → “Install update”, or the tray icon menu. The binary will be replaced and the app restarted.",
    # -- v1.11.3: manual copy folder --
    "Выбрать папку вручную — копия загрузок пойдёт в неё, а не на флешку": "Choose a folder manually — downloads will be copied there instead of the flash drive",
    "Копия загрузок — в папку: {}": "Downloads will be copied to: {}",
    "Скопировано в {}. Оригинал в ~/Storage, раздаётся.": "Copied to {}. Original in ~/Storage, seeding.",
    "Копирование завершено": "Copy complete",
    "Копирую в {}: {}": "Copying to {}: {}",
    "Скопировано в {}": "Copied to {}",
    "Не удалось скопировать «{}» в {}: {}": "Failed to copy “{}” to {}: {}",
    "Загрузка завершена, но папка {} недоступна — скопируем, когда она появится.": "Download finished, but the folder {} is unavailable — it will be copied once the folder appears.",
    # -- library: removal confirmation --
    "Удаление": "Removal",
    "Удалить «{}» вместе с файлами?\n\nФайлы будут стёрты с диска, восстановить их не получится.": "Remove “{}” together with its files?\n\nThe files will be erased from the disk and cannot be restored.",
    "Убрать «{}» из раздачи?\n\nФайлы останутся в {}.": "Remove “{}” from seeding?\n\nThe files will stay in {}.",
    "Убрать из раздачи": "Remove from seeding",
    # -- magnet --
    "Получаю magnet…": "Fetching magnet…",
    "У этого источника нет magnet — используйте «Скачать»": "This source has no magnet — use “Download”",
    # -- RuTracker --
    "RuTracker: не заданы логин/пароль (Настройки)": "RuTracker: username/password not set (Settings)",
    "RuTracker: не удалось войти: {}": "RuTracker: login failed: {}",
    "RuTracker просит ввести код с картинки — войдите на сайт через браузер и повторите поиск позже": "RuTracker asks for a captcha — sign in on the website in a browser and retry the search later",
    "Не удалось войти в RuTracker — проверьте логин/пароль": "Could not sign in to RuTracker — check the username/password",
    "RuTracker не принял сессию — проверьте логин/пароль в настройках": "RuTracker rejected the session — check the username/password in Settings",
    # -- updater: packaged installs, integrity --
    "Доступна версия v{} (сейчас v{}). TorFlash установлен системным пакетом — обновите его менеджером пакетов (для AUR: yay -S torflash-bin).": "Version v{} is available (current v{}). TorFlash is installed from a system package — update it with your package manager (AUR: yay -S torflash-bin).",
    "В релизе нет контрольной суммы (.sha256) — установка отменена. Обновитесь вручную с GitHub.": "The release has no checksum (.sha256) — installation cancelled. Update manually from GitHub.",
    "Не удалось прочитать контрольную сумму релиза": "Could not read the release checksum",
    "Контрольная сумма не совпала — файл повреждён или подменён. Установка отменена.": "Checksum mismatch — the file is corrupted or tampered with. Installation cancelled.",
    "Нет подписи (.minisig) в релизе — установка отменена.": "The release has no signature (.minisig) — installation cancelled.",
    "Подпись неверна — файл подменён или ключ не совпал. Установка отменена.": "Invalid signature — the file was tampered with or the key does not match. Installation cancelled.",
    "Не удалось скачать подпись: {}": "Failed to download the signature: {}",
    # -- session / workers --
    "небезопасный путь, пропущено": "unsafe path, skipped",
    "Ошибка: торрент не добавлен": "Error: the torrent was not added",
    "Порты {}–{} заняты (другой торрент-клиент?). Слушаю случайный порт — входящие соединения могут не работать.": "Ports {}–{} are busy (another torrent client?). Listening on a random port — incoming connections may not work.",
    "Порт {} занят (другой торрент-клиент?) — слушаю {}.": "Port {} is busy (another torrent client?) — listening on {}.",
    # -- misc --
    "Готово": "Done",
    "ошибка": "error",
    "с": "s",
}


def _t(text: str) -> str:
    """Translate *text* (Russian source) to current language."""
    if _LANG == "ru":
        return text
    return _EN.get(text, text)


# Названия состояний libtorrent (индекс = torrent_status.state) — исходные
# русские строки. Переводить их при импорте нельзя: язык выставляется позже,
# в MainWindow, и список навсегда оставался русским. Перевод — в dl_state().
DL_STATES = [
    "в очереди",
    "проверка",
    "получение метаданных",
    "скачивание",
    "завершено",
    "раздача",
    "выделение места",
    "проверка fastresume",
]


def dl_state(state) -> str:
    """Название состояния торрента на текущем языке интерфейса."""
    idx = int(state)
    if 0 <= idx < len(DL_STATES):
        return _t(DL_STATES[idx])
    return str(state)


def set_language(lang: str):
    global _LANG
    _LANG = lang or "ru"


def current_language() -> str:
    return _LANG
