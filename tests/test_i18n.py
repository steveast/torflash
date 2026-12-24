"""Тесты перевода интерфейса: состояния торрента и полнота английского словаря.

Запуск: python -m pytest tests/test_i18n.py -v
"""

import ast
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

from torflash import i18n  # noqa: E402


@pytest.fixture
def english():
    previous = i18n.current_language()
    i18n.set_language("en")
    yield
    i18n.set_language(previous)


def _translated_literals():
    """Все строковые литералы, переданные в _t(), с местом вызова."""
    found = []
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == "_t" and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                found.append((node.args[0].value, f"{path.relative_to(SRC)}:{node.lineno}"))
    return found


class TestTorrentStates:
    def test_state_is_translated_when_asked_not_at_import(self, english):
        # Язык выставляется уже после импорта модулей: список, переведённый
        # при импорте, оставался русским и в английском интерфейсе.
        assert i18n.dl_state(3) == "downloading"
        assert i18n.dl_state(5) == "seeding"

    def test_russian_is_the_source_language(self):
        assert i18n.current_language() == "ru"
        assert i18n.dl_state(3) == "скачивание"

    def test_every_state_has_a_translation(self):
        assert all(name in i18n._EN for name in i18n.DL_STATES)

    def test_unknown_state_is_shown_as_is(self):
        assert i18n.dl_state(42) == "42"


class TestDictionary:
    def test_every_ui_string_has_an_english_translation(self):
        missing = [(text, where) for text, where in _translated_literals() if text not in i18n._EN]
        assert missing == []

    def test_placeholders_match(self):
        broken = [ru for ru, en in i18n._EN.items() if ru.count("{}") != en.count("{}")]
        assert broken == []

    def test_scan_actually_finds_strings(self):
        # Страховка: если _t переименуют, проверка выше не должна тихо «пройти».
        assert len(_translated_literals()) > 100
