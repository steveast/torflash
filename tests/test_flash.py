"""Тесты работы с флешкой: выбор носителя, резка под FAT32, Linux-бэкенд.

Реальные диски не трогаются: subprocess и D-Bus подменены.

Запуск: python -m pytest tests/test_flash.py -v
"""

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from torflash import helpers  # noqa: E402
from torflash.platform.linux import LinuxBackend  # noqa: E402


# Вывод `lsblk -J -o NAME,MOUNTPOINT,RM,HOTPLUG`: внутренний NVMe (один том
# смонтирован файловым менеджером под /run/media), USB-флешка, внешний USB-диск.
LSBLK = {"blockdevices": [
    {"name": "nvme0n1", "mountpoint": None, "rm": False, "hotplug": False, "children": [
        {"name": "nvme0n1p1", "mountpoint": "/", "rm": False, "hotplug": False},
        {"name": "nvme0n1p3", "mountpoint": "/run/media/u/Data", "rm": False, "hotplug": False},
    ]},
    {"name": "sdb", "mountpoint": None, "rm": True, "hotplug": True, "children": [
        {"name": "sdb1", "mountpoint": "/run/media/u/KINGSTON", "rm": True, "hotplug": True},
    ]},
    {"name": "sdc", "mountpoint": None, "rm": False, "hotplug": True, "children": [
        {"name": "sdc1", "mountpoint": "/run/media/u/Backup", "rm": False, "hotplug": True},
    ]},
]}


class TestRemovableMounts:
    def test_internal_disk_is_not_a_flash_drive(self):
        assert "/run/media/u/Data" not in helpers.removable_mounts(LSBLK)

    def test_ranks_removable_above_hotplug(self):
        mounts = helpers.removable_mounts(LSBLK)
        assert mounts == {"/run/media/u/KINGSTON": 0, "/run/media/u/Backup": 1}

    def test_old_lsblk_string_flags(self):
        # util-linux до 2.33 отдаёт флаги строками "1"/"0".
        data = {"blockdevices": [
            {"name": "sda", "mountpoint": None, "rm": "0", "hotplug": "0", "children": [
                {"name": "sda1", "mountpoint": "/media/u/disk", "rm": "0", "hotplug": "0"}]},
            {"name": "sdb", "mountpoint": None, "rm": "1", "hotplug": "1", "children": [
                {"name": "sdb1", "mountpoint": "/media/u/FLASH", "rm": "1", "hotplug": "1"}]},
        ]}
        assert helpers.removable_mounts(data) == {"/media/u/FLASH": 0}

    def test_encrypted_volume_inherits_from_the_drive(self):
        data = {"blockdevices": [
            {"name": "sdb", "rm": True, "hotplug": True, "children": [
                {"name": "sdb1", "rm": True, "hotplug": True, "children": [
                    {"name": "luks-1", "mountpoint": "/run/media/u/secret",
                     "rm": False, "hotplug": False}]}]},
        ]}
        assert helpers.removable_mounts(data) == {"/run/media/u/secret": 0}

    def test_mountpoints_list_and_swap_are_handled(self):
        data = {"blockdevices": [
            {"name": "sdb1", "mountpoints": [None, "/run/media/u/A"], "rm": True, "hotplug": True},
            {"name": "sdb2", "mountpoints": ["[SWAP]"], "rm": True, "hotplug": True},
        ]}
        assert helpers.removable_mounts(data) == {"/run/media/u/A": 0}

    def test_empty_output(self):
        assert helpers.removable_mounts({}) == {}


