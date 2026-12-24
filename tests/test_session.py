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


class FakeLt:
    """Часть libtorrent, нужная восстановлению торрентов. Содержимое с
    пометкой BROKEN (и пустой файл) считается повреждённым."""

    def __init__(self):
        self.torrent_flags = types.SimpleNamespace(
            paused=PAUSED, auto_managed=AUTO_MANAGED, upload_mode=UPLOAD_MODE)

    @staticmethod
    def _params(**extra):
        return types.SimpleNamespace(save_path="", trackers=[], flags=AUTO_MANAGED, ti=None, **extra)

    def read_resume_data(self, data):
        if not data or b"BROKEN" in data:
            raise RuntimeError("invalid bencoding")
        return self._params(origin="resume")

    def add_torrent_params(self):
        return self._params(origin="torrent")

    def bdecode(self, data):
        return None if b"BROKEN" in data else {"info": {}}

    def torrent_info(self, decoded):
        if decoded is None:
            raise RuntimeError("not a torrent file")
        return "torrent-info"

    def parse_magnet_uri(self, uri):
        if not uri.startswith("magnet:"):
            raise RuntimeError("unsupported URL protocol")
        return self._params(origin="magnet")


def _restorable(tmp_path, monkeypatch, library):
    resume, cache = tmp_path / "resume", tmp_path / "torrents"
    resume.mkdir()
    cache.mkdir()
    monkeypatch.setattr(seed_session, "RESUME_DIR", resume)
    monkeypatch.setattr(seed_session, "TORRENTS_CACHE_DIR", cache)
    session = _session(library=library)
    session.lt = FakeLt()
    session.added = []
    session.ses = types.SimpleNamespace(
        add_torrent=lambda params: session.added.append(params) or FakeHandle())
    return session, resume, cache


MAGNET = "magnet:?xt=urn:btih:" + "a" * 40


class TestRestore:
    def test_resume_file_is_preferred(self, tmp_path, monkeypatch):
        session, resume, cache = _restorable(tmp_path, monkeypatch, {"h": {"magnet": MAGNET}})
        (resume / "h.dat").write_bytes(b"resume")
        (cache / "h.torrent").write_bytes(b"torrent")
        session._restore_torrents()
        assert [p.origin for p in session.added] == ["resume"]
        assert "h" in session.handles

    def test_broken_resume_falls_back_to_the_torrent_file(self, tmp_path, monkeypatch):
        # Запись resume-файла оборвалась при выключении. Раньше торрент после
        # этого не восстанавливался вовсе, хотя .torrent лежал рядом целый.
        session, resume, cache = _restorable(
            tmp_path, monkeypatch, {"h": {"magnet": MAGNET, "save_path": "/data/movies"}})
        (resume / "h.dat").write_bytes(b"BROKEN")
        (cache / "h.torrent").write_bytes(b"torrent")
        session._restore_torrents()
        (params,) = session.added
        assert params.origin == "torrent" and params.ti == "torrent-info"
        assert params.save_path == "/data/movies"
        assert "h" in session.handles

    def test_truncated_resume_file(self, tmp_path, monkeypatch):
        session, resume, cache = _restorable(tmp_path, monkeypatch, {"h": {"magnet": MAGNET}})
        (resume / "h.dat").write_bytes(b"")
        (cache / "h.torrent").write_bytes(b"torrent")
        session._restore_torrents()
        assert [p.origin for p in session.added] == ["torrent"]

    def test_everything_on_disk_broken_falls_back_to_the_magnet(self, tmp_path, monkeypatch):
        session, resume, cache = _restorable(tmp_path, monkeypatch, {"h": {"magnet": MAGNET}})
        (resume / "h.dat").write_bytes(b"BROKEN")
        (cache / "h.torrent").write_bytes(b"BROKEN")
        session._restore_torrents()
        assert [p.origin for p in session.added] == ["magnet"]

    def test_nothing_usable_is_logged_and_skipped(self, tmp_path, monkeypatch, capsys):
        library = {"dead": {"magnet": ""}, "ok": {"magnet": MAGNET}}
        session, resume, _cache = _restorable(tmp_path, monkeypatch, library)
        (resume / "dead.dat").write_bytes(b"BROKEN")
        session._restore_torrents()
        # Один негодный торрент не мешает остальным.
        assert list(session.handles) == ["ok"]
        assert "restore failed for dead" in capsys.readouterr().out

    def test_user_pause_survives_the_fallback(self, tmp_path, monkeypatch):
        session, resume, cache = _restorable(
            tmp_path, monkeypatch, {"h": {"magnet": MAGNET, "paused": True}})
        (resume / "h.dat").write_bytes(b"BROKEN")
        (cache / "h.torrent").write_bytes(b"torrent")
        session._restore_torrents()
        (params,) = session.added
        assert params.flags & PAUSED and not params.flags & AUTO_MANAGED


