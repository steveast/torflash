"""Тесты исправлений безопасности и корректности (v1.9.0).

Покрывают: path-traversal containment, поиск томов пользователя, разбор версий,
группировку частей фильма, проверку контрольной суммы обновления,
работоспособность CLI. PyQt5 замокан в conftest.py.

Запуск: python -m pytest tests/test_safety.py -v
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


class TestSafeJoin:
    def test_normal_subpath_allowed(self, tmp_path):
        from torflash.helpers import _safe_join
        dst = _safe_join(tmp_path, "sub/film.mkv")
        assert dst is not None
        assert str(dst).startswith(str(tmp_path.resolve()))

    def test_parent_traversal_blocked(self, tmp_path):
        from torflash.helpers import _safe_join
        assert _safe_join(tmp_path, "../../evil") is None

    def test_deep_traversal_blocked(self, tmp_path):
        from torflash.helpers import _safe_join
        assert _safe_join(tmp_path, "a/../../../../etc/passwd") is None

    def test_absolute_escape_blocked(self, tmp_path):
        from torflash.helpers import _safe_join
        # Абсолютный путь в rel не должен утаскивать за пределы root
        assert _safe_join(tmp_path, "/etc/passwd") is None

    def test_plain_name_allowed(self, tmp_path):
        from torflash.helpers import _safe_join
        dst = _safe_join(tmp_path, "movie.mkv")
        assert dst == (tmp_path.resolve() / "movie.mkv")


class TestUserMountDirs:
    def test_missing_base(self, tmp_path):
        from torflash.helpers import user_mount_dirs
        assert user_mount_dirs([str(tmp_path / "nope")]) == []

    def test_empty_base(self, tmp_path):
        from torflash.helpers import user_mount_dirs
        assert user_mount_dirs([str(tmp_path)]) == []

    def test_writable_child_found(self, tmp_path):
        from torflash.helpers import user_mount_dirs
        (tmp_path / "FLASH").mkdir()
        assert user_mount_dirs([str(tmp_path)]) == [str(tmp_path / "FLASH")]

    def test_ignores_files(self, tmp_path):
        from torflash.helpers import user_mount_dirs
        (tmp_path / "afile").write_text("x")
        assert user_mount_dirs([str(tmp_path)]) == []

    def test_scans_every_base_in_stable_order(self, tmp_path):
        # /run/media/<user> (Arch, Fedora) и /media/<user> (Debian, Ubuntu).
        from torflash.helpers import user_mount_dirs
        run_media, media = tmp_path / "run-media", tmp_path / "media"
        (run_media / "B").mkdir(parents=True)
        (run_media / "A").mkdir()
        (media / "UBUNTU").mkdir(parents=True)
        assert user_mount_dirs([str(run_media), str(media)]) == [
            str(run_media / "A"), str(run_media / "B"), str(media / "UBUNTU"),
        ]

    def test_default_bases_cover_debian_layout(self, monkeypatch):
        from torflash import helpers
        seen = []
        monkeypatch.setattr(helpers, "_current_user", lambda: "alice")
        monkeypatch.setattr(helpers.Path, "iterdir", lambda self: seen.append(str(self)) or iter(()))
        helpers.user_mount_dirs()
        assert seen == ["/run/media/alice", "/media/alice"]


class TestVersionTuple:
    def test_with_v_prefix(self):
        from torflash.helpers import _version_tuple
        assert _version_tuple("v1.9.0") == (1, 9, 0)

    def test_plain(self):
        from torflash.helpers import _version_tuple
        assert _version_tuple("1.8") == (1, 8)

    def test_ordering(self):
        from torflash.helpers import _version_tuple
        assert _version_tuple("1.9.0") > _version_tuple("1.8.0")
        assert _version_tuple("1.10.0") > _version_tuple("1.9.0")

    def test_trailing_garbage_stops(self):
        from torflash.helpers import _version_tuple
        # На первом нечисловом компоненте разбор останавливается.
        assert _version_tuple("1.9.0-rc1") == (1, 9)


class TestGroupMovieParts:
    def test_split_parts_regroup(self):
        from torflash.helpers import group_movie_parts, _split_copy_part_name
        # имена частей как их генерирует _split_copy
        files = [
            (Path(_split_copy_part_name("Film", ".mkv", i)), 1000, float(i))
            for i in range(3)
        ]
        groups = group_movie_parts(files)
        assert len(groups) == 1
        assert groups[0]["count"] == 3
        assert groups[0]["title"] == "Film.mkv"

    def test_single_file_keeps_name(self):
        from torflash.helpers import group_movie_parts
        groups = group_movie_parts([(Path("Movie.2024.mkv"), 500, 1.0)])
        assert len(groups) == 1
        assert groups[0]["title"] == "Movie.2024.mkv"
        assert groups[0]["count"] == 1


class TestSizeParserEdges:
    def test_tb(self):
        from torflash.helpers import parse_size_text, SIZE_FACTORS
        if "TB" in SIZE_FACTORS:
            assert parse_size_text("2 TB") == 2 * SIZE_FACTORS["TB"]

    def test_garbage_is_zero(self):
        from torflash.helpers import parse_size_text
        assert parse_size_text("not a size") == 0

    def test_nbsp_separator(self):
        from torflash.helpers import parse_size_text
        assert parse_size_text("1,5\xa0GB") == int(1.5 * 1024**3)


class TestUpdateChecksumParse:
    def test_parses_sha256sum_format(self):
        from torflash.helpers import _sha256_from_sumfile
        digest = "a" * 64
        assert _sha256_from_sumfile(f"{digest}  TorFlash") == digest

    def test_rejects_short(self):
        from torflash.helpers import _sha256_from_sumfile
        assert _sha256_from_sumfile("deadbeef  TorFlash") == ""

    def test_empty(self):
        from torflash.helpers import _sha256_from_sumfile
        assert _sha256_from_sumfile("") == ""

    def test_uppercase_normalized(self):
        from torflash.helpers import _sha256_from_sumfile
        digest = "A" * 64
        assert _sha256_from_sumfile(digest) == "a" * 64


class TestCliImports:
    def test_cli_module_imports(self):
        # Регрессия: CLI импортировал удалённые MIRRORS/parse — ImportError.
        import torflash_cli
        assert hasattr(torflash_cli, "cmd_search")
        assert hasattr(torflash_cli, "main")


class TestNoShadowingImports:
    def test_functions_do_not_reimport_module_level_names(self):
        # `from x import QTimer` внутри функции делает имя локальным для ВСЕЙ
        # функции: любое обращение к нему выше этой строки падает с
        # UnboundLocalError уже при запуске. Модули с Qt тестами не
        # исполняются (в CI нет PyQt5), поэтому ловим статически.
        import ast
        src = Path(__file__).resolve().parent.parent / "src"
        found = []
        for path in sorted(src.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            top = set()
            for node in tree.body:
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    top.update((a.asname or a.name).split(".")[0] for a in node.names)
            for fn in ast.walk(tree):
                if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for node in ast.walk(fn):
                    if isinstance(node, (ast.Import, ast.ImportFrom)):
                        for a in node.names:
                            name = (a.asname or a.name).split(".")[0]
                            if name in top:
                                found.append(f"{path.relative_to(src)}:{node.lineno} {fn.name}() re-imports {name}")
        assert found == []
