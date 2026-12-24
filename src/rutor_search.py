#!/usr/bin/env python3
"""TorFlash — точка входа: single-instance guard, логирование, запуск окна."""

import sys
import traceback

# Сборка PyInstaller оставляет в окружении LD_LIBRARY_PATH на свой временный
# каталог — его унаследовали бы udisksctl, mkvmerge, xdg-open и notify-send и
# подхватили бы наши (более старые) libstdc++/glib вместо системных. Чистим до
# первого запуска дочернего процесса; самому приложению переменная не нужна.
# (helpers — чистый Python, поэтому импорт стоит даже раньше самопроверки.)
from torflash.helpers import restore_system_library_path

restore_system_library_path()

# Самопроверка сборки (её запускает CI на готовом бинарнике). Обрабатываем ДО
# импорта PyQt5/libtorrent: отсутствие любого из них должно попасть в отчёт,
# а не уронить процесс на импорте. Подробности — torflash/selftest.py.
if "--selftest" in sys.argv[1:]:
    from torflash.selftest import run_selftest
    sys.exit(run_selftest(sys.argv))

# Импортируем libtorrent ДО PyQt5. На Windows PyQt5 бандлит OpenSSL 1.1, а
# колесо libtorrent линкуется с другим OpenSSL; если Qt загрузит свои DLL
# первым, создание lt.session() падает с access violation (0xC0000005).
# Импорт здесь грузит OpenSSL из libtorrent первым и снимает конфликт.
# На Linux это безвредный no-op.
try:
    import libtorrent  # noqa: F401
except ImportError:
    pass

from PyQt5.QtCore import QSharedMemory
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtWidgets import QApplication

from torflash.config import APP_NAME, ASSETS_DIR
from torflash.runtime import setup_icon_theme, _install_logging
from torflash.ui.main_window import MainWindow


def main():
    _install_logging()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)

    # Запрет запуска более одного экземпляра
    shared_mem = QSharedMemory("TorFlash_SingleInstance", app)
    if not shared_mem.create(1):
        # На Linux сегмент может остаться после краша — пробуем очистить
        shared_mem.attach()
        shared_mem.detach()
        if not shared_mem.create(1):
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.warning(None, APP_NAME, "TorFlash уже запущен.")
            sys.exit(0)

    # KDE Plasma 6 сохраняет шрифты в формате Qt6 — Qt5 не может их прочитать.
    # Задаём шрифт явно, чтобы избежать QFont::fromString warnings и уродливых шрифтов.
    app.setFont(QFont("Noto Sans", 10))

    app.setQuitOnLastWindowClosed(False)  # окно скрывается в трей — не выходим
    setup_icon_theme()
    icon_path = ASSETS_DIR / "torflash.svg"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    w = MainWindow()

    # Корректное закрытие seed-сессии и сохранение resume_data
    def _on_about_to_quit():
        try:
            w.stop_all_workers()
        except Exception:
            print(f"[main] stop workers error:\n{traceback.format_exc()}", flush=True)
        try:
            w.seed.shutdown()
        except Exception:
            print(f"[main] seed shutdown error:\n{traceback.format_exc()}", flush=True)
    app.aboutToQuit.connect(_on_about_to_quit)

    start_hidden = (
        "--hidden" in sys.argv
        or w.settings.value("start_hidden", False, type=bool)
    )
    # Скрытый старт имеет смысл только со значком в трее: без него окно было
    # бы нечем открыть, а процесс — нечем завершить.
    if not start_hidden or w.tray is None:
        w.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
