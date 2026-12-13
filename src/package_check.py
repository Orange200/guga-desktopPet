"""Validate the frozen interpreter, Windows Qt plugins and real bundled clips."""
from pathlib import Path

from PIL import Image
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QImage, QPainter
from PyQt6.QtWidgets import QApplication, QWidget

from .video_pet import (ICON_PATH, OFFWORK_PATH, OFFWORK_SLEEP_PATH,
                        VideoPetWidget, discover_skins, load_single_poster)


def _check_keycap() -> bool:
    """Exercise Qt painting with a synthetic label, without a tray or input detector."""
    class OverlayProbe(VideoPetWidget):
        def __init__(self):
            QWidget.__init__(self)
            self._bubbles = []
            self._theme_cycle = 0
            self.resize(300, 300)

    probe = OverlayProbe()
    probe._spawn_key_bubble("A", 0.5)
    for _ in range(8):
        probe._advance_key_bubbles(0.016)
    image = QImage(probe.size(), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        probe._draw_key_bubbles(painter)
    finally:
        painter.end()
    visible = sum(image.pixelColor(x, y).alpha() > 128
                  for x in range(100, 201) for y in range(170, 271))
    probe._advance_key_bubbles(1.0)
    return visible > 100 and not probe._bubbles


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
        actions = ["idle", "mouse", "typing", "slam"]
        if sid not in ("piggy", "bear"):
            actions.append("reach")
        for action in actions:
            tag = "slam_repaired" if (sid, action) == ("bear", "slam") else action
            with Image.open(folder / (tag + ".webp")) as clip:
                if clip.n_frames < 2 or clip.size != (440, 440):
                    return 5
                if action == "reach" and clip.n_frames != 8:
                    return 7
                clip.seek(clip.n_frames - 1)
                clip.load()
    for file in (OFFWORK_PATH, OFFWORK_SLEEP_PATH):
        with Image.open(file) as clip:
            clip.load()
    if not _check_keycap():
        return 6
    app.processEvents()
    return 0
