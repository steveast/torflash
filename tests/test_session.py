"""Тесты сессии: чтение библиотеки, пауза, ошибки торрента, обновление Windows.

libtorrent не нужен: SeedSession собирается без __init__ поверх подделок.

Запуск: python -m pytest tests/test_session.py -v
"""

import json
import locale
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from torflash import helpers  # noqa: E402
from torflash.session import seed_session  # noqa: E402
from torflash.session.seed_session import SeedSession  # noqa: E402

PAUSED, AUTO_MANAGED, UPLOAD_MODE = 0x10, 0x20, 0x4


class TestReadJsonFile:
    def test_cyrillic_titles_survive_any_locale(self, tmp_path, monkeypatch):
        # Windows: локаль cp1251, а файл записан в UTF-8. «И» в cp1251 не
        # декодируется вовсе — раньше это роняло запуск.
        monkeypatch.setattr(locale, "getpreferredencoding", lambda *_a: "cp1251")
        path = tmp_path / "library.json"
        path.write_text(json.dumps({"h": {"title": "Иван Васильевич меняет профессию"}},
                                   ensure_ascii=False), encoding="utf-8")
        assert helpers.read_json_file(path) == {"h": {"title": "Иван Васильевич меняет профессию"}}

    def test_file_written_in_the_locale_encoding_is_still_read(self, tmp_path, monkeypatch):
        monkeypatch.setattr(locale, "getpreferredencoding", lambda *_a: "cp1251")
        path = tmp_path / "library.json"
        path.write_bytes(json.dumps({"t": "Кино"}, ensure_ascii=False).encode("cp1251"))
        assert helpers.read_json_file(path) == {"t": "Кино"}

    def test_missing_and_broken_files(self, tmp_path):
        assert helpers.read_json_file(tmp_path / "nope.json") is None
        broken = tmp_path / "broken.json"
        broken.write_text("{not json", encoding="utf-8")
        assert helpers.read_json_file(broken) is None

    def test_library_loader_uses_it(self, tmp_path, monkeypatch):
        monkeypatch.setattr(locale, "getpreferredencoding", lambda *_a: "cp1251")
        lib = tmp_path / "library.json"
        lib.write_text(json.dumps({"h": {"title": "Игра"}}, ensure_ascii=False), encoding="utf-8")
        monkeypatch.setattr(seed_session, "LIBRARY_FILE", lib)
        session = SeedSession.__new__(SeedSession)
        assert session._load_library() == {"h": {"title": "Игра"}}

    def test_stats_loader_tolerates_garbage(self, tmp_path, monkeypatch):
        stats = tmp_path / "stats.json"
        stats.write_text("[1, 2]", encoding="utf-8")
        monkeypatch.setattr(seed_session, "STATS_FILE", stats)
        session = SeedSession.__new__(SeedSession)
        assert session._load_stats() == {"total_downloaded": 0, "total_uploaded": 0, "daily": {}}


class FakeHandle:
    def __init__(self, flags=AUTO_MANAGED):
        self._flags = flags
        self.calls = []

    def flags(self):
        return self._flags

    def unset_flags(self, flag):
        self.calls.append(("unset_flags", flag))
        self._flags &= ~flag

    def set_flags(self, flag):
        self.calls.append(("set_flags", flag))
        self._flags |= flag

    def pause(self):
        self.calls.append(("pause",))
        self._flags |= PAUSED

    def resume(self):
        self.calls.append(("resume",))
        self._flags &= ~PAUSED

    def clear_error(self):
        self.calls.append(("clear_error",))


def _session(handle=None, library=None):
    import threading

    session = SeedSession.__new__(SeedSession)
    session.lt = types.SimpleNamespace(torrent_flags=types.SimpleNamespace(
        paused=PAUSED, auto_managed=AUTO_MANAGED, upload_mode=UPLOAD_MODE))
    session._lock = threading.RLock()
    session._errors = {}
    session.handles = {"h": handle} if handle else {}
    session.library = library if library is not None else {"h": {"title": "t"}}
    session.saved = []
    session._save_library = lambda: session.saved.append(json.loads(json.dumps(session.library)))
    return session


def _status(flags=AUTO_MANAGED, errc=0, message="", progress=0.3, seeding=False):
    return types.SimpleNamespace(
        flags=flags, progress=progress, is_seeding=seeding,
        errc=types.SimpleNamespace(value=lambda: errc, message=lambda: message),
    )


