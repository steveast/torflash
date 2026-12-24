"""TorFlash: чистые помощники (форматирование, пути, парсинг) без Qt."""

import json
import locale
import os
import re
from pathlib import Path


def read_json_file(path) -> "dict | list | None":
    """JSON из файла; None, если файла нет или он не читается.

    Пишем мы всегда в UTF-8, значит и читать надо в UTF-8: read_text() без
    encoding на Windows берёт кодировку локали (cp1251), и кириллица в названии
    раздачи либо роняла запуск с UnicodeDecodeError, либо превращалась в
    кракозябры. Файл, записанный старой версией в кодировке локали, читаем ею
    же — второй попыткой."""
    try:
        raw = Path(path).read_bytes()
    except OSError:
        return None
    for encoding in ("utf-8", locale.getpreferredencoding(False)):
        try:
            return json.loads(raw.decode(encoding))
        except (UnicodeDecodeError, LookupError):
            continue
        except ValueError:
            return None
    return None


def human_bytes(n: float) -> str:
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PiB"


SIZE_RE = re.compile(r"([\d.,]+)\s*(KB|MB|GB|TB|B)?", re.I)


SIZE_FACTORS = {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3, "TB": 1024 ** 4}


def parse_size_text(s: str) -> int:
    if not s:
        return 0
    s = s.replace("\xa0", " ").strip()
    m = SIZE_RE.match(s)
    if not m:
        return 0
    try:
        val = float(m.group(1).replace(",", "."))
    except ValueError:
        return 0
    unit = (m.group(2) or "B").upper()
    return int(val * SIZE_FACTORS.get(unit, 1))


def fmt_time(seconds) -> str:
    if seconds is None:
        return "—"
    try:
        s = int(seconds)
    except (TypeError, ValueError, OverflowError):
        return "—"
    if s < 0 or s > 24 * 3600 * 99:
        return "—"
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    if h:
        return f"{h}:{m:02d}:{sec:02d}"
    return f"{m}:{sec:02d}"


def _result_id(r: dict) -> str:
    """Стабильный идентификатор результата поиска / элемента очереди загрузки.

    Magnet — самый надёжный (есть info_hash), но у NNM-провайдера magnet пустой
    до момента скачивания .torrent. Фолбэк — провайдер + страница торрента.

    Идентификатор, закреплённый pin_result_id(), важнее: magnet может появиться
    уже после старта загрузки (его достают со страницы раздачи), а ключ слота
    загрузки при этом меняться не должен."""
    if not r:
        return ""
    if r.get("_rid"):
        return r["_rid"]
    if r.get("magnet"):
        return r["magnet"]
    return f'{r.get("provider","")}::{r.get("page","") or r.get("torrent_url","")}'


def pin_result_id(r: dict) -> str:
    """Закрепляет идентификатор результата на всё время его жизни."""
    r["_rid"] = _result_id(r)
    return r["_rid"]


def _current_user() -> str:
    """Имя пользователя без os.getlogin() — тот падает с OSError без управляющего
    терминала (автозапуск/systemd)."""
    user = os.environ.get("USER") or os.environ.get("LOGNAME")
    if user:
        return user
    try:
        import pwd
        return pwd.getpwuid(os.getuid()).pw_name
    except (KeyError, ImportError, AttributeError):
        return ""


def _safe_join(root, rel) -> "Path | None":
    """Безопасно склеивает root/rel. Возвращает None, если результат (после
    разворачивания ../ и симлинков) выходит за пределы root. Защита от
    path traversal через имена файлов из недоверенных торрентов."""
    root_p = Path(root).resolve()
    dst = (root_p / rel).resolve()
    try:
        dst.relative_to(root_p)
    except ValueError:
        return None
    return dst


def user_mount_dirs(bases: "list[str] | None" = None) -> list[str]:
    """Каталоги, куда udisks2 монтирует тома пользователя и куда можно писать.

    /run/media/<user> — Arch, Fedora, openSUSE; /media/<user> — Debian, Ubuntu,
    Mint. Отсортировано, чтобы выбор был стабильным между вызовами."""
    if bases is None:
        user = _current_user()
        bases = [f"/run/media/{user}", f"/media/{user}"] if user else []
    found: list[str] = []
    for base in bases:
        try:
            children = sorted(Path(base).iterdir())
        except OSError:
            continue
        for child in children:
            try:
                if child.is_dir() and os.access(child, os.W_OK):
                    found.append(str(child))
            except OSError:
                continue
    return found


def _lsblk_flag(value) -> bool:
    """lsblk -J отдаёт флаги как true/false (новые util-linux) или "1"/"0"."""
    if isinstance(value, str):
        return value.strip() in ("1", "true")
    return bool(value)


