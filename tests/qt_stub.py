"""Минимальная замена PyQt5.QtCore для тестов потоков-воркеров.

conftest.py подменяет PyQt5 на MagicMock, и класс, унаследованный от такого
«QThread», сам становится моком — его логику не проверить. Здесь настоящие
(хоть и крошечные) QThread и pyqtSignal: run() вызывается синхронно, сигналы
доставляются сразу. PyQt5 для этих тестов не нужен, они идут и в CI.
"""

import importlib
import sys
import types
from contextlib import contextmanager


class _BoundSignal:
    def __init__(self):
        self._slots = []
        self.emitted = []

    def connect(self, slot):
        self._slots.append(slot)

    def emit(self, *args):
        self.emitted.append(args)
        for slot in list(self._slots):
            slot(*args)


class pyqtSignal:
    """Дескриптор: у каждого экземпляра воркера свой сигнал."""

    def __init__(self, *_types):
        self._name = ""

    def __set_name__(self, owner, name):
        self._name = f"_signal_{name}"

    def __get__(self, obj, owner=None):
        if obj is None:
            return self
        if self._name not in obj.__dict__:
            obj.__dict__[self._name] = _BoundSignal()
        return obj.__dict__[self._name]


class QThread:
    def __init__(self, parent=None):
        self._parent = parent

    def start(self):
        self.run()

    def isRunning(self):
        return False

    def wait(self, _timeout=None):
        return True


@contextmanager
def real_worker_module(name: str):
    """Импортирует модуль воркера поверх заглушки QtCore и возвращает его.

    Поcле выхода прежние записи sys.modules восстановлены, так что остальные
    тесты продолжают видеть MagicMock из conftest.py."""
    stub = types.ModuleType("PyQt5.QtCore")
    stub.QThread = QThread
    stub.pyqtSignal = pyqtSignal
    saved = {key: sys.modules.get(key) for key in ("PyQt5.QtCore", name)}
    sys.modules["PyQt5.QtCore"] = stub
    sys.modules.pop(name, None)
    try:
        yield importlib.import_module(name)
    finally:
        for key, value in saved.items():
            if value is None:
                sys.modules.pop(key, None)
            else:
                sys.modules[key] = value
