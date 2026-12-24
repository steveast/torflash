"""Тесты способа установки: AppImage, системный пакет, автозапуск, идентификатор
результата поиска.

Запуск: python -m pytest tests/test_install.py -v
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from torflash import helpers  # noqa: E402
from torflash.platform import linux as linux_mod  # noqa: E402
from torflash.platform.linux import LinuxBackend  # noqa: E402
from torflash.update.assets import select_platform_asset  # noqa: E402

APPIMAGE_ENV = {"APPIMAGE": "/home/u/Apps/TorFlash-x86_64.AppImage", "APPDIR": "/tmp/.mount_TorFlaAbC"}
INSIDE = "/tmp/.mount_TorFlaAbC/usr/bin/TorFlash"


class TestInstallKind:
    def test_source_run(self):
        assert helpers.install_kind({}, "/usr/bin/python3", frozen=False) == "source"

    def test_plain_binary_in_a_user_folder(self):
        assert helpers.install_kind({}, "/home/u/Apps/TorFlash", True, True) == "binary"

    def test_binary_owned_by_the_package_manager(self):
        # /usr/bin из AUR: каталог не наш — обновляет pacman, а не мы.
        assert helpers.install_kind({}, "/usr/bin/TorFlash", True, False) == "package"

    def test_appimage(self):
        assert helpers.install_kind(APPIMAGE_ENV, INSIDE, True, True) == "appimage"

    def test_appimage_in_a_read_only_folder(self):
        assert helpers.install_kind(APPIMAGE_ENV, INSIDE, True, False) == "package"

    def test_writability_is_checked_for_the_image_not_the_mount(self, tmp_path):
        # Сам бинарник лежит в образе только для чтения — смотреть надо на
        # каталог файла .AppImage.
        apps, mount = tmp_path / "apps", tmp_path / "mount"
        bindir = mount / "usr" / "bin"
        apps.mkdir()
        bindir.mkdir(parents=True)
        (bindir / "TorFlash").write_bytes(b"x")
        bindir.chmod(0o555)
        try:
            env = {"APPIMAGE": str(apps / "TorFlash.AppImage"), "APPDIR": str(mount)}
            assert helpers.install_kind(env, str(bindir / "TorFlash"), True) == "appimage"
            # Тот же бинарник без AppImage — каталог не наш.
            assert helpers.install_kind({}, str(bindir / "TorFlash"), True) == "package"
        finally:
            bindir.chmod(0o755)


class TestAppImagePath:
    def test_found_when_we_run_from_the_mounted_image(self):
        assert helpers.appimage_path(APPIMAGE_ENV, INSIDE) == APPIMAGE_ENV["APPIMAGE"]

    def test_variable_inherited_from_another_appimage_is_ignored(self):
        # Бинарник запущен из терминала чужого AppImage: APPIMAGE указывает
        # на него, и «обновление» заменило бы постороннюю программу.
        assert helpers.appimage_path(APPIMAGE_ENV, "/home/u/Apps/TorFlash") == ""

    def test_sibling_mount_with_a_similar_name(self):
        assert helpers.appimage_path(APPIMAGE_ENV, "/tmp/.mount_TorFlaAbCd/usr/bin/TorFlash") == ""

    def test_not_an_appimage(self):
        assert helpers.appimage_path({}, INSIDE) == ""
        assert helpers.appimage_path({"APPIMAGE": "/x.AppImage"}, INSIDE) == ""


PATHS = [
    "/usr/bin/TorFlash",
    "/home/u/My Apps/TorFlash",
    "/a/b$c/Tor Flash",
    "/a/b\\c d",
    '/a/"q" x',
    "/a/100% x",
    "/a/`x` y",
    "/a/b\\$c d",
    "/home/u/Загрузки/Tor Flash.AppImage",
]


class TestDesktopExec:
    def test_simple_path_is_left_alone(self):
        assert helpers.desktop_exec_arg("/usr/bin/TorFlash") == "/usr/bin/TorFlash"

    def test_path_with_a_space_is_quoted(self):
        assert helpers.desktop_exec_arg("/home/u/My Apps/TorFlash") == '"/home/u/My Apps/TorFlash"'

    def test_reserved_characters_follow_the_spec(self):
        # Desktop Entry Spec: литеральный «$» в кавычках — это «\\$» в файле.
        assert helpers.desktop_exec_arg("/a/b$c d") == '"/a/b\\\\$c d"'
        assert helpers.desktop_exec_arg("/a/100%") == '"/a/100%%"'

    @pytest.mark.parametrize("path", PATHS)
    def test_round_trip(self, path):
        value = f"{helpers.desktop_exec_arg(path)} --hidden"
        assert helpers.desktop_exec_program(value) == path

    def test_unquoted_entry_from_an_older_version(self):
        old = "/tmp/.mount_TorFlaAbC/usr/bin/TorFlash --hidden"
        assert helpers.desktop_exec_program(old) == "/tmp/.mount_TorFlaAbC/usr/bin/TorFlash"
        assert helpers.desktop_exec_program("") == ""


@pytest.fixture
def backend(tmp_path, monkeypatch):
    b = LinuxBackend()
    b.AUTOSTART_FILE = tmp_path / "autostart" / "TorFlash.desktop"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    return b


def _exec_line(backend):
    lines = backend.AUTOSTART_FILE.read_text(encoding="utf-8").splitlines()
    return next(line for line in lines if line.startswith("Exec="))


class TestLinuxAutostart:
    def test_appimage_autostart_points_at_the_image_file(self, backend, monkeypatch):
        # Раньше в запись попадал sys.executable — путь во временной точке
        # монтирования, которой после перезагрузки нет.
        monkeypatch.setattr(linux_mod, "appimage_path", lambda: "/home/u/My Apps/TorFlash.AppImage")
        monkeypatch.setattr(sys, "executable", INSIDE)
        backend.set_autostart(True)
        assert _exec_line(backend) == 'Exec="/home/u/My Apps/TorFlash.AppImage" --hidden'
        assert backend.is_autostart_enabled()

    def test_plain_binary_autostart(self, backend, monkeypatch):
        monkeypatch.setattr(linux_mod, "appimage_path", lambda: "")
        monkeypatch.setattr(sys, "executable", "/home/u/Apps/TorFlash")
        backend.set_autostart(True)
        text = backend.AUTOSTART_FILE.read_text(encoding="utf-8")
        assert "Exec=/home/u/Apps/TorFlash --hidden\n" in text
        # Значок — по имени из темы, а не файл из временного каталога сборки.
        assert "Icon=torflash\n" in text

    def test_disable_removes_the_entry(self, backend, monkeypatch):
        monkeypatch.setattr(linux_mod, "appimage_path", lambda: "")
        backend.set_autostart(True)
        backend.set_autostart(False)
        assert not backend.is_autostart_enabled()

    def test_stale_entry_is_repaired(self, backend, monkeypatch, tmp_path):
        image = tmp_path / "TorFlash.AppImage"
        image.write_bytes(b"x")
        backend.AUTOSTART_FILE.parent.mkdir(parents=True)
        backend.AUTOSTART_FILE.write_text(
            "[Desktop Entry]\nExec=/tmp/.mount_TorFlaGONE/usr/bin/TorFlash --hidden\n", encoding="utf-8")
        monkeypatch.setattr(linux_mod, "appimage_path", lambda: str(image))
        assert backend.repair_autostart() is True
        assert _exec_line(backend) == f"Exec={image} --hidden"

    def test_working_entry_is_not_touched(self, backend, monkeypatch, tmp_path):
        other = tmp_path / "OtherTorFlash"
        other.write_bytes(b"x")
        backend.AUTOSTART_FILE.parent.mkdir(parents=True)
        original = f"[Desktop Entry]\nExec={other} --hidden\n"
        backend.AUTOSTART_FILE.write_text(original, encoding="utf-8")
        monkeypatch.setattr(linux_mod, "appimage_path", lambda: "")
        assert backend.repair_autostart() is False
        assert backend.AUTOSTART_FILE.read_text(encoding="utf-8") == original

    def test_source_run_never_rewrites_autostart(self, backend, monkeypatch):
        backend.AUTOSTART_FILE.parent.mkdir(parents=True)
        backend.AUTOSTART_FILE.write_text("[Desktop Entry]\nExec=/gone/TorFlash --hidden\n", encoding="utf-8")
        monkeypatch.setattr(sys, "frozen", False, raising=False)
        assert backend.repair_autostart() is False

    def test_no_entry_nothing_to_repair(self, backend):
        assert backend.repair_autostart() is False


class TestLinuxUpdateTarget:
    def test_appimage_is_replaced_as_a_file(self, monkeypatch):
        monkeypatch.setattr(linux_mod, "appimage_path", lambda: "/home/u/TorFlash.AppImage")
        assert LinuxBackend().update_target() == "/home/u/TorFlash.AppImage"

    def test_plain_binary_replaces_itself(self, monkeypatch):
        monkeypatch.setattr(linux_mod, "appimage_path", lambda: "")
        assert LinuxBackend().update_target() == sys.executable


def _assets(*names):
    return [{"name": n, "browser_download_url": f"https://x/{n}"} for n in names]


class TestAppImageAsset:
    RELEASE = _assets("TorFlash", "TorFlash.sha256", "TorFlash-x86_64.AppImage",
                      "TorFlash-x86_64.AppImage.sha256", "TorFlash.exe")

    def test_appimage_updates_to_an_appimage(self):
        chosen = select_platform_asset(self.RELEASE, "linux", appimage=True)
        assert chosen["name"] == "TorFlash-x86_64.AppImage"

    def test_plain_binary_still_gets_the_plain_binary(self):
        assert select_platform_asset(self.RELEASE, "linux")["name"] == "TorFlash"

    def test_release_without_an_appimage(self):
        # «Голый» бинарник на место образа не ставим.
        assert select_platform_asset(_assets("TorFlash", "TorFlash.exe"), "linux", appimage=True) is None


class TestResultId:
    def test_id_does_not_change_when_the_magnet_arrives_later(self):
        # У NNM/RuTracker magnet находят уже после старта загрузки; ключ слота
        # загрузки при этом должен остаться прежним.
        r = {"provider": "nnm", "page": "https://nnm/viewtopic.php?t=1", "magnet": ""}
        pinned = helpers.pin_result_id(r)
        r["magnet"] = "magnet:?xt=urn:btih:" + "a" * 40
        assert helpers._result_id(r) == pinned == "nnm::https://nnm/viewtopic.php?t=1"

    def test_unpinned_result_keeps_the_old_rule(self):
        assert helpers._result_id({"magnet": "magnet:?x"}) == "magnet:?x"
        assert helpers._result_id({}) == ""
