"""TorFlash: слот активной загрузки/копирования в UI (dataclass)."""

from dataclasses import dataclass


@dataclass
class _DlSlot:
    result: dict
    phase: str = "dl"           # "dl" | "copy"
    progress: tuple = (0, "")
    worker: object = None       # DownloadWorker | None
    copy_worker: object = None  # CopyWorker | None
    use_flash: bool = False     # после загрузки сделать копию
    copy_dst: str = ""          # папка копии, выбранная вручную ("" — флешка)
    dst_dir: str = ""           # куда копия идёт на самом деле (для подписи)
    info_hash: str = ""
