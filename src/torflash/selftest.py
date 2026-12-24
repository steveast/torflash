"""TorFlash: самопроверка собранного бинарника (`TorFlash --selftest [ФАЙЛ]`).

Зачем: PyInstaller не считает отсутствующий модуль ошибкой — он пишет
предупреждение и собирает бинарник, который падает при запуске. Так Linux-релизы
v1.8.0–v1.11.0 вышли без PyQt5 и libtorrent: сборка была «зелёной», потому что
проверялось только наличие файла. Самопроверка запускается в CI на уже собранном
бинарнике и повторяет порядок загрузки настоящего старта
(libtorrent → Qt → QApplication → lt.session).

Пользовательские данные не трогает: ни библиотеку, ни настройки, ни каталог
загрузок, ни сеть. На уровне модуля нет ни Qt, ни libtorrent — он импортируется
раньше всего остального, чтобы отсутствие любой зависимости попало в отчёт.
"""

from __future__ import annotations

import sys
import traceback
from typing import Callable

from torflash.config import APP_VERSION

# Проверка: (имя, функция). Функция возвращает строку с деталями для отчёта
# и бросает исключение, если что-то не так.
Check = tuple[str, Callable[[], str]]

# Модули, которые приложение подгружает лениво (import внутри функций), плюс
# главное окно — оно тянет за собой почти всё остальное.
_APP_MODULES = (
    "torflash.ui.main_window",
    "torflash.themes",
    "torflash.meta",
    "torflash.meta_phpbb",
    "torflash.mediainfo",
    "torflash.update.signature",
)

_REQUIRED_ASSETS = ("torflash.svg", "torflash-tray.svg", "torflash-tray-22.png")

# QApplication должен жить до конца процесса: держим ссылку на уровне модуля.
_app = None


def _check_libtorrent() -> str:
    import libtorrent as lt
    return lt.__version__


def _check_qt() -> str:
    from PyQt5 import QtGui, QtWidgets  # noqa: F401
    from PyQt5.QtCore import PYQT_VERSION_STR, QT_VERSION_STR
    detail = f"PyQt {PYQT_VERSION_STR}, Qt {QT_VERSION_STR}"
    if sys.platform.startswith("linux"):
        # Форматирование флешки идёт через D-Bus (UDisks2 Block.Format).
        from PyQt5 import QtDBus  # noqa: F401
        detail += ", QtDBus"
    return detail


def _check_http_and_crypto() -> str:
    import base64

    import requests
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    from torflash.config import MINISIGN_PUBKEY

    detail = f"requests {requests.__version__}"
    if MINISIGN_PUBKEY:
        # Тот же разбор ключа, что в update/signature.py: без рабочего
        # cryptography обновления молча перестают ставиться (fail-closed).
        raw = base64.b64decode(MINISIGN_PUBKEY)
        Ed25519PublicKey.from_public_bytes(raw[10:42])
        detail += ", minisign key loads"
    return detail


def _check_socks_proxy() -> str:
    """В настройках предлагается прокси socks5:// — без PySocks любой запрос
    через него падает с «Missing dependencies for SOCKS support»."""
    import requests
    import socks

    session = requests.Session()
    # Адаптер создаётся без сети; при отсутствии PySocks здесь InvalidSchema.
    session.get_adapter("https://example.invalid").proxy_manager_for("socks5h://127.0.0.1:9")
    return f"PySocks {socks.__version__}"


def _check_child_environment() -> str:
    """Дочерним процессам (udisksctl, mkvmerge, xdg-open, notify-send) не должен
    доставаться путь к библиотекам сборки: с ним системные утилиты на более
    новом дистрибутиве подхватывают наши старые libstdc++/glib и не стартуют.
    Точка входа чистит окружение до самопроверки (helpers.restore_system_library_path)."""
    import os

    bundle = getattr(sys, "_MEIPASS", None)
    if not bundle:
        return "not a bundle, nothing to clean"
    for var in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        value = os.environ.get(var, "")
        if bundle in value.split(os.pathsep):
            if sys.platform.startswith("linux"):
                raise RuntimeError(f"{var} still points into the bundle: {value}")
            return f"{var} kept ({sys.platform})"
    return "library path is not leaked to child processes"


def _check_app_modules() -> str:
    import importlib

    for mod in _APP_MODULES:
        importlib.import_module(mod)
    from torflash.platform import backend
    return f"{len(_APP_MODULES)} entry modules, platform backend {backend.name}"


