"""Тесты потоков-воркеров: копирование на флешку и ожидание загрузки.

Логика воркеров проверяется по-настоящему, но без Qt: см. tests/qt_stub.py.

Запуск: python -m pytest tests/test_workers.py -v
"""

import os
import subprocess
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from qt_stub import real_worker_module  # noqa: E402


@pytest.fixture
def copy_mod():
    with real_worker_module("torflash.workers.copy_worker") as mod:
        yield mod


@pytest.fixture
def dl_mod(monkeypatch):
    with real_worker_module("torflash.session.download_worker") as mod:
        monkeypatch.setattr(mod.DownloadWorker, "_pause", lambda self, _s: None)
        yield mod


def _tree(tmp_path, files: dict):
    src, dst = tmp_path / "src", tmp_path / "flash"
    src.mkdir()
    dst.mkdir()
    for rel, size in files.items():
        path = src / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(os.urandom(size))
    return src, dst


class TestCopyWorker:
    def test_fat32_limit_splits_big_files(self, copy_mod, tmp_path):
        src, dst = _tree(tmp_path, {"movie.avi": 2500, "small.srt": 10})
        worker = copy_mod.CopyWorker(str(src), ["movie.avi", "small.srt"], str(dst), 1000)
        worker.run()
        assert worker.failed.emitted == []
        parts = sorted(p.name for p in dst.iterdir())
        assert parts == ["movie.part000.avi", "movie.part001.avi", "movie.part002.avi", "small.srt"]
        joined = b"".join((dst / p).read_bytes() for p in parts[:3])
        assert joined == (src / "movie.avi").read_bytes()

    @pytest.mark.parametrize("no_limit", [0, None])
    def test_no_limit_keeps_big_files_whole(self, copy_mod, tmp_path, no_limit):
        # exFAT/NTFS: файл больше 4 ГиБ допустим, резать не нужно.
        src, dst = _tree(tmp_path, {"movie.mkv": 2500})
        worker = copy_mod.CopyWorker(str(src), ["movie.mkv"], str(dst), no_limit)
        worker.run()
        assert worker.failed.emitted == []
        assert [p.name for p in dst.iterdir()] == ["movie.mkv"]
        assert (dst / "movie.mkv").read_bytes() == (src / "movie.mkv").read_bytes()

    def test_data_is_flushed_to_the_drive(self, copy_mod, tmp_path, monkeypatch):
        synced = []
        real_fsync = os.fsync
        monkeypatch.setattr(copy_mod.os, "fsync", lambda fd: synced.append(fd) or real_fsync(fd))
        monkeypatch.setattr(copy_mod, "SYNC_EVERY", 1000)
        src, dst = _tree(tmp_path, {"a.mkv": 3000, "b.avi": 2500})
        copy_mod.CopyWorker(str(src), ["a.mkv"], str(dst), 0).run()
        whole = len(synced)
        assert whole >= 1                      # копия целиком
        copy_mod.CopyWorker(str(src), ["b.avi"], str(dst), 1000).run()
        assert len(synced) - whole >= 3        # каждая из трёх частей

    def test_cancel_leaves_no_partial_file(self, copy_mod, tmp_path):
        src, dst = _tree(tmp_path, {"movie.mkv": 5000})
        worker = copy_mod.CopyWorker(str(src), ["movie.mkv"], str(dst), 0)
        worker.cancel()
        worker.run()
        assert list(dst.iterdir()) == []
        assert worker.done.emitted == []
        assert len(worker.failed.emitted) == 1

    def test_cancel_during_split_removes_the_unfinished_part(self, copy_mod, tmp_path):
        src, dst = _tree(tmp_path, {"movie.avi": 2500})
        worker = copy_mod.CopyWorker(str(src), ["movie.avi"], str(dst), 1000)
        worker.cancel()
        worker.run()
        assert list(dst.iterdir()) == []
        assert worker.done.emitted == []

    def test_cancelled_mkvmerge_is_not_reported_as_io_error(self, copy_mod, tmp_path, monkeypatch):
        src, dst = _tree(tmp_path, {"movie.mkv": 2500})
        (dst / "movie-001.mkv").write_bytes(b"half-written part")

        class Proc:
            stdout = iter(())
            returncode = -15

            def terminate(self):
                pass

            def wait(self):
                return self.returncode

        monkeypatch.setattr(copy_mod.shutil, "which", lambda _name: "/usr/bin/mkvmerge")
        monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: Proc())
        worker = copy_mod.CopyWorker(str(src), ["movie.mkv"], str(dst), 1000)
        worker.cancel()
        worker.run()
        assert len(worker.failed.emitted) == 1
        assert "mkvmerge" not in worker.failed.emitted[0][0]
        assert list(dst.iterdir()) == []       # недорезанные части убраны

    def test_existing_copy_is_skipped(self, copy_mod, tmp_path):
        src, dst = _tree(tmp_path, {"movie.mkv": 500})
        (dst / "movie.mkv").write_bytes(b"x" * 500)
        worker = copy_mod.CopyWorker(str(src), ["movie.mkv"], str(dst), 0)
        worker.run()
        assert (dst / "movie.mkv").read_bytes() == b"x" * 500
        assert len(worker.done.emitted) == 1


