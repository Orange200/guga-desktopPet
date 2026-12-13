"""Validate the frozen interpreter, Windows Qt plugins and real bundled clips."""
from pathlib import Path

from PIL import Image
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from .video_pet import (ICON_PATH, OFFWORK_PATH, OFFWORK_SLEEP_PATH,
                        discover_skins, load_single_poster)


def check_package() -> int:
    app = QApplication(["GogaPet"])
    if QIcon(ICON_PATH).isNull():
        return 2
    skins = {s["id"]: Path(s["dir"]) for s in discover_skins()}
    required = {"piggy", "bear", "mon_suit", "tue_shirt", "wed_plaid", "thu_knit", "fri_hoodie"}
    if not required.issubset(skins):
        return 3
    for sid in required:
        folder = skins[sid]
        posters, _ = load_single_poster(str(folder / "poster.webp"))
        if posters[0].isNull():
            return 4
        for action in ("idle", "mouse", "typing", "slam"):
            tag = "slam_repaired" if (sid, action) == ("bear", "slam") else action
            with Image.open(folder / (tag + ".webp")) as clip:
                if clip.n_frames < 2 or clip.size != (440, 440):
                    return 5
                clip.seek(clip.n_frames - 1)
                clip.load()
    for file in (OFFWORK_PATH, OFFWORK_SLEEP_PATH):
        with Image.open(file) as clip:
            clip.load()
    app.processEvents()
    return 0