def removable_mounts(lsblk: dict) -> dict[str, int]:
    """Разбор `lsblk -J -o NAME,MOUNTPOINT,RM,HOTPLUG`: точка монтирования → ранг.

    0 — съёмный носитель (RM: флешка, SD-карта), 1 — только hotplug (внешний
    USB-диск). Тома на несъёмных внутренних дисках в результат не попадают:
    это не флешка, даже если том смонтирован под /run/media/<user> файловым
    менеджером. Флаги наследуются вниз по дереву, чтобы LUKS-том на флешке
    (dm-устройство без своих флагов) тоже считался съёмным."""
    result: dict[str, int] = {}

    def walk(node: dict, rm: bool, hotplug: bool):
        rm = rm or _lsblk_flag(node.get("rm"))
        hotplug = hotplug or _lsblk_flag(node.get("hotplug"))
        mounts = node.get("mountpoints")
        if mounts is None:
            mounts = [node.get("mountpoint")]
        if rm or hotplug:
            for mount in mounts:
                if mount and mount.startswith("/"):
                    rank = 0 if rm else 1
                    result[mount] = min(rank, result.get(mount, rank))
        for child in node.get("children") or []:
            walk(child, rm, hotplug)

    for dev in lsblk.get("blockdevices") or []:
        walk(dev, False, False)
    return result


def pick_flash_mount(candidates: list[str], removable: "dict[str, int] | None") -> "str | None":
    """Выбор флешки среди смонтированных пользователем томов.

    removable — результат removable_mounts() или None, если lsblk недоступен;
    тогда берём первый том, как делали раньше (лучше, чем не найти флешку)."""
    if not candidates:
        return None
    if removable is None:
        return candidates[0]
    ranked = sorted((removable[m], m) for m in candidates if m in removable)
    return ranked[0][1] if ranked else None


def needs_fat32_split(fstype: str) -> bool:
    """Действует ли на ФС лимит FAT32 в 4 ГиБ на файл.

    Неизвестная ФС ('') считается FAT32: лишняя резка безвредна, а целый файл
    больше 4 ГиБ на FAT просто не запишется. Значения приходят от бэкендов:
    vfat (Linux), FAT32/FAT (Windows), msdos / «MS-DOS FAT32» (macOS)."""
    fs = (fstype or "").strip().lower()
    if not fs:
        return True
    return fs in ("vfat", "msdos", "msdosfs") or fs.startswith("fat") or "ms-dos" in fs


def fat32_label(label: str, default: str = "FLASH") -> str:
    """Метка тома, которую примет любой форматтер FAT32: латиница, цифры,
    пробел, «_» и «-», верхний регистр, не длиннее 11 символов. Кириллица и
    метки длиннее (exFAT/NTFS допускают больше) иначе роняют форматирование."""
    cleaned = re.sub(r"[^A-Za-z0-9 _-]", "", label or "").strip().upper()[:11].strip()
    return cleaned or default


def restore_system_library_path(environ=None, frozen: "bool | None" = None) -> bool:
    """Убирает из окружения путь к библиотекам PyInstaller-сборки.

    Загрузчик onefile-бинарника выставляет LD_LIBRARY_PATH на временный каталог
    с упакованными библиотеками, и его наследует каждый дочерний процесс. В
    сборке из CI там лежат libstdc++, glib и openssl с Ubuntu 22.04, поэтому
    системные udisksctl, mkvmerge, xdg-open и notify-send на более новом
    дистрибутиве подхватывают старые версии и не запускаются. Самому процессу
    переменная уже не нужна: динамический загрузчик читает её один раз на
    старте. Возвращает True, если окружение изменено."""
    import sys

    env = os.environ if environ is None else environ
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False)) and sys.platform.startswith("linux")
    if not frozen:
        return False
    original = env.get("LD_LIBRARY_PATH_ORIG")
    if original:
        env["LD_LIBRARY_PATH"] = original
    elif "LD_LIBRARY_PATH" in env:
        del env["LD_LIBRARY_PATH"]
    else:
        return False
    return True


def install_kind(environ=None, executable: "str | None" = None,
                 frozen: "bool | None" = None,
                 dir_writable: "bool | None" = None) -> str:
    """Как установлено приложение — от этого зависит, чем его обновлять.

    "source"   — запуск из исходников: обновлять нечего;
    "appimage" — AppImage: обновление заменяет сам файл .AppImage, а не
                 бинарник внутри смонтированного образа (тот только для чтения);
    "package"  — заменяемый файл лежит в каталоге без права записи (/usr/bin
                 из AUR, AppImage в /opt): его обновляет менеджер пакетов;
    "binary"   — обычный бинарник в каталоге пользователя."""
    import sys

    env = os.environ if environ is None else environ
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if not frozen:
        return "source"
    exe = executable or sys.executable
    image = appimage_path(env, exe)
    target = image or exe
    if dir_writable is None:
        dir_writable = os.access(os.path.dirname(os.path.abspath(target)), os.W_OK)
    if not dir_writable:
        return "package"
    return "appimage" if image else "binary"