class _Status:
    def __init__(self, **kw):
        self.has_metadata = True
        self.state = 3
        self.progress = 0.25
        self.download_rate = 0
        self.num_peers = 0
        self.is_seeding = False
        self.__dict__.update(kw)


class _Files:
    def num_files(self):
        return 1

    def file_path(self, _i):
        return "movie.mkv"


class _Handle:
    def __init__(self, statuses):
        self._statuses = list(statuses)

    def status(self):
        return self._statuses.pop(0) if len(self._statuses) > 1 else self._statuses[0]

    def torrent_file(self):
        return types.SimpleNamespace(total_size=lambda: 1000, files=lambda: _Files())


class _Seed:
    def __init__(self, handle, errors=()):
        self.handle = handle
        self.errors = list(errors)
        self.removed = []
        self.completed = []

    def add(self, *args, **kwargs):
        return "a" * 40

    def get_handle(self, _hash):
        return self.handle

    def set_pending_flash(self, *args):
        self.pending = args

    def update_metadata(self, _hash):
        pass

    def torrent_error(self, _hash):
        return self.errors.pop(0) if self.errors else ""

    def remove(self, info_hash, delete_files=False):
        self.removed.append((info_hash, delete_files))

    def mark_completed(self, info_hash):
        self.completed.append(info_hash)


class TestDownloadWorker:
    def test_disk_error_stops_the_wait_and_keeps_the_torrent(self, dl_mod):
        seed = _Seed(_Handle([_Status()]), errors=["", "No space left on device", "No space left on device"])
        worker = dl_mod.DownloadWorker(seed, "magnet:?xt=urn:btih:" + "a" * 40, "/tmp/x")
        worker.run()
        assert worker.done.emitted == []
        assert len(worker.failed.emitted) == 1
        assert "No space left on device" in worker.failed.emitted[0][0]
        # Скачанное не удаляем: торрент остаётся в библиотеке для возобновления.
        assert seed.removed == []

    def test_finished_download_is_reported(self, dl_mod):
        seed = _Seed(_Handle([_Status(), _Status(progress=1.0, is_seeding=True, state=5)]))
        worker = dl_mod.DownloadWorker(seed, "magnet:?xt=urn:btih:" + "a" * 40, "/tmp/x")
        worker.run()
        assert worker.failed.emitted == []
        assert worker.done.emitted == [("/tmp/x", ["movie.mkv"], "a" * 40)]
        assert seed.completed == ["a" * 40]

    def test_manual_copy_folder_is_stored_with_the_torrent(self, dl_mod):
        seed = _Seed(_Handle([_Status(), _Status(progress=1.0, is_seeding=True, state=5)]))
        worker = dl_mod.DownloadWorker(
            seed, "magnet:?xt=urn:btih:" + "a" * 40, "/tmp/x",
            mark_pending_flash=True, copy_dst="/mnt/nas/Movies")
        worker.run()
        assert seed.pending == ("a" * 40, True, "/mnt/nas/Movies")

    def test_cancel_and_stop_interrupt_the_wait_at_once(self):
        import time
        # Без подмены _pause: проверяем саму паузу. Раньше отмена и выход из
        # приложения ждали конца time.sleep.
        with real_worker_module("torflash.session.download_worker") as mod:
            for method in ("cancel", "stop"):
                worker = mod.DownloadWorker(_Seed(_Handle([_Status()])), "magnet:?x", "/tmp/x")
                getattr(worker, method)()
                started = time.monotonic()
                worker._pause(5)
                assert time.monotonic() - started < 0.5

    def test_cancel_during_download_removes_the_torrent(self, dl_mod):
        seed = _Seed(_Handle([_Status()]))
        worker = dl_mod.DownloadWorker(seed, "magnet:?xt=urn:btih:" + "a" * 40, "/tmp/x")
        worker.cancel()
        worker.run()
        assert seed.removed == [("a" * 40, True)]
        assert len(worker.failed.emitted) == 1 and worker.done.emitted == []