class _ResumeSaved:
    def __init__(self, handle):
        self.handle = handle
        self.params = b"params"


class _ResumeFailed:
    def __init__(self, handle):
        self.handle = handle


class _ResumeHandle:
    """Отвечает на save_resume_data алертом в очередь сессии (или молчит)."""

    def __init__(self, name, queue, answer=_ResumeSaved):
        self.name = name
        self.queue = queue
        self.answer = answer

    def is_valid(self):
        return True

    def status(self):
        return types.SimpleNamespace(has_metadata=True)

    def info_hash(self):
        return self.name

    def save_resume_data(self):
        if self.answer is not None:
            self.queue.append(self.answer(self))


def _saving_session(tmp_path, monkeypatch, answers):
    resume = tmp_path / "resume"
    resume.mkdir()
    monkeypatch.setattr(seed_session, "RESUME_DIR", resume)
    session = _session()
    queue = []
    session.handles = {f"h{i}": _ResumeHandle(f"h{i}", queue, a) for i, a in enumerate(answers)}
    other = type("other_alert", (), {})
    session.lt = types.SimpleNamespace(
        save_resume_data_alert=_ResumeSaved, save_resume_data_failed_alert=_ResumeFailed,
        file_error_alert=other, torrent_error_alert=other, udp_error_alert=other,
        write_resume_data_buf=lambda params: b"resume-bytes",
    )

    def pop_alerts():
        taken = list(queue)
        queue.clear()
        return taken
    session.ses = types.SimpleNamespace(pop_alerts=pop_alerts)
    session._resume_pending = 0
    session.update_stats = lambda: None
    return session, resume


class TestShutdown:
    def test_returns_as_soon_as_every_torrent_answered(self, tmp_path, monkeypatch):
        import time
        session, resume = _saving_session(tmp_path, monkeypatch, [_ResumeSaved, _ResumeSaved, _ResumeFailed])
        started = time.monotonic()
        session.shutdown(timeout=5)
        # Раньше выход всегда ждал полные 5 секунд.
        assert time.monotonic() - started < 1.0
        assert sorted(p.name for p in resume.iterdir()) == ["h0.dat", "h1.dat"]
        assert (resume / "h0.dat").read_bytes() == b"resume-bytes"

    def test_no_torrents_no_wait(self, tmp_path, monkeypatch):
        import time
        session, _resume = _saving_session(tmp_path, monkeypatch, [])
        started = time.monotonic()
        session.shutdown(timeout=5)
        assert time.monotonic() - started < 0.5

    def test_silent_torrent_is_bounded_by_the_timeout(self, tmp_path, monkeypatch):
        import time
        session, resume = _saving_session(tmp_path, monkeypatch, [_ResumeSaved, None])
        started = time.monotonic()
        session.shutdown(timeout=0.3)
        assert 0.25 <= time.monotonic() - started < 2.0
        assert [p.name for p in resume.iterdir()] == ["h0.dat"]

    def test_stale_counter_does_not_stretch_the_exit(self, tmp_path, monkeypatch):
        import time
        session, _resume = _saving_session(tmp_path, monkeypatch, [_ResumeSaved])
        session._resume_pending = 7  # когда-то потерянные ответы
        started = time.monotonic()
        session.shutdown(timeout=5)
        assert time.monotonic() - started < 1.0

    def test_resume_file_is_written_atomically(self, tmp_path, monkeypatch):
        session, resume = _saving_session(tmp_path, monkeypatch, [_ResumeSaved])
        (resume / "h0.dat").write_bytes(b"old")
        session.shutdown(timeout=1)
        assert (resume / "h0.dat").read_bytes() == b"resume-bytes"
        assert not list(resume.glob("*.tmp"))


class TestPendingCopy:
    def test_manual_folder_is_remembered_with_the_mark(self):
        session = _session()
        session.set_pending_flash("h", True, "/mnt/nas/Movies")
        assert session.library["h"] == {"title": "t", "pending_flash_copy": True, "copy_dst": "/mnt/nas/Movies"}
        assert session.saved

    def test_flash_mark_drops_an_old_folder(self):
        session = _session(library={"h": {"title": "t", "copy_dst": "/old"}})
        session.set_pending_flash("h", True)
        assert session.library["h"] == {"title": "t", "pending_flash_copy": True}

    def test_clear_removes_both(self):
        session = _session(library={"h": {"title": "t", "pending_flash_copy": True, "copy_dst": "/x"}})
        session.clear_pending_flash("h")
        assert session.library["h"] == {"title": "t"}

    def test_clear_without_a_mark_does_not_rewrite_the_library(self):
        session = _session()
        session.clear_pending_flash("h")
        session.clear_pending_flash("missing")
        assert session.saved == []