def appimage_path(environ=None, executable: "str | None" = None) -> str:
    """Путь к файлу .AppImage, из которого запущено приложение ('' — не AppImage).

    Одной переменной APPIMAGE мало: её наследует всё, что запущено из чужого
    AppImage (например, из терминала AppImage-редактора). Поэтому проверяем,
    что наш исполняемый файл лежит внутри смонтированного образа ($APPDIR)."""
    import sys

    env = os.environ if environ is None else environ
    image = env.get("APPIMAGE") or ""
    appdir = env.get("APPDIR") or ""
    if not image or not appdir:
        return ""
    exe = os.path.realpath(executable or sys.executable)
    root = os.path.realpath(appdir)
    if exe != root and not exe.startswith(root.rstrip(os.sep) + os.sep):
        return ""
    return image


def desktop_exec_arg(arg: str) -> str:
    """Аргумент для ключа Exec в .desktop-файле (Desktop Entry Specification).

    Путь с пробелом или спецсимволом без кавычек распадается на несколько
    аргументов. Правила: аргумент в двойных кавычках, внутри перед двойной
    кавычкой, обратной кавычкой, знаком доллара и обратной косой чертой
    ставится обратная косая черта; затем каждая обратная косая удваивается
    (правило строковых значений файла), а знак процента — признак подстановки
    — пишется дважды."""
    if not re.search(r'[\s"\'\\><~|&;$*?#()`%]', arg):
        return arg
    quoted = re.sub(r'(["`$\\])', r"\\\1", arg)
    quoted = quoted.replace("\\", "\\\\").replace("%", "%%")
    return f'"{quoted}"'


def desktop_exec_program(value: str) -> str:
    """Программа (первый аргумент) из значения ключа Exec — обратное к
    desktop_exec_arg(). Понимает и записи без кавычек от прежних версий."""
    value = value.replace("\\\\", "\\").lstrip()
    if not value.startswith('"'):
        parts = value.split(None, 1)
        return parts[0].replace("%%", "%") if parts else ""
    out = []
    i = 1
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            out.append(value[i + 1])
            i += 2
            continue
        if ch == '"':
            break
        out.append(ch)
        i += 1
    return "".join(out).replace("%%", "%")


PART_SUFFIX_RE = re.compile(r"(-\d{3}|\.part\d{3}|\.\d{1,2})$")


def _strip_part_suffix(stem: str) -> str:
    return PART_SUFFIX_RE.sub("", stem)


def _split_copy_part_name(stem: str, ext: str, idx: int) -> str:
    """Имя части raw-сплита: name.part000.mkv (расширение в конце, чтобы части
    группировались обратно через _strip_part_suffix)."""
    return f"{stem}.part{idx:03d}{ext}"


def group_movie_parts(files: list[tuple[Path, int, float]]) -> list[dict]:
    """Группирует части фильма в один логический фильм.

    Вход: список (path, size, mtime). Выход: список словарей с title, size,
    count, mtime, paths. Группа из 1 файла = одиночный фильм (исходное имя)."""
    groups: dict[tuple[str, str], list[tuple[Path, int, float]]] = {}
    for path, size, mtime in files:
        key = (_strip_part_suffix(path.stem), path.suffix.lower())
        groups.setdefault(key, []).append((path, size, mtime))
    result = []
    for (base, ext), items in groups.items():
        items.sort(key=lambda x: x[0].name)
        # Группа из 1 файла без суффикса — оригинальное имя; иначе — base
        if len(items) == 1 and items[0][0].stem == base:
            title = items[0][0].name
        else:
            title = base + ext
        result.append({
            "title": title,
            "size": sum(s for _, s, _ in items),
            "count": len(items),
            "mtime": max(m for _, _, m in items),
            "paths": [p for p, _, _ in items],
        })
    result.sort(key=lambda g: g["title"].lower())
    return result


def _version_tuple(v: str) -> tuple:
    parts = []
    for x in v.lstrip("v").split("."):
        try:
            parts.append(int(x))
        except ValueError:
            break
    return tuple(parts)


def _sha256_from_sumfile(text: str) -> str:
    """Парсит файл формата `sha256sum`: «<hex>  <имя>». Возвращает hex в
    нижнем регистре либо «» если строка не похожа на sha256."""
    token = (text or "").strip().split()
    return token[0].lower() if token and len(token[0]) == 64 else ""


MAGNET_HASH_RE = re.compile(r"btih:([a-f0-9]+)", re.I)
