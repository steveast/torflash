"""Самопроверка бинарника: агрегация результатов и место вызова в точке входа.

Сами проверки (Qt, libtorrent) здесь не запускаются — им нужны настоящие
библиотеки и дисплей; их гоняет CI на собранном бинарнике."""

import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from torflash.selftest import _report_path, run_checks, run_selftest  # noqa: E402

ENTRY = Path(__file__).resolve().parent.parent / "src" / "rutor_search.py"


def _ok():
    return "fine"


def _boom():
    raise ImportError("No module named 'PyQt5'")


class TestRunChecks:
    def test_all_pass(self):
        lines, failed = run_checks([("a", _ok), ("b", lambda: "")])
        assert failed == 0
        assert lines == ["ok    a: fine", "ok    b"]

    def test_failure_is_counted_and_does_not_stop_the_rest(self):
        lines, failed = run_checks([("qt", _boom), ("after", _ok)])
        assert failed == 1
        assert lines[0] == "FAIL  qt: ImportError: No module named 'PyQt5'"
        assert lines[-1] == "ok    after: fine"


class TestRunSelftest:
    def test_exit_code_zero_and_report_file(self, tmp_path, capsys):
        report = tmp_path / "selftest.log"
        code = run_selftest(["TorFlash", "--selftest", str(report)], checks=[("a", _ok)])
        assert code == 0
        text = report.read_text(encoding="utf-8")
        assert text.endswith("selftest: OK\n")
        assert capsys.readouterr().out == text

    def test_exit_code_one_on_failure(self, capsys):
        code = run_selftest(["TorFlash", "--selftest"], checks=[("qt", _boom), ("a", _ok)])
        assert code == 1
        assert "selftest: FAILED (1 of 2 checks)" in capsys.readouterr().out

    def test_report_path_parsing(self):
        assert _report_path(["TorFlash", "--selftest"]) == ""
        assert _report_path(["TorFlash", "--selftest", "--hidden"]) == ""
        assert _report_path(["TorFlash", "--selftest", "out.log"]) == "out.log"


class TestEntryPointOrder:
    def test_selftest_runs_before_native_imports(self):
        """Регрессия: если --selftest обрабатывать после `import PyQt5`, сборка
        без PyQt5 упадёт на импорте и до отчёта не дойдёт."""
        body = ast.parse(ENTRY.read_text(encoding="utf-8")).body

        def imports_native(node) -> bool:
            for sub in ast.walk(node):
                if isinstance(sub, ast.Import):
                    names = [a.name for a in sub.names]
                elif isinstance(sub, ast.ImportFrom):
                    names = [sub.module or ""]
                else:
                    continue
                if any(n.split(".")[0] in ("PyQt5", "libtorrent") for n in names):
                    return True
            return False

        selftest_at = next(
            i for i, node in enumerate(body)
            if isinstance(node, ast.If) and "--selftest" in ast.unparse(node.test)
        )
        first_native_at = next(i for i, node in enumerate(body) if imports_native(node))
        assert selftest_at < first_native_at


class TestChildEnvironment:
    def test_leaked_bundle_path_fails_the_check(self, monkeypatch):
        import pytest
        from torflash import selftest
        monkeypatch.setattr(sys, "_MEIPASS", "/tmp/_MEIabc", raising=False)
        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.setenv("LD_LIBRARY_PATH", "/tmp/_MEIabc:/opt/x")
        with pytest.raises(RuntimeError, match="LD_LIBRARY_PATH"):
            selftest._check_child_environment()

    def test_cleaned_environment_passes(self, monkeypatch):
        from torflash import selftest
        monkeypatch.setattr(sys, "_MEIPASS", "/tmp/_MEIabc", raising=False)
        monkeypatch.setattr(sys, "platform", "linux")
        monkeypatch.setenv("LD_LIBRARY_PATH", "/opt/x")
        assert "not leaked" in selftest._check_child_environment()

    def test_source_run_has_nothing_to_clean(self, monkeypatch):
        from torflash import selftest
        monkeypatch.delattr(sys, "_MEIPASS", raising=False)
        assert "not a bundle" in selftest._check_child_environment()

    def test_entry_point_cleans_before_the_selftest_branch(self):
        """Иначе самопроверка увидела бы ещё не вычищенное окружение."""
        body = ast.parse(ENTRY.read_text(encoding="utf-8")).body
        cleaned_at = next(
            i for i, node in enumerate(body)
            if isinstance(node, ast.Expr) and "restore_system_library_path" in ast.unparse(node)
        )
        selftest_at = next(
            i for i, node in enumerate(body)
            if isinstance(node, ast.If) and "--selftest" in ast.unparse(node.test)
        )
        assert cleaned_at < selftest_at
