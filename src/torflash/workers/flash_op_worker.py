"""TorFlash: извлечение и форматирование флешки в фоновом потоке (QThread)."""

import traceback

from PyQt5.QtCore import QThread, pyqtSignal

from torflash.platform.base import OpResult, PlatformBackend


class FlashOpWorker(QThread):
    """Выполняет backend.eject / backend.format_fat32 вне потока интерфейса.

    Обе операции ждут сброса буферов на носитель — после большой копии это
    минуты. В UI-потоке окно на это время замирало, а короткий таймаут давал
    ложный отказ «Безопасно извлечь»."""

    status = pyqtSignal(str)          # шаг: sync / unmount / format / remount / poweroff
    finished_op = pyqtSignal(object)  # OpResult

    EJECT = "eject"
    FORMAT = "format"

    def __init__(self, backend: PlatformBackend, op: str, mount: str,
                 label: str = "", parent=None):
        super().__init__(parent)
        self.backend = backend
        self.op = op
        self.mount = mount
        self.label = label

    def run(self):
        try:
            if self.op == self.FORMAT:
                res = self.backend.format_fat32(self.mount, self.label,
                                                on_status=self.status.emit)
            else:
                res = self.backend.eject(self.mount, on_status=self.status.emit)
        except Exception as e:
            print(f"[flash] {self.op} crashed\n{traceback.format_exc()}", flush=True)
            res = OpResult(ok=False, step="error", message=str(e))
        self.finished_op.emit(res)