class TestPickFlashMount:
    CANDIDATES = ["/run/media/u/Backup", "/run/media/u/Data", "/run/media/u/KINGSTON"]

    def test_prefers_the_removable_drive(self):
        removable = helpers.removable_mounts(LSBLK)
        assert helpers.pick_flash_mount(self.CANDIDATES, removable) == "/run/media/u/KINGSTON"

    def test_external_disk_when_no_flash_drive(self):
        removable = helpers.removable_mounts(LSBLK)
        picked = helpers.pick_flash_mount(["/run/media/u/Backup", "/run/media/u/Data"], removable)
        assert picked == "/run/media/u/Backup"

    def test_internal_volume_alone_is_never_picked(self):
        removable = helpers.removable_mounts(LSBLK)
        assert helpers.pick_flash_mount(["/run/media/u/Data"], removable) is None

    def test_falls_back_to_first_volume_without_lsblk(self):
        assert helpers.pick_flash_mount(self.CANDIDATES, None) == "/run/media/u/Backup"

    def test_nothing_mounted(self):
        assert helpers.pick_flash_mount([], {}) is None


class TestFat32Rules:
    @pytest.mark.parametrize("fstype", ["vfat", "FAT32", "FAT", "fat16", "msdos", "MS-DOS FAT32", ""])
    def test_fat_needs_splitting(self, fstype):
        assert helpers.needs_fat32_split(fstype) is True

    @pytest.mark.parametrize("fstype", ["exfat", "exFAT", "ntfs", "ntfs3", "fuseblk", "ext4", "btrfs", "apfs", "NTFS"])
    def test_other_filesystems_keep_whole_files(self, fstype):
        assert helpers.needs_fat32_split(fstype) is False

    @pytest.mark.parametrize("raw, expected", [
        ("KINGSTON", "KINGSTON"),
        ("my flash", "MY FLASH"),
        ("Флешка", "FLASH"),             # кириллицу FAT-метка не допускает
        ("Кино 2024", "2024"),
        ("a-very-long-volume-name", "A-VERY-LONG"),
        ("  ", "FLASH"),
        ("", "FLASH"),
        ("bad/\\:*?name", "BADNAME"),
    ])
    def test_label_is_made_fat_safe(self, raw, expected):
        assert helpers.fat32_label(raw) == expected


class TestRestoreSystemLibraryPath:
    def test_restores_the_value_saved_by_the_bootloader(self):
        env = {"LD_LIBRARY_PATH": "/tmp/_MEIabc:/opt/x", "LD_LIBRARY_PATH_ORIG": "/opt/x"}
        assert helpers.restore_system_library_path(env, frozen=True) is True
        assert env["LD_LIBRARY_PATH"] == "/opt/x"

    def test_removes_the_bundle_path_when_there_was_none(self):
        env = {"LD_LIBRARY_PATH": "/tmp/_MEIabc"}
        assert helpers.restore_system_library_path(env, frozen=True) is True
        assert "LD_LIBRARY_PATH" not in env

    def test_source_run_is_left_alone(self):
        env = {"LD_LIBRARY_PATH": "/opt/x"}
        assert helpers.restore_system_library_path(env, frozen=False) is False
        assert env == {"LD_LIBRARY_PATH": "/opt/x"}

    def test_nothing_to_do(self):
        assert helpers.restore_system_library_path({}, frozen=True) is False


# --------------------------------------------------------------------------
# Linux-бэкенд
# --------------------------------------------------------------------------

class FakeRun:
    """Подмена subprocess.run: запоминает команды, отвечает по первому слову."""

    def __init__(self, fail=(), stdout=None):
        self.calls = []
        self.fail = set(fail)          # ключи вида "udisksctl unmount"
        self.stdout = stdout or {}

    def __call__(self, cmd, **kwargs):
        self.calls.append(list(cmd))
        key = " ".join(cmd[:2])
        if key in self.fail or cmd[0] in self.fail:
            return subprocess.CompletedProcess(cmd, 1, "", f"{key}: failed")
        out = self.stdout.get(cmd[0], "")
        return subprocess.CompletedProcess(cmd, 0, out, "")

    def commands(self):
        return [" ".join(c[:2]) for c in self.calls]


@pytest.fixture
def linux(monkeypatch):
    backend = LinuxBackend()
    run = FakeRun(stdout={"findmnt": "/dev/sdb1\n", "lsblk": "sdb\n"})
    monkeypatch.setattr(subprocess, "run", run)
    backend.fake_run = run
    return backend