def _check_assets() -> str:
    from torflash.config import ASSETS_DIR

    missing = [n for n in _REQUIRED_ASSETS if not (ASSETS_DIR / n).is_file()]
    if missing:
        raise FileNotFoundError(f"{', '.join(missing)} not in {ASSETS_DIR}")
    return f"{len(_REQUIRED_ASSETS)} files"


def _check_qt_application() -> str:
    """Плагин платформы Qt загружается, виджеты создаются, SVG-иконки читаются."""
    global _app
    from PyQt5.QtGui import QPixmap
    from PyQt5.QtWidgets import QApplication, QLabel

    from torflash.config import ASSETS_DIR

    _app = QApplication.instance() or QApplication(sys.argv[:1])
    QLabel("selftest")
    if QPixmap(str(ASSETS_DIR / "torflash.svg")).isNull():
        raise RuntimeError("SVG icon does not load (Qt svg imageformat plugin missing)")
    return f"platform {_app.platformName()}, svg icons load"


def _check_torrent_session() -> str:
    """lt.session() ПОСЛЕ загрузки Qt — как при настоящем старте. Именно здесь
    Windows-сборки падали с access violation при конфликте OpenSSL/MSVC runtime
    (тогда процесс умирает с ненулевым кодом — CI это тоже увидит)."""
    import libtorrent as lt

    ses = lt.session({
        "listen_interfaces": "127.0.0.1:0",
        "enable_dht": False,
        "enable_lsd": False,
        "enable_upnp": False,
        "enable_natpmp": False,
    })
    lt.parse_magnet_uri("magnet:?xt=urn:btih:" + "0" * 40)
    del ses
    return "session created"


def default_checks() -> list[Check]:
    """Порядок важен: libtorrent импортируется раньше Qt, как в точке входа."""
    return [
        ("libtorrent", _check_libtorrent),
        ("PyQt5", _check_qt),
        ("requests + cryptography", _check_http_and_crypto),
        ("SOCKS proxy", _check_socks_proxy),
        ("child process environment", _check_child_environment),
        ("application modules", _check_app_modules),
        ("assets", _check_assets),
        ("Qt application", _check_qt_application),
        ("libtorrent session", _check_torrent_session),
    ]


def run_checks(checks: list[Check]) -> tuple[list[str], int]:
    """Выполняет проверки по порядку. Возвращает (строки отчёта, число провалов).

    Провал одной проверки не останавливает остальные: в отчёте должно быть
    видно сразу всё, чего не хватает в сборке."""
    lines: list[str] = []
    failed = 0
    for name, fn in checks:
        try:
            detail = fn()
        except Exception as e:  # noqa: BLE001 — в отчёт должна попасть любая ошибка
            failed += 1
            lines.append(f"FAIL  {name}: {type(e).__name__}: {e}")
            lines.extend("      " + ln for ln in traceback.format_exc().rstrip().splitlines())
        else:
            lines.append(f"ok    {name}" + (f": {detail}" if detail else ""))
    return lines, failed


def _report_path(argv: list[str]) -> str:
    """Необязательный путь к файлу отчёта — аргумент сразу после --selftest.
    Нужен на Windows: у оконного .exe нет stdout, вывод иначе не увидеть."""
    try:
        nxt = argv[argv.index("--selftest") + 1]
    except (ValueError, IndexError):
        return ""
    return "" if nxt.startswith("-") else nxt


def _emit(report: str, path: str) -> None:
    if sys.stdout is not None:
        try:
            sys.stdout.write(report)
            sys.stdout.flush()
        except (OSError, ValueError):
            pass
    if path:
        with open(path, "w", encoding="utf-8") as f:
            f.write(report)


def run_selftest(argv: list[str], checks: "list[Check] | None" = None) -> int:
    """Точка входа `--selftest`. Код возврата: 0 — всё на месте, 1 — есть провалы."""
    if checks is None:
        checks = default_checks()
    lines, failed = run_checks(checks)
    header = (
        f"TorFlash {APP_VERSION} selftest "
        f"(python {sys.version.split()[0]}, {sys.platform}, "
        f"frozen={bool(getattr(sys, 'frozen', False))})"
    )
    verdict = (
        "selftest: OK" if not failed
        else f"selftest: FAILED ({failed} of {len(checks)} checks)"
    )
    _emit("\n".join([header, *lines, verdict]) + "\n", _report_path(argv))
    return 1 if failed else 0