class TestPause:
    def test_pause_takes_the_torrent_away_from_the_queue_manager(self):
        handle = FakeHandle()
        session = _session(handle)
        session.pause("h")
        # Порядок важен: с auto_managed libtorrent сам возобновит через ~30 с.
        assert handle.calls == [("unset_flags", AUTO_MANAGED), ("pause",)]
        assert session.is_paused("h") is True
        assert session.library["h"]["paused"] is True and session.saved

    def test_resume_returns_it_and_clears_errors(self):
        handle = FakeHandle(flags=PAUSED | UPLOAD_MODE)
        session = _session(handle, {"h": {"title": "t", "paused": True}})
        session._errors["h"] = "No space left on device"
        session.resume("h")
        assert ("clear_error",) in handle.calls
        assert ("unset_flags", UPLOAD_MODE) in handle.calls
        assert handle.calls[-2:] == [("set_flags", AUTO_MANAGED), ("resume",)]
        assert session.is_paused("h") is False
        assert "paused" not in session.library["h"]
        assert session._errors == {}

    def test_queued_torrent_is_not_shown_as_paused(self):
        # paused + auto_managed — это очередь libtorrent, а не пауза пользователя.
        session = _session(FakeHandle(flags=PAUSED | AUTO_MANAGED))
        assert session.is_paused("h") is False

    def test_unknown_torrent(self):
        session = _session()
        session.pause("nope")
        session.resume("nope")
        assert session.is_paused("nope") is False and session.saved == []


class TestTorrentError:
    def test_healthy_torrent_has_no_error(self):
        session = _session()
        assert session._status_error("h", _status()) == ""

    def test_write_failure_shows_up_as_upload_mode(self):
        # Диск полон: errc пуст, libtorrent лишь ставит upload_mode.
        session = _session()
        session._errors["h"] = "No space left on device"
        status = _status(flags=AUTO_MANAGED | UPLOAD_MODE)
        assert session._status_error("h", status) == "No space left on device"

    def test_write_failure_without_alert_text_still_reports(self):
        session = _session()
        assert session._status_error("h", _status(flags=UPLOAD_MODE)) != ""

    def test_error_code_is_reported(self):
        session = _session()
        assert session._status_error("h", _status(errc=5, message="Input/output error")) == "Input/output error"

    def test_seeding_in_upload_mode_is_fine(self):
        session = _session()
        status = _status(flags=UPLOAD_MODE, progress=1.0, seeding=True)
        assert session._status_error("h", status) == ""

    def test_stale_message_is_dropped_after_recovery(self):
        session = _session()
        session._errors["h"] = "No space left on device"
        assert session._status_error("h", _status()) == ""
        assert session._errors == {}


class TestWindowsUpdateHelper:
    CYRILLIC = "C:\\Users\\Иван\\Программы\\TorFlash.exe"

    def test_bat_is_ascii_and_carries_no_paths(self):
        from torflash.platform.windows import WindowsBackend
        bat = WindowsBackend._update_bat(4242)
        bat.encode("ascii")                      # раньше здесь был UnicodeEncodeError
        assert "4242" in bat
        assert "%TORFLASH_UPD_NEW%" in bat and "%TORFLASH_UPD_EXE%" in bat
        assert "Users" not in bat

    def test_paths_travel_in_the_environment(self):
        from torflash.platform.windows import WindowsBackend
        env = WindowsBackend._update_env({"PATH": "p"}, self.CYRILLIC + ".new", self.CYRILLIC, ["--hidden"])
        assert env["TORFLASH_UPD_NEW"] == self.CYRILLIC + ".new"
        assert env["TORFLASH_UPD_EXE"] == self.CYRILLIC
        assert env["TORFLASH_UPD_ARGS"] == '"--hidden"'
        assert env["PATH"] == "p"
        # Иначе перезапущенный .exe ищет библиотеки в каталоге старого процесса.
        assert env["PYINSTALLER_RESET_ENVIRONMENT"] == "1"

    def test_install_update_with_cyrillic_path(self, tmp_path, monkeypatch):
        import subprocess

        from torflash.platform.windows import WindowsBackend
        target = tmp_path / "Программы"
        target.mkdir()
        new, current = target / "TorFlash.exe.new", target / "TorFlash.exe"
        new.write_bytes(b"new")
        started = []
        monkeypatch.setattr(subprocess, "Popen", lambda cmd, **kw: started.append((cmd, kw)))
        WindowsBackend().install_update(str(new), str(current), [])
        (cmd, kwargs), = started
        bat = Path(cmd[2])
        assert cmd[:2] == ["cmd", "/c"] and bat.suffix == ".bat"
        bat.read_bytes().decode("ascii")
        assert kwargs["env"]["TORFLASH_UPD_EXE"] == str(current)
