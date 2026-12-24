"""Linux-бэкенд: udisks2 + findmnt/lsblk/lsof, XDG-автозапуск.

Флешка — том на съёмном (или hotplug) устройстве, смонтированный udisks2 под
/run/media/<user> либо /media/<user>. Размонтирование, монтирование и снятие
питания идут через udisksctl; форматирование — через D-Bus-метод
org.freedesktop.UDisks2.Block.Format (у udisksctl команды format нет).
Автозапуск — через ~/.config/autostart/*.desktop."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from .. import config
from ..helpers import (
    appimage_path, desktop_exec_arg, desktop_exec_program, fat32_label, install_kind,
    pick_flash_mount,
    removable_mounts, user_mount_dirs,
)
from .base import OpResult, PlatformBackend, StatusCallback


# mkfs.vfat на большой флешке и последующая запись таблиц — десятки секунд.
FORMAT_TIMEOUT_S = 300


class LinuxBackend(PlatformBackend):
    name = "linux"

    AUTOSTART_FILE = Path.home() / ".config" / "autostart" / "TorFlash.desktop"

    def __init__(self):
        # (набор смонтированных каталогов, выбранная флешка). UI спрашивает о
        # флешке каждые 2 с — lsblk запускаем, только когда набор изменился.
        self._flash_cache: "tuple[tuple[str, ...], str | None] | None" = None

    # --- сменный носитель: чтение ---

    def find_flash_mount(self) -> "str | None":
        candidates = user_mount_dirs()
        if not candidates:
            self._flash_cache = None
            return None
        key = tuple(candidates)
        if self._flash_cache is not None and self._flash_cache[0] == key:
            return self._flash_cache[1]
        chosen = pick_flash_mount(candidates, self._removable_mounts())
        self._flash_cache = (key, chosen)
        return chosen

    @staticmethod
    def _removable_mounts() -> "dict[str, int] | None":
        """Точки монтирования на съёмных устройствах (см. helpers.removable_mounts).
        None — lsblk недоступен или вернул мусор."""
        try:
            out = subprocess.run(
                ["lsblk", "-J", "-o", "NAME,MOUNTPOINT,RM,HOTPLUG"],
                capture_output=True, text=True, timeout=5,
            )
            if out.returncode != 0:
                return None
            return removable_mounts(json.loads(out.stdout))
        except (subprocess.SubprocessError, OSError, ValueError):
            return None

    def flash_device(self, mount: str) -> "str | None":
        """Узел устройства смонтированной папки через findmnt."""
        try:
            src = subprocess.run(
                ["findmnt", "-no", "SOURCE", mount],
                capture_output=True, text=True, check=True, timeout=5,
            ).stdout.strip()
            return src or None
        except (subprocess.SubprocessError, OSError):
            return None

    def volume_label(self, mount: str) -> str:
        # Под udisks2 каталог монтирования и есть метка тома.
        return Path(mount).name

    def flash_fstype(self, mount: str) -> str:
        try:
            return subprocess.run(
                # -T: путь не обязан быть точкой монтирования (подпапка Movies).
                ["findmnt", "-no", "FSTYPE", "-T", mount],
                capture_output=True, text=True, check=True, timeout=2,
            ).stdout.strip()
        except (subprocess.SubprocessError, OSError):
            return ""

    @staticmethod
    def _parent_device(src: str) -> str:
        """Родительский диск для раздела. lsblk PKNAME корректен для nvme/mmc
        (sdb1→sdb, но nvme0n1p1→nvme0n1), в отличие от обрезки цифр регэкспом."""
        try:
            out = subprocess.run(
                ["lsblk", "-no", "PKNAME", src],
                capture_output=True, text=True, timeout=5,
            ).stdout.strip().splitlines()
            if out and out[0].strip():
                return f"/dev/{out[0].strip()}"
        except (subprocess.SubprocessError, FileNotFoundError, OSError):
            pass
        return re.sub(r"p?\d+$", "", src)

    @staticmethod
    def _busy_processes(mount: str) -> str:
        """Процессы, держащие mount (через lsof). '' если нет/недоступен."""
        try:
            lsof = subprocess.run(
                ["lsof", "+D", mount],
                capture_output=True, text=True, timeout=5,
            )
            lines = [l for l in lsof.stdout.splitlines()
                     if l and not l.startswith("COMMAND")]
            procs = set()
            for l in lines[:20]:
                parts = l.split()
                if len(parts) >= 2:
                    procs.add(f"{parts[0]}({parts[1]})")
            return ", ".join(sorted(procs))
        except (FileNotFoundError, subprocess.SubprocessError, OSError):
            return ""

    # --- сменный носитель: операции ---

    @staticmethod
    def _sync(mount: str, timeout: int) -> None:
        """Сброс буферов только этой ФС. Таймаут и ошибки не фатальны: unmount
        ниже сам дождётся записи, а глобальный sync мог бы упереться в чужой
        медленный диск."""
        try:
            subprocess.run(["sync", "-f", mount], check=False, timeout=timeout,
                           capture_output=True)
        except (subprocess.SubprocessError, OSError):
            pass

    @staticmethod
    def _udisksctl(action: str, device: str, timeout: int):
        return subprocess.run(
            ["udisksctl", action, "-b", device],
            capture_output=True, text=True, timeout=timeout,
        )

    @staticmethod
    def _udisks_object_path(device: str) -> str:
        """D-Bus-путь блочного устройства в UDisks2: имя узла, где всё, кроме
        латиницы и цифр, заменено на _XX (dm-0 → dm_2d0)."""
        name = os.path.basename(os.path.realpath(device))
        escaped = "".join(c if c.isascii() and c.isalnum() else f"_{ord(c):02x}"
                          for c in name)
        return f"/org/freedesktop/UDisks2/block_devices/{escaped}"

    def _udisks_format(self, device: str, label: str) -> "tuple[bool, str]":
        """Форматирует device в FAT32 методом UDisks2 Block.Format.

        Прав root не нужно: polkit разрешает активному пользователю
        форматировать съёмные носители. Возвращает (успех, текст ошибки)."""
        obj_path = self._udisks_object_path(device)
        try:
            return self._format_via_qtdbus(obj_path, label)
        except ImportError:
            # QtDBus в поставке нет (сборка без него) — тот же вызов утилитой.
            return self._format_via_gdbus(obj_path, label)

    @staticmethod
    def _format_via_qtdbus(obj_path: str, label: str) -> "tuple[bool, str]":
        from PyQt5.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

        bus = QDBusConnection.systemBus()
        if not bus.isConnected():
            return False, "system D-Bus is not available"
        iface = QDBusInterface(
            "org.freedesktop.UDisks2", obj_path, "org.freedesktop.UDisks2.Block", bus,
        )
        if not iface.isValid():
            return False, iface.lastError().message() or "UDisks2 is not available"
        iface.setTimeout(FORMAT_TIMEOUT_S * 1000)
        reply = iface.call("Format", "vfat", {
            "label": label,
            # Раздел был exFAT/NTFS (тип 0x07) — выставить тип под FAT32, иначе
            # часть телевизоров и Windows не увидят том.
            "update-partition-type": True,
        })
        if reply.type() == QDBusMessage.ErrorMessage:
            return False, reply.errorMessage()
        return True, ""

    @staticmethod
    def _format_via_gdbus(obj_path: str, label: str) -> "tuple[bool, str]":
        # label уже прошёл fat32_label(): только A-Z, 0-9, пробел, «_», «-»,
        # так что в текстовой записи GVariant экранировать нечего.
        options = f"{{'label': <'{label}'>, 'update-partition-type': <true>}}"
        try:
            res = subprocess.run(
                ["gdbus", "call", "--system", "--timeout", str(FORMAT_TIMEOUT_S),
                 "--dest", "org.freedesktop.UDisks2", "--object-path", obj_path,
                 "--method", "org.freedesktop.UDisks2.Block.Format", "vfat", options],
                capture_output=True, text=True, timeout=FORMAT_TIMEOUT_S + 20,
            )
        except FileNotFoundError:
            return False, "neither QtDBus nor gdbus is available"
        except subprocess.SubprocessError as e:
            return False, str(e)
        if res.returncode != 0:
            return False, (res.stderr or res.stdout).strip()
        return True, ""

    def format_fat32(self, mount: str, label: str,
                     on_status: StatusCallback = None) -> OpResult:
        device = self.flash_device(mount)
        if not device:
            return OpResult(ok=False, step="detect")
        try:
            self._sync(mount, timeout=30)
            if on_status:
                on_status("unmount")
            um = self._udisksctl("unmount", device, timeout=60)
            if um.returncode != 0:
                return OpResult(ok=False, step="unmount",
                                message=(um.stderr or um.stdout).strip(),
                                device=device)
            self._flash_cache = None
            if on_status:
                on_status("format")
            ok, err = self._udisks_format(device, fat32_label(label))
            if not ok:
                # Не оставляем том размонтированным: иначе флешка «пропадает»
                # из приложения, хотя данные на ней целы.
                try:
                    self._udisksctl("mount", device, timeout=15)
                except subprocess.SubprocessError:
                    pass
                return OpResult(ok=False, step="format", message=err, device=device)
            if on_status:
                on_status("remount")
            mnt = self._udisksctl("mount", device, timeout=15)
            if mnt.returncode != 0:
                return OpResult(ok=True, step="remount",
                                message=(mnt.stderr or mnt.stdout).strip(),
                                device=device)
            return OpResult(ok=True, device=device)
        except FileNotFoundError as e:
            return OpResult(ok=False, missing_tool=True, message=str(e))
        except subprocess.SubprocessError as e:
            return OpResult(ok=False, step="format", message=str(e))

    def eject(self, mount: str, on_status: StatusCallback = None) -> OpResult:
        device = self.flash_device(mount)
        if not device:
            return OpResult(ok=False, step="detect")
        parent = self._parent_device(device)
        try:
            if on_status:
                on_status("sync")
            self._sync(mount, timeout=300)

            if on_status:
                on_status("unmount")
            # Размонтирование само дожидается записи буферов — на медленной
            # флешке после большой копии это минуты, поэтому таймаут щедрый
            # (вызов идёт из фонового потока, окно не блокируется).
            um = self._udisksctl("unmount", device, timeout=300)
            if um.returncode != 0:
                return OpResult(ok=False, step="unmount",
                                message=(um.stderr or um.stdout).strip(),
                                busy=self._busy_processes(mount), device=device)
            self._flash_cache = None

            if on_status:
                on_status("poweroff")
            poff = self._udisksctl("power-off", parent, timeout=30)
            if poff.returncode != 0:
                # Размонтировано, но питание не сняли — вынимать всё равно безопасно.
                return OpResult(ok=True, step="poweroff",
                                message=(poff.stderr or poff.stdout).strip(),
                                device=device)
            return OpResult(ok=True, device=device)
        except FileNotFoundError as e:
            return OpResult(ok=False, missing_tool=True, message=str(e))
        except subprocess.SubprocessError as e:
            return OpResult(ok=False, step="error", message=str(e))

    # --- интеграция с ОС ---

    def open_path(self, path: str) -> bool:
        try:
            subprocess.Popen(["xdg-open", path])
            return True
        except OSError:
            return False

    def _entry_script(self) -> str:
        return str(Path(sys.argv[0]).resolve())

    def is_autostart_enabled(self) -> bool:
        return self.AUTOSTART_FILE.exists()

    def _autostart_command(self) -> str:
        if getattr(sys, "frozen", False):
            # В AppImage sys.executable лежит во временной точке монтирования
            # (/tmp/.mount_…): после перезагрузки её нет, и автозапуск молча не
            # срабатывал. Запускать надо сам файл .AppImage.
            return desktop_exec_arg(appimage_path() or sys.executable)
        return f"/usr/bin/python3 {desktop_exec_arg(self._entry_script())}"

    def set_autostart(self, enabled: bool) -> None:
        if enabled:
            self.AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
            content = (
                "[Desktop Entry]\n"
                "Type=Application\n"
                f"Name={config.APP_NAME}\n"
                f"Exec={self._autostart_command()} --hidden\n"
                # Имя из темы значков: файл туда кладут и пакет, и само
                # приложение. Путь из ASSETS_DIR не годится — у сборки это
                # временный каталог распаковки.
                "Icon=torflash\n"
                "Terminal=false\n"
                "X-GNOME-Autostart-enabled=true\n"
                "X-KDE-autostart-after=panel\n"
            )
            self.AUTOSTART_FILE.write_text(content, encoding="utf-8")
            self.AUTOSTART_FILE.chmod(0o755)
        else:
            self.AUTOSTART_FILE.unlink(missing_ok=True)

    def _autostart_program(self) -> str:
        """Программа из строки Exec записи автозапуска ('' — не разобрать)."""
        try:
            text = self.AUTOSTART_FILE.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        for line in text.splitlines():
            if line.startswith("Exec="):
                return desktop_exec_program(line[len("Exec="):])
        return ""

    def repair_autostart(self) -> bool:
        # Записи, сделанные из AppImage прежними версиями, указывают на
        # /tmp/.mount_…/usr/bin/TorFlash. Трогаем только запись с исчезнувшей
        # программой и только из сборки: запуск из исходников не должен
        # перенаправлять автозапуск установленного приложения на себя.
        if not getattr(sys, "frozen", False):
            return False
        program = self._autostart_program()
        if not program or not os.path.isabs(program) or os.path.exists(program):
            return False
        try:
            self.set_autostart(True)
        except OSError:
            return False
        return True

    # --- автообновление ---

    def install_kind(self) -> str:
        return install_kind()

    def update_target(self) -> str:
        return appimage_path() or sys.executable

    def update_artifact_name(self) -> str:
        return "TorFlash.new"

    def install_update(self, new_path: str, current_exe: str,
                       argv: "list[str]") -> None:
        # Замена inode запущенного ELF допустима — заменяем и перезапускаемся.
        os.replace(new_path, current_exe)
        os.chmod(current_exe, 0o755)
        # Без этого загрузчик PyInstaller нового бинарника видит унаследованные
        # _PYI_*-переменные, считает себя дочерним процессом старого и берёт
        # ЕГО распакованный каталог: новый код запускался на библиотеках и
        # ресурсах прежней версии до следующего ручного перезапуска.
        os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        os.execv(current_exe, [current_exe] + list(argv))
