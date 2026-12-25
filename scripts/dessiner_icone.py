"""Dessine assets/icone.icns (à relancer seulement si le dessin change)."""
import pathlib
import subprocess
import tempfile

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QGuiApplication, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPolygonF)

app = QGuiApplication([])
image = QImage(1024, 1024, QImage.Format_ARGB32)
image.fill(Qt.transparent)
p = QPainter(image)
p.setRenderHint(QPainter.Antialiasing)

# Fond : carré arrondi aux marges habituelles des icônes macOS
background = QLinearGradient(100, 100, 924, 924)
background.setColorAt(0, QColor("#7b5cff"))
background.setColorAt(1, QColor("#ff5c8a"))
p.setPen(Qt.NoPen)
p.setBrush(QBrush(background))
p.drawRoundedRect(QRectF(100, 100, 824, 824), 185, 185)

# Deux flèches de synchronisation en cercle
circle = QRectF(212, 212, 600, 600)
pen = QPen(QColor("#f3ecff"), 46, Qt.SolidLine, Qt.RoundCap)
for start in (35, 215):
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawArc(circle, start * 16, 115 * 16)
    p.save()
    p.translate(512, 512)
    p.rotate(-(start + 115))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#f3ecff"))
    p.drawPolygon(QPolygonF([QPointF(243, 0), QPointF(357, 0), QPointF(300, -88)]))
    p.restore()

# Double croche
p.setPen(Qt.NoPen)
p.setBrush(QColor("white"))
for x, y in ((418, 634), (608, 588)):
    p.save()
    p.translate(x, y)
    p.rotate(-20)
    p.drawEllipse(QPointF(0, 0), 70, 53)
    p.restore()
for x, top, bottom in ((448, 390, 626), (638, 344, 580)):
    p.drawRect(QRectF(x, top, 36, bottom - top))
beam = QPainterPath(QPointF(448, 372))
for point in ((674, 318), (674, 406), (448, 460)):
    beam.lineTo(*point)
p.drawPath(beam)
p.end()

root = pathlib.Path(__file__).resolve().parent.parent / "assets"
image.save(str(root / "icone.png"))
with tempfile.TemporaryDirectory() as tmp:
    iconset = pathlib.Path(tmp) / "icone.iconset"
    iconset.mkdir()
    for side in (16, 32, 128, 256, 512):
        for scale, suffix in ((1, ""), (2, "@2x")):
            image.scaled(side * scale, side * scale, Qt.IgnoreAspectRatio,
                         Qt.SmoothTransformation).save(str(iconset / f"icon_{side}x{side}{suffix}.png"))
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(root / "icone.icns")], check=True)