class TestLinuxFormat:
    def test_formats_through_udisks_dbus_not_udisksctl(self, linux, monkeypatch):
        formatted = []
        monkeypatch.setattr(linux, "_udisks_format",
                            lambda dev, label: formatted.append((dev, label)) or (True, ""))
        steps = []
        res = linux.format_fat32("/run/media/u/KINGSTON", "KINGSTON", on_status=steps.append)
        assert res.ok and res.step == "" and res.device == "/dev/sdb1"
        assert formatted == [("/dev/sdb1", "KINGSTON")]
        assert steps == ["unmount", "format", "remount"]
        # У udisksctl нет команды format — она и была причиной бага.
        assert ["udisksctl", "format"] not in [c[:2] for c in linux.fake_run.calls]
        commands = linux.fake_run.commands()
        assert commands.index("udisksctl unmount") < commands.index("udisksctl mount")

    def test_failed_format_remounts_the_volume(self, linux, monkeypatch):
        monkeypatch.setattr(linux, "_udisks_format", lambda dev, label: (False, "mkfs failed"))
        res = linux.format_fat32("/run/media/u/KINGSTON", "KINGSTON")
        assert not res.ok and res.step == "format" and res.message == "mkfs failed"
        # Том не остаётся размонтированным.
        assert linux.fake_run.commands().count("udisksctl mount") == 1

    def test_busy_volume_is_not_formatted(self, linux, monkeypatch):
        linux.fake_run.fail.add("udisksctl unmount")
        called = []
        monkeypatch.setattr(linux, "_udisks_format", lambda *a: called.append(a) or (True, ""))
        res = linux.format_fat32("/run/media/u/KINGSTON", "KINGSTON")
        assert not res.ok and res.step == "unmount"
        assert called == []

    def test_label_is_sanitised_before_formatting(self, linux, monkeypatch):
        labels = []
        monkeypatch.setattr(linux, "_udisks_format",
                            lambda dev, label: labels.append(label) or (True, ""))
        linux.format_fat32("/run/media/u/Флешка", "Флешка")
        assert labels == ["FLASH"]

    def test_gdbus_fallback_when_qtdbus_is_missing(self, linux, monkeypatch):
        def no_qtdbus(obj_path, label):
            raise ImportError("No module named 'PyQt5.QtDBus'")
        monkeypatch.setattr(LinuxBackend, "_format_via_qtdbus", staticmethod(no_qtdbus))
        assert linux._udisks_format("/dev/sdb1", "KINGSTON") == (True, "")
        cmd = linux.fake_run.calls[-1]
        assert cmd[:3] == ["gdbus", "call", "--system"]
        assert "/org/freedesktop/UDisks2/block_devices/sdb1" in cmd
        assert "org.freedesktop.UDisks2.Block.Format" in cmd
        assert cmd[-2:] == ["vfat", "{'label': <'KINGSTON'>, 'update-partition-type': <true>}"]

    def test_gdbus_error_text_is_reported(self, linux):
        linux.fake_run.fail.add("gdbus")
        ok, err = linux._format_via_gdbus("/org/freedesktop/UDisks2/block_devices/sdb1", "X")
        assert ok is False and "failed" in err

    def test_missing_gdbus_is_an_error_not_a_crash(self, monkeypatch):
        def missing(cmd, **kwargs):
            raise FileNotFoundError(cmd[0])
        monkeypatch.setattr(subprocess, "run", missing)
        ok, err = LinuxBackend._format_via_gdbus("/org/freedesktop/UDisks2/block_devices/sdb1", "X")
        assert ok is False and "gdbus" in err

    @pytest.mark.parametrize("device, node", [
        ("/dev/sdb1", "sdb1"),
        ("/dev/mmcblk0p1", "mmcblk0p1"),
        ("/dev/dm-0", "dm_2d0"),
    ])
    def test_udisks_object_path(self, device, node):
        path = LinuxBackend._udisks_object_path(device)
        assert path == f"/org/freedesktop/UDisks2/block_devices/{node}"


class TestLinuxEject:
    def test_slow_sync_does_not_fail_the_eject(self, monkeypatch):
        backend = LinuxBackend()
        calls = []

        def run(cmd, **kwargs):
            calls.append(" ".join(cmd[:2]))
            if cmd[0] == "sync":
                raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout"))
            out = {"findmnt": "/dev/sdb1\n", "lsblk": "sdb\n"}.get(cmd[0], "")
            return subprocess.CompletedProcess(cmd, 0, out, "")

        monkeypatch.setattr(subprocess, "run", run)
        res = backend.eject("/run/media/u/KINGSTON")
        assert res.ok
        assert "udisksctl unmount" in calls and "udisksctl power-off" in calls

    def test_sync_is_limited_to_the_flash_filesystem(self, linux):
        linux.eject("/run/media/u/KINGSTON")
        sync = next(c for c in linux.fake_run.calls if c[0] == "sync")
        assert sync == ["sync", "-f", "/run/media/u/KINGSTON"]

    def test_unmount_gets_minutes_not_seconds(self, monkeypatch):
        backend = LinuxBackend()
        timeouts = {}

        def run(cmd, **kwargs):
            timeouts[" ".join(cmd[:2])] = kwargs.get("timeout")
            out = {"findmnt": "/dev/sdb1\n", "lsblk": "sdb\n"}.get(cmd[0], "")
            return subprocess.CompletedProcess(cmd, 0, out, "")

        monkeypatch.setattr(subprocess, "run", run)
        backend.eject("/run/media/u/KINGSTON")
        assert timeouts["udisksctl unmount"] >= 120


class TestLinuxFindFlash:
    def test_picks_removable_and_caches_lsblk(self, monkeypatch):
        from torflash.platform import linux as linux_mod
        backend = LinuxBackend()
        mounted = ["/run/media/u/Data", "/run/media/u/KINGSTON"]
        lsblk_calls = []
        monkeypatch.setattr(linux_mod, "user_mount_dirs", lambda: list(mounted))
        monkeypatch.setattr(
            backend, "_removable_mounts",
            lambda: lsblk_calls.append(1) or helpers.removable_mounts(LSBLK),
        )
        assert backend.find_flash_mount() == "/run/media/u/KINGSTON"
        assert backend.find_flash_mount() == "/run/media/u/KINGSTON"
        assert len(lsblk_calls) == 1          # UI спрашивает каждые 2 секунды
        mounted.remove("/run/media/u/KINGSTON")
        assert backend.find_flash_mount() is None   # остался только внутренний том
        assert len(lsblk_calls) == 2

    def test_no_volumes(self, monkeypatch):
        from torflash.platform import linux as linux_mod
        backend = LinuxBackend()
        monkeypatch.setattr(linux_mod, "user_mount_dirs", lambda: [])
        assert backend.find_flash_mount() is None


class TestLinuxInstallUpdate:
    def test_restart_resets_the_pyinstaller_environment(self, tmp_path, monkeypatch):
        import os
        new, current = tmp_path / "TorFlash.new", tmp_path / "TorFlash"
        new.write_bytes(b"new")
        current.write_bytes(b"old")
        execs = []
        monkeypatch.delenv("PYINSTALLER_RESET_ENVIRONMENT", raising=False)
        monkeypatch.setattr(
            os, "execv",
            lambda path, argv: execs.append((path, argv, os.environ.get("PYINSTALLER_RESET_ENVIRONMENT"))),
        )
        LinuxBackend().install_update(str(new), str(current), ["--hidden"])
        assert current.read_bytes() == b"new"
        # Без сброса новый бинарник стартует на распакованных файлах старого.
        assert execs == [(str(current), [str(current), "--hidden"], "1")]
