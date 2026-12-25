"""Arayüzün görsel yapı taşları: renkler, yazı tipi, cam kartlar, düğmeler, göstergeler.

Bu modül yalnızca görünümle ilgilidir; veri okumaz, model çağırmaz. Sayfalar (src/gui.py)
buradaki bileşenleri kullanır. Görsel dil: koyu zemin, yarı saydam "cam" kartlar ve yumuşak
geçişli animasyonlar. Her şey Qt ile çizilir; internet veya harici yazı tipi gerekmez.
"""
import html
import math
import re
from pathlib import Path

import numpy as np
from PySide6.QtCore import (
    QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRect, QRectF,
    QSequentialAnimationGroup, QSize, Qt, QTimer, QVariantAnimation, Signal,
)
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontDatabase, QImage, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QRadialGradient, QRegion, QSyntaxHighlighter, QTextCharFormat,
)
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QApplication, QDialog, QFrame, QGraphicsOpacityEffect,
    QHBoxLayout, QLabel, QLayout, QPushButton, QScrollArea, QSizePolicy, QSlider,
    QTableWidget, QVBoxLayout, QWidget,
)

from src.model import ETIKET_TR, VARSAYILAN_ESIK

# ---------------------------------------------------------------- renkler
ZEMIN_UST, ZEMIN_ALT, OYUK = "#090A0F", "#0D1117", "#0B0D13"
ACIK = "#F4F5F9"


def _karisim(on, arka, oran):
    """Ön rengi, arka plan üzerinde verilen opaklıkla gösterilmiş gibi tek bir renge çevirir."""
    a, b = int(on[1:], 16), int(arka[1:], 16)
    kanallar = [round(((a >> k) & 255) * oran + ((b >> k) & 255) * (1 - oran)) for k in (16, 8, 0)]
    return "#" + "".join(f"{c:02X}" for c in kanallar)


# Yazı kontrastı üç kademe: başlıklar %100, açıklamalar %60, yardımcı etiketler %40
METIN = "#F2F3F7"
SOLUK = _karisim(METIN, ZEMIN_ALT, 0.60)
SILIK = _karisim(METIN, ZEMIN_ALT, 0.40)
INDIGO, MOR, ZUMRUT, ALTIN, GUL = "#6E7BFF", "#9A6BFF", "#3FCF8E", "#E3C27A", "#F0768B"
RENKLER = {            # her etiket türünün vurgu rengi
    "BRAND": "#E3C27A", "MODEL": "#8EA2FF", "CATEGORY": "#5FD0A3", "COLOR": "#F29BB4",
    "SIZE_VARIANT": "#B79CF5", "GENDER_TARGET": "#7CC7E8", "MATERIAL": "#D99A7B",
    "SPECIFICATION": "#AEB9C7",
}
STIL = """
QLabel { background: transparent; }
QDialog { background: #10121A; }
QToolTip { background: #171A24; color: @METIN; border: 1px solid rgba(255,255,255,40);
           padding: 6px 8px; }
QLineEdit, QPlainTextEdit, QComboBox {
    background: @OYUK; color: @METIN; border: 1px solid rgba(255,255,255,24);
    border-radius: 10px; padding: 8px 10px; selection-background-color: rgba(110,123,255,120); }
QLineEdit:focus, QComboBox:focus { border: 1px solid rgba(110,123,255,180); }
QLineEdit#anaGiris { background: transparent; border: none; padding: 6px 2px; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox QAbstractItemView { background: #12141C; color: @METIN; outline: none;
    border: 1px solid rgba(255,255,255,36); selection-background-color: rgba(110,123,255,90); }
QFrame#oyuk { background: @OYUK; border: 1px solid rgba(255,255,255,18); border-radius: 12px; }
QPushButton#hap { background: rgba(255,255,255,10); color: @SOLUK; padding: 5px 12px;
                  border: 1px solid rgba(255,255,255,22); border-radius: 13px; }
QPushButton#hap:hover { background: rgba(110,123,255,34); color: @METIN;
                        border: 1px solid rgba(110,123,255,150); }
QPushButton#hap:pressed { background: rgba(110,123,255,60); }
QTableView { background: @OYUK; color: @METIN; border: 1px solid rgba(255,255,255,18);
             border-radius: 12px; gridline-color: rgba(255,255,255,12); outline: none;
             selection-background-color: rgba(110,123,255,70); selection-color: @ACIK; }
QTableView::item { padding: 0 8px; }
QHeaderView { background: transparent; }
QHeaderView::section { background: #10131B; color: @SOLUK; border: none; padding: 8px 6px;
                       border-bottom: 1px solid rgba(255,255,255,18); }
QTableCornerButton::section { background: #10131B; border: none; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle { background: rgba(255,255,255,42); border-radius: 3px; }
QScrollBar::handle:hover { background: rgba(255,255,255,80); }
QScrollBar::handle:vertical { min-height: 28px; }
QScrollBar::handle:horizontal { min-width: 28px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QSlider::groove:horizontal { height: 4px; background: rgba(255,255,255,30); border-radius: 2px; }
QSlider::sub-page:horizontal { border-radius: 2px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 @INDIGO, stop:1 @MOR); }
QSlider::handle:horizontal { background: @ACIK; width: 14px; margin: -6px 0; border-radius: 7px;
                             border: 1px solid rgba(110,123,255,200); }
"""
for _ad, _deger in (("@METIN", METIN), ("@SOLUK", SOLUK), ("@OYUK", OYUK), ("@ACIK", ACIK),
                    ("@INDIGO", INDIGO), ("@MOR", MOR)):
    STIL = STIL.replace(_ad, _deger)


# ---------------------------------------------------------------- küçük yardımcılar
def renk(kod, alfa=1.0):
    """Onaltılık renk kodunu, verilen saydamlıkla QColor'a çevirir."""
    c = QColor(kod)
    c.setAlphaF(alfa)
    return c


def qrgba(kod, alfa):
    """Stil sayfalarında kullanmak için 'rgba(r,g,b,a)' metni üretir (a: 0-255)."""
    c = QColor(kod)
    return f"rgba({c.red()},{c.green()},{c.blue()},{max(2, round(alfa * 255))})"


def buyut(metin):
    """Türkçeye uygun büyük harf (i -> İ, ı -> I)."""
    return metin.replace("i", "İ").replace("ı", "I").upper()


def tr(sayi, hane=3):
    """Sayıyı Türkçe ondalık ayracıyla (virgül) yazar."""
    return f"{sayi:.{hane}f}".replace(".", ",")


_aile = []


def yazi(px=14, agirlik=400, aralik=0.0):
    """Sistemde bulunan en uygun modern yazı tipiyle QFont üretir."""
    if not _aile:
        mevcut = set(QFontDatabase.families())
        adaylar = ("Inter", "Geist", "SF Pro Display", "Segoe UI Variable Text", "Segoe UI")
        _aile.append(next((a for a in adaylar if a in mevcut), QApplication.font().family()))
    f = QFont(_aile[0])
    f.setPixelSize(px)
    f.setWeight(QFont.Weight(agirlik))
    if aralik:
        f.setLetterSpacing(QFont.AbsoluteSpacing, aralik)
    return f


def etiket(metin="", px=14, renk_kodu=METIN, agirlik=400, aralik=0.0, sar=False, duz=False):
    lbl = QLabel(metin)
    lbl.setFont(yazi(px, agirlik, aralik))
    lbl.setStyleSheet(f"color:{renk_kodu};")
    lbl.setWordWrap(sar)
    if duz:                                   # kullanıcı metni HTML olarak yorumlanmasın
        lbl.setTextFormat(Qt.PlainText)
    return lbl


def ust_baslik(metin, renk_kodu=SILIK):
    """Kart başlıkları: küçük, büyük harfli, geniş harf aralıklı."""
    return etiket(buyut(metin), 11, renk_kodu, 600, 1.2)


def rozet(metin, nokta=None):
    """Küçük hap biçimli bilgi etiketi; isteğe bağlı renkli durum noktasıyla."""
    on = f'<span style="color:{nokta};">●</span>&nbsp;&nbsp;' if nokta else ""
    lbl = etiket(on + html.escape(buyut(metin)), 10, SOLUK, 600, 0.9)
    lbl.setStyleSheet(f"color:{SOLUK}; background:{qrgba(ACIK, .05)}; border-radius:11px;"
                      f"border:1px solid {qrgba(ACIK, .11)}; padding:4px 10px;")
    return lbl


def yay():
    """Hızlı başlayıp yumuşakça duran geçiş eğrisi: cubic-bezier(0.16, 1, 0.3, 1)."""
    egri = QEasingCurve(QEasingCurve.BezierSpline)
    egri.addCubicBezierSegment(QPointF(0.16, 1.0), QPointF(0.3, 1.0), QPointF(1.0, 1.0))
    return egri


GECIS = 300        # üzerine gelme ve odak geçişlerinin süresi (ms)


def animasyon(sahip, sure, alici, egri=None):
    """Bir sayıyı yumuşakça değiştiren animasyon; her adımda alici(deger) çağrılır."""
    a = QVariantAnimation(sahip)
    a.setDuration(sure)
    a.setEasingCurve(egri if egri is not None else yay())
    a.valueChanged.connect(alici)
    return a


def oynat(a, baslangic, bitis):
    a.stop()
    a.setStartValue(float(baslangic))
    a.setEndValue(float(bitis))
    a.start()


def belirt(w, gecikme=0, sure=300):
    """Bileşeni kısa bir gecikmeyle saydamdan görünür hâle getirir (sıralı giriş efekti)."""
    efekt = QGraphicsOpacityEffect(w)
    efekt.setOpacity(0.0)
    w.setGraphicsEffect(efekt)
    grup = QSequentialAnimationGroup(w)        # bileşen silinirse animasyon da silinir
    grup.addPause(gecikme)
    a = QPropertyAnimation(efekt, b"opacity")
    a.setDuration(sure)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(yay())
    grup.addAnimation(a)
    grup.finished.connect(lambda: w.setGraphicsEffect(None))
    grup.start()


def koyu_grafik(dosya):
    """Açık zeminli matplotlib grafiğini koyu temaya uyarlar.

    Her pikselin açıklığı ters çevrilir, renk tonu korunur (beyaz zemin -> saydam,
    siyah yazı -> açık renk, mavi/turuncu çubuklar kendi renginde kalır).
    """
    img = QImage(str(dosya)).convertToFormat(QImage.Format_RGBA8888)
    if img.isNull():
        return None
    w, h = img.width(), img.height()
    ham = np.frombuffer(img.constBits(), np.uint8).reshape(h, img.bytesPerLine() // 4, 4)
    rgb = ham[:, :w, :3].astype(np.int32)
    rgb = rgb + (255 - rgb.max(axis=2) - rgb.min(axis=2))[..., None]     # açıklığı ters çevir
    alfa = rgb.max(axis=2)                                               # koyu zemin saydam
    cikti = np.zeros((h, w, 4), np.uint8)
    cikti[..., :3] = np.clip(rgb * 255 // np.maximum(alfa, 1)[..., None], 0, 255)
    cikti[..., 3] = alfa
    veri = cikti.tobytes()
    return QPixmap.fromImage(QImage(veri, w, h, w * 4, QImage.Format_RGBA8888).copy())


# ---------------------------------------------------------------- temel bileşenler
class Zemin(QWidget):
    """Pencerenin arka planı: koyu geçiş ve üzerinde yumuşak, bulanık renk lekeleri.

    Her sekmenin kendi ışık düzeni vardır; sekme değişince lekeler yeni yerlerine
    süzülür. Işıklar yalnızca hareket sırasında yeniden çizilir, durunca saklanan
    resim kullanılır; böylece işlemci boşuna yorulmaz.
    """
    # (x, y, yarıçap, renk, opaklık) — konumlar pencere boyutuna oranla
    SAHNELER = [
        ((0.08, 0.00, 0.62, INDIGO, 0.22), (0.98, 0.06, 0.44, ALTIN, 0.07),
         (0.80, 1.05, 0.60, ZUMRUT, 0.10)),
        ((0.30, -0.05, 0.58, INDIGO, 0.20), (1.02, 0.40, 0.46, MOR, 0.10),
         (0.10, 1.05, 0.55, ZUMRUT, 0.09)),
        ((0.95, -0.02, 0.60, INDIGO, 0.21), (0.05, 0.45, 0.45, ALTIN, 0.07),
         (0.55, 1.08, 0.60, MOR, 0.11)),
        ((0.02, 0.20, 0.60, MOR, 0.17), (0.90, 0.02, 0.48, INDIGO, 0.16),
         (0.75, 1.05, 0.55, ALTIN, 0.07)),
    ]

    def __init__(self):
        super().__init__()
        self._resim = None
        self._baslangic = self._hedef = self.SAHNELER[0]
        self._t = 1.0
        self._anim = animasyon(self, 1400, self._ilerle)

    def sahne(self, i):
        """Işıkları i. sekmenin düzenine doğru kaydırır."""
        self._baslangic = self._simdiki()
        self._hedef = self.SAHNELER[i % len(self.SAHNELER)]
        oynat(self._anim, 0.0, 1.0)

    def _ilerle(self, v):
        self._t = v
        self._ciz()
        self.update()

    def _simdiki(self):
        t = self._t
        return tuple(
            (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t,
             b[3] if t > 0.5 else a[3], a[4] + (b[4] - a[4]) * t)
            for a, b in zip(self._baslangic, self._hedef))

    def _ciz(self):
        if self.width() <= 0 or self.height() <= 0:
            return
        oran = self.devicePixelRatioF()
        self._resim = QPixmap(self.size() * oran)
        self._resim.setDevicePixelRatio(oran)
        p = QPainter(self._resim)
        w, h = self.width(), self.height()
        alan = QRectF(0, 0, w, h)
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor(ZEMIN_UST))
        g.setColorAt(1, QColor(ZEMIN_ALT))
        p.fillRect(alan, g)
        for x, y, r, kod, alfa in self._simdiki():
            isik = QRadialGradient(QPointF(w * x, h * y), max(w, h) * r)
            isik.setColorAt(0, renk(kod, alfa))
            isik.setColorAt(0.55, renk(kod, alfa * 0.35))
            isik.setColorAt(1, renk(kod, 0))
            p.fillRect(alan, isik)
        p.end()

    def resizeEvent(self, olay):
        super().resizeEvent(olay)
        self._ciz()

    def paintEvent(self, _):
        if self._resim is not None:
            QPainter(self).drawPixmap(0, 0, self._resim)


class CamKart(QFrame):
    """Yarı saydam 'cam' kart: ince kenarlık, üstten vuran ışık çizgisi, üzerine gelince parlama."""

    def __init__(self, vurgu=INDIGO, yaricap=18, bosluk=18):
        super().__init__()
        self.vurgu, self.yaricap, self._h, self._odak = vurgu, yaricap, 0.0, False
        self._anim = animasyon(self, GECIS, self._ayarla)
        self.yer = QVBoxLayout(self)
        self.yer.setContentsMargins(bosluk, bosluk - 2, bosluk, bosluk)
        self.yer.setSpacing(10)

    def _ayarla(self, v):
        self._h = v
        self.update()

    def odakla(self, acik):
        """Kartı (ör. içindeki giriş kutusu seçiliyken) parlak durumda tutar."""
        self._odak = acik
        oynat(self._anim, self._h, 1.0 if acik or self.underMouse() else 0.0)

    def enterEvent(self, olay):
        oynat(self._anim, self._h, 1.0)
        super().enterEvent(olay)

    def leaveEvent(self, olay):
        if not self._odak:
            oynat(self._anim, self._h, 0.0)
        super().leaveEvent(olay)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r, h = self.yaricap, self._h
        yol = QPainterPath()
        yol.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        dolgu = QLinearGradient(0, 0, 0, self.height())
        dolgu.setColorAt(0, renk(ACIK, 0.055 + 0.02 * h))
        dolgu.setColorAt(1, renk(ACIK, 0.025 + 0.01 * h))
        p.fillPath(yol, dolgu)
        p.setPen(QPen(renk(ACIK, 0.085), 1))
        p.drawPath(yol)
        if h > 0.01:                                     # üzerine gelince renkli kenar ışığı
            p.setPen(QPen(renk(self.vurgu, 0.42 * h), 1))
            p.drawPath(yol)
        # Üstten vuran stüdyo ışığı: kenar boyunca ince, ortada en parlak bir çizgi
        isik = QLinearGradient(r * 0.6, 0, self.width() - r * 0.6, 0)
        isik.setColorAt(0, renk(ACIK, 0))
        isik.setColorAt(0.5, renk(ACIK, 0.15 + 0.17 * h))
        isik.setColorAt(1, renk(ACIK, 0))
        p.setPen(QPen(QBrush(isik), 1))
        p.drawLine(QPointF(r * 0.6, 1), QPointF(self.width() - r * 0.6, 1))
        hale = QLinearGradient(0, 0, 0, 26)                 # ışığın kartın içine hafif yayılması
        hale.setColorAt(0, renk(ACIK, 0.035 + 0.02 * h))
        hale.setColorAt(1, renk(ACIK, 0))
        ust = QPainterPath()
        ust.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), r, r)
        p.fillPath(ust.intersected(self._ust_bant()), hale)

    def _ust_bant(self):
        bant = QPainterPath()
        bant.addRect(QRectF(0, 0, self.width(), 26))
        return bant


class Buton(QPushButton):
    """Üzerine gelince parlayan, basılınca hafifçe küçülen düğme."""

    def __init__(self, metin, tur="ikincil", yukseklik=40):
        super().__init__(metin)
        self.tur, self._h, self._b, self._yuk = tur, 0.0, 0.0, yukseklik
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(yazi(13, 600))
        self.setFixedHeight(yukseklik)
        self._ah = animasyon(self, GECIS, self._hover)
        self._ab = animasyon(self, 160, self._bas)

    def _hover(self, v):
        self._h = v
        self.update()

    def _bas(self, v):
        self._b = v
        self.update()

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 36, self._yuk)

    def enterEvent(self, olay):
        oynat(self._ah, self._h, 1.0)
        super().enterEvent(olay)

    def leaveEvent(self, olay):
        oynat(self._ah, self._h, 0.0)
        super().leaveEvent(olay)

    def mousePressEvent(self, olay):
        oynat(self._ab, self._b, 1.0)
        super().mousePressEvent(olay)

    def mouseReleaseEvent(self, olay):
        oynat(self._ab, self._b, 0.0)
        super().mouseReleaseEvent(olay)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        merkez = QPointF(self.width() / 2, self.height() / 2)
        olcek = 1 - 0.02 * self._b                       # basılınca %2 küçül (scale 0.98)
        p.translate(merkez)
        p.scale(olcek, olcek)
        p.translate(-merkez)
        alan = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        etkin, h = self.isEnabled(), self._h if self.isEnabled() else 0.0
        if self.tur == "birincil":
            p.setOpacity(1.0 if etkin else 0.35)
            g = QLinearGradient(alan.topLeft(), alan.bottomRight())
            g.setColorAt(0, QColor(INDIGO).lighter(100 + int(14 * h)))
            g.setColorAt(1, QColor(MOR).lighter(100 + int(14 * h)))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawRoundedRect(alan, 11, 11)
            p.setPen(QPen(renk(ACIK, 0.35 - 0.15 * self._b), 1))    # üst kenar parlaması
            p.drawLine(QPointF(12, 1.5), QPointF(self.width() - 12, 1.5))
            if h > 0.01:                                 # üzerine gelince dışa doğru hafif ışıma
                p.setPen(QPen(renk(INDIGO, 0.30 * h), 3))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(alan.adjusted(-1, -1, 1, 1), 12, 12)
            p.setPen(QColor(ACIK))
        else:
            p.setPen(QPen(renk(ACIK, 0.11 + 0.14 * h), 1))
            p.setBrush(renk(ACIK, 0.045 + 0.055 * h))
            p.drawRoundedRect(alan, 11, 11)
            p.setPen(QColor(METIN if etkin else SILIK))
        p.setFont(self.font())
        p.drawText(alan, Qt.AlignCenter, self.text())


class Anahtar(QAbstractButton):
    """Aç/kapa anahtarı; topuzu yay hissiyle kayar."""

    def __init__(self, metin):
        super().__init__()
        self.setText(metin)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(yazi(13))
        self._k = 0.0
        egri = QEasingCurve(QEasingCurve.OutBack)
        egri.setOvershoot(1.6)
        self._a = animasyon(self, 280, self._kay, egri)
        self.toggled.connect(lambda acik: oynat(self._a, self._k, 1.0 if acik else 0.0))

    def _kay(self, v):
        self._k = v
        self.update()

    def sizeHint(self):
        return QSize(52 + self.fontMetrics().horizontalAdvance(self.text()), 26)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        k = min(max(self._k, 0.0), 1.0)
        ray = QRectF(1, 3, 38, 20)
        p.setPen(QPen(renk(ACIK, 0.14), 1))
        p.setBrush(renk(ACIK, 0.08))
        p.drawRoundedRect(ray, 10, 10)
        if k > 0:
            p.setPen(Qt.NoPen)
            p.setBrush(renk(INDIGO, k))
            p.drawRoundedRect(ray, 10, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ACIK))
        p.drawEllipse(QPointF(11 + 18 * self._k, 13), 7, 7)
        p.setPen(QColor(METIN if self.isChecked() else SOLUK))
        p.setFont(self.font())
        p.drawText(QRectF(48, 0, self.width() - 48, self.height()),
                   Qt.AlignLeft | Qt.AlignVCenter, self.text())


class Sekmeler(QWidget):
    """Bölmeli seçici (sekme çubuğu): seçili öğenin altındaki 'hap' yeni öğeye kayar."""
    degisti = Signal(int)

    def __init__(self, adlar, px=13, yukseklik=40):
        super().__init__()
        self.secili = 0
        self.setFixedHeight(yukseklik)
        self.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.hap = QFrame(self)
        self.hap.setStyleSheet(f"background:{qrgba(ACIK, .10)}; border:1px solid "
                               f"{qrgba(ACIK, .14)}; border-radius:{(yukseklik - 8) // 2}px;")
        yer = QHBoxLayout(self)
        yer.setContentsMargins(4, 4, 4, 4)
        yer.setSpacing(2)
        self.dugmeler = []
        for i, ad in enumerate(adlar):
            d = QPushButton(ad)
            d.setCursor(Qt.PointingHandCursor)
            d.setFocusPolicy(Qt.NoFocus)
            d.setFont(yazi(px, 600))
            d.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
            d.clicked.connect(lambda _=False, i=i: self.sec(i))
            yer.addWidget(d)
            self.dugmeler.append(d)
        self.anim = QPropertyAnimation(self.hap, b"geometry", self)
        self.anim.setDuration(360)
        egri = QEasingCurve(QEasingCurve.OutBack)       # hafif taşıp geri gelen yay hareketi
        egri.setOvershoot(1.1)
        self.anim.setEasingCurve(egri)
        self._boya()

    def _boya(self):
        for i, d in enumerate(self.dugmeler):
            c = METIN if i == self.secili else SOLUK
            d.setStyleSheet(f"QPushButton{{background:transparent; border:none; color:{c};"
                            f"padding:0 16px;}} QPushButton:hover{{color:{METIN};}}")

    def sec(self, i):
        if i == self.secili:
            return
        self.secili = i
        self._boya()
        self.anim.stop()
        self.anim.setStartValue(self.hap.geometry())
        self.anim.setEndValue(self._hedef(i))
        self.anim.start()
        self.degisti.emit(i)

    def _hedef(self, i):
        """i. düğmenin arkasında hapın duracağı alan."""
        g = self.dugmeler[i].geometry()
        return QRect(g.x(), 4, g.width(), self.height() - 8)

    def _yerlestir(self):
        self.anim.stop()
        self.hap.setGeometry(self._hedef(self.secili))
        self.hap.lower()

    def resizeEvent(self, olay):
        super().resizeEvent(olay)
        self._yerlestir()

    def showEvent(self, olay):
        super().showEvent(olay)
        QTimer.singleShot(0, self._yerlestir)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.height() / 2
        p.setPen(QPen(renk(ACIK, 0.08), 1))
        p.setBrush(renk(ACIK, 0.035))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), r, r)


class Simge(QWidget):
    """Çizgiyle çizilen küçük simgeler: 'logo', 'ara' (büyüteç), 'yukle' (yukarı ok)."""

    def __init__(self, tur, boyut=20, renk_kodu=SOLUK):
        super().__init__()
        self.tur, self.renk_kodu = tur, renk_kodu
        self.setFixedSize(boyut, boyut)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        b = self.width()
        if self.tur == "logo":
            g = QLinearGradient(0, 0, b, b)
            g.setColorAt(0, QColor(INDIGO))
            g.setColorAt(1, QColor(MOR))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawRoundedRect(QRectF(0, 0, b, b), b * 0.3, b * 0.3)
            for i, (gen, alfa) in enumerate(((0.52, 1.0), (0.34, 0.75), (0.44, 0.5))):
                p.setBrush(renk(ACIK, alfa))        # etiketlenmiş kelimeleri simgeleyen çubuklar
                p.drawRoundedRect(QRectF(b * 0.24, b * (0.27 + i * 0.18), b * gen, b * 0.1),
                                  b * 0.05, b * 0.05)
            return
        p.setPen(QPen(QColor(self.renk_kodu), max(1.6, b / 13), Qt.SolidLine, Qt.RoundCap,
                      Qt.RoundJoin))
        if self.tur == "ara":
            p.drawEllipse(QRectF(b * 0.14, b * 0.14, b * 0.50, b * 0.50))
            p.drawLine(QPointF(b * 0.60, b * 0.60), QPointF(b * 0.86, b * 0.86))
        elif self.tur == "tablo":
            p.drawRoundedRect(QRectF(b * 0.14, b * 0.18, b * 0.72, b * 0.64), b * 0.1, b * 0.1)
            p.drawLine(QPointF(b * 0.14, b * 0.40), QPointF(b * 0.86, b * 0.40))
            p.drawLine(QPointF(b * 0.14, b * 0.61), QPointF(b * 0.86, b * 0.61))
            p.drawLine(QPointF(b * 0.40, b * 0.40), QPointF(b * 0.40, b * 0.82))
        elif self.tur == "onay":
            p.drawPolyline([QPointF(b * 0.24, b * 0.52), QPointF(b * 0.42, b * 0.70),
                            QPointF(b * 0.78, b * 0.32)])
        elif self.tur == "uyari":
            p.drawLine(QPointF(b * 0.5, b * 0.22), QPointF(b * 0.5, b * 0.58))
            p.drawPoint(QPointF(b * 0.5, b * 0.78))
        elif self.tur == "hata":
            p.drawLine(QPointF(b * 0.30, b * 0.30), QPointF(b * 0.70, b * 0.70))
            p.drawLine(QPointF(b * 0.70, b * 0.30), QPointF(b * 0.30, b * 0.70))
        else:
            p.drawLine(QPointF(b * 0.5, b * 0.64), QPointF(b * 0.5, b * 0.14))
            p.drawPolyline([QPointF(b * 0.30, b * 0.34), QPointF(b * 0.5, b * 0.14),
                            QPointF(b * 0.70, b * 0.34)])
            p.drawPolyline([QPointF(b * 0.14, b * 0.62), QPointF(b * 0.14, b * 0.86),
                            QPointF(b * 0.86, b * 0.86), QPointF(b * 0.86, b * 0.62)])


class FlowLayout(QLayout):
    """Öğeleri soldan sağa dizen, sığmayınca alt satıra geçen yerleşim."""

    def __init__(self, parent=None, bosluk=8):
        super().__init__(parent)
        self._ogeler, self._bosluk = [], bosluk
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, oge):
        self._ogeler.append(oge)

    def count(self):
        return len(self._ogeler)

    def itemAt(self, i):
        return self._ogeler[i] if 0 <= i < len(self._ogeler) else None

    def takeAt(self, i):
        return self._ogeler.pop(i) if 0 <= i < len(self._ogeler) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, genislik):
        return self._yerlestir(QRect(0, 0, genislik, 0), True)

    def setGeometry(self, alan):
        super().setGeometry(alan)
        self._yerlestir(alan, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        boyut = QSize()
        for oge in self._ogeler:
            boyut = boyut.expandedTo(oge.minimumSize())
        return boyut

    def _yerlestir(self, alan, yalnizca_olc):
        x, y, satir_yuk = alan.x(), alan.y(), 0
        for oge in self._ogeler:
            b = oge.sizeHint()
            if x + b.width() > alan.right() + 1 and satir_yuk > 0:
                x, y, satir_yuk = alan.x(), y + satir_yuk + self._bosluk, 0
            if not yalnizca_olc:
                oge.setGeometry(QRect(QPoint(x, y), b))
            x += b.width() + self._bosluk
            satir_yuk = max(satir_yuk, b.height())
        return y + satir_yuk - alan.y()


class AkisKutusu(QWidget):
    """FlowLayout kullanan, içeriğine göre yüksekliği artan kap."""

    def __init__(self, bosluk=8, en_az_yukseklik=0):
        super().__init__()
        self.akis = FlowLayout(self, bosluk)
        sp = QSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        self.setMinimumHeight(en_az_yukseklik)

    def ekle(self, w):
        self.akis.addWidget(w)
        return w

    def temizle(self):
        while self.akis.count():
            w = self.akis.takeAt(0).widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()


class VarlikSeridi(AkisKutusu):
    """Metni, varlıkları renkli kutucuklar hâlinde göstererek dizer."""

    def __init__(self, bos_mesaj=""):
        super().__init__(8, 58)
        self.bos_mesaj = bos_mesaj
        self.temizle()

    def temizle(self):
        super().temizle()
        if self.bos_mesaj:                               # boş durum: simge + iki satır yazı
            bos = QWidget()
            bos.setFixedHeight(58)
            yer = QHBoxLayout(bos)
            yer.setContentsMargins(0, 0, 0, 0)
            yer.setSpacing(12)
            yer.addWidget(Halka("ara", INDIGO, 40))
            yazilar = QVBoxLayout()
            yazilar.setSpacing(1)
            yazilar.addStretch()
            yazilar.addWidget(etiket("Henüz analiz yok", 14, METIN, 600))
            yazilar.addWidget(etiket(self.bos_mesaj, 12, SOLUK))
            yazilar.addStretch()
            yer.addLayout(yazilar)
            self.ekle(bos)

    def yukleniyor(self):
        """Sonuç gelene kadar kutucuk biçiminde parıldayan yer tutucular gösterir."""
        AkisKutusu.temizle(self)
        for genislik in (96, 132, 84, 112, 150, 104):
            self.ekle(Iskelet.kutu(genislik, 58, 13))
        self.akis.invalidate()
        self.updateGeometry()

    def goster(self, metin, varliklar):
        AkisKutusu.temizle(self)
        konum, sira = 0, 0
        for v in sorted(varliklar, key=lambda x: x["start"]):
            sira += self._duz(metin[konum:v["start"]], sira)
            belirt(self.ekle(self._kutucuk(v)), 55 * sira)
            sira += 1
            konum = v["end"]
        self._duz(metin[konum:], sira)
        self.akis.invalidate()
        self.updateGeometry()

    def _duz(self, parca, sira):
        """Hiçbir varlığa atanmamış kelimeleri soluk yazıyla gösterir."""
        if not parca.strip():
            return 0
        lbl = self.ekle(etiket(parca.strip(), 16, SILIK, 500, duz=True))
        lbl.setFixedHeight(58)
        lbl.setToolTip("Bu kelime hiçbir varlığa atanmadı.")
        belirt(lbl, 55 * sira)
        return 1

    def _kutucuk(self, v):
        c = RENKLER[v["label"]]
        kutu = QFrame()
        kutu.setFixedHeight(58)
        kutu.setStyleSheet(f"QFrame{{background:{qrgba(c, .12)}; border:1px solid "
                           f"{qrgba(c, .36)}; border-radius:13px;}}"
                           "QLabel{background:transparent; border:none;}")
        yer = QVBoxLayout(kutu)
        yer.setContentsMargins(13, 8, 13, 8)
        yer.setSpacing(1)
        yer.addWidget(etiket(v["text"], 16, METIN, 600, -0.2, duz=True))
        guven = "" if v["confidence"] is None else f"  ·  %{v['confidence'] * 100:.0f}"
        yer.addWidget(etiket(buyut(ETIKET_TR[v["label"]]) + guven, 10, c, 600, 0.9))
        kutu.setToolTip(f"{ETIKET_TR[v['label']]} · konum {v['start']}–{v['end']}")
        return kutu


class GuvenGostergesi(QWidget):
    """Başlığın güven puanını, dolarak ilerleyen bir halka ile gösterir."""

    def __init__(self, boyut=144):
        super().__init__()
        self.setFixedSize(boyut, boyut)
        self.deger, self.esik, self._g = None, VARSAYILAN_ESIK, 0.0
        self._anim = animasyon(self, 800, self._ilerle)

    def _ilerle(self, v):
        self._g = v
        self.update()

    def ayarla(self, deger, esik):
        self.esik = esik
        if deger is None:
            self._anim.stop()
            self.deger, self._g = None, 0.0
        elif deger != self.deger:
            onceki = self._g if self.deger is not None else 0.0
            self.deger = deger
            oynat(self._anim, onceki, deger)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        b, k = self.width(), 11
        alan = QRectF(k + 5, k + 5, b - 2 * k - 10, b - 2 * k - 10)
        p.setPen(QPen(renk(ACIK, 0.08), k, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(alan, 225 * 16, -270 * 16)
        if self.deger is not None:
            c = ZUMRUT if self.deger >= self.esik else ALTIN
            aci = int(-270 * 16 * max(self._g, 0.012))
            p.setPen(QPen(renk(c, 0.15), k + 10, Qt.SolidLine, Qt.RoundCap))      # dış ışıma
            p.drawArc(alan, 225 * 16, aci)
            g = QLinearGradient(0, b, b, 0)
            g.setColorAt(0, QColor(c).darker(130))
            g.setColorAt(1, QColor(c).lighter(125))
            p.setPen(QPen(QBrush(g), k, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(alan, 225 * 16, aci)
        t = math.radians(225 - 270 * self.esik)                                   # eşik çentiği
        m, r = alan.center(), alan.width() / 2
        p.setPen(QPen(renk(ACIK, 0.6), 2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(m.x() + (r - 9) * math.cos(t), m.y() - (r - 9) * math.sin(t)),
                   QPointF(m.x() + (r + 9) * math.cos(t), m.y() - (r + 9) * math.sin(t)))
        p.setPen(QColor(METIN))
        p.setFont(yazi(34, 600, -1.4))
        p.drawText(QRectF(0, b * 0.29, b, 46), Qt.AlignCenter,
                   "—" if self.deger is None else f"%{self._g * 100:.0f}")
        p.setPen(QColor(SILIK))
        p.setFont(yazi(10, 600, 1.6))
        p.drawText(QRectF(0, b * 0.29 + 46, b, 16), Qt.AlignCenter, "GÜVEN")


class GuvenCubugu(QWidget):
    """Tablo hücresinde ince güven çubuğu ve yüzde değeri."""

    def __init__(self, deger, esik):
        super().__init__()
        self.deger, self.esik = deger, esik

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = ZUMRUT if self.deger >= self.esik else ALTIN
        gen, y = self.width() - 64, self.height() / 2 - 2.5
        p.setPen(Qt.NoPen)
        p.setBrush(renk(ACIK, 0.08))
        p.drawRoundedRect(QRectF(10, y, gen, 5), 2.5, 2.5)
        p.setBrush(QColor(c))
        p.drawRoundedRect(QRectF(10, y, max(gen * self.deger, 4), 5), 2.5, 2.5)
        p.setPen(QColor(c))
        p.setFont(yazi(12, 600))
        p.drawText(QRectF(self.width() - 50, 0, 42, self.height()),
                   Qt.AlignRight | Qt.AlignVCenter, f"%{self.deger * 100:.0f}")


class IlerlemeCizgisi(QWidget):
    """Toplu işlem için ince, yumuşak ilerleyen çizgi."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(4)
        self._o = 0.0
        self._a = animasyon(self, 280, self._ilerle)

    def _ilerle(self, v):
        self._o = v
        self.update()

    def ayarla(self, oran):
        oynat(self._a, self._o, oran)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(renk(ACIK, 0.07))
        p.drawRoundedRect(QRectF(self.rect()), 2, 2)
        if self._o > 0:
            g = QLinearGradient(0, 0, self.width(), 0)
            g.setColorAt(0, QColor(INDIGO))
            g.setColorAt(1, QColor(ZUMRUT))
            p.setBrush(g)
            p.drawRoundedRect(QRectF(0, 0, self.width() * self._o, 4), 2, 2)


class EsikSecici(QWidget):
    """Güven eşiği için kaydırıcı (0,50 – 0,95)."""
    degisti = Signal(float)

    def __init__(self, deger):
        super().__init__()
        yer = QHBoxLayout(self)
        yer.setContentsMargins(0, 0, 0, 0)
        yer.setSpacing(10)
        yer.addWidget(ust_baslik("Eşik"))
        self.kaydirici = QSlider(Qt.Horizontal)
        self.kaydirici.setRange(10, 19)          # 0,05'lik adımlar: 10 -> 0,50 ... 19 -> 0,95
        self.kaydirici.setMinimumWidth(110)
        self.kaydirici.setValue(round(deger * 20))
        self.kaydirici.setCursor(Qt.PointingHandCursor)
        self.gosterge = etiket("", 13, METIN, 600)
        self.gosterge.setFixedWidth(34)
        yer.addWidget(self.kaydirici, 1)
        yer.addWidget(self.gosterge)
        self.kaydirici.valueChanged.connect(self._guncelle)
        self._guncelle()
        self.setToolTip("Güveni bu değerin altında kalan başlıklar için “Manuel kontrol "
                        "önerilir” uyarısı verilir.")

    def deger(self):
        return self.kaydirici.value() / 20

    def _guncelle(self):
        self.gosterge.setText(tr(self.deger(), 2))
        self.degisti.emit(self.deger())


class OzetKarti(CamKart):
    """Başlık + büyük sayı + küçük açıklama; sayı sıfırdan hedefe doğru sayarak gelir."""

    def __init__(self, baslik, vurgu=INDIGO, buyukluk=30, sayi_rengi=METIN):
        super().__init__(vurgu, 16, 16)
        self.yer.setSpacing(3)
        self.yer.addWidget(ust_baslik(baslik))
        self.deger = etiket("—", buyukluk, sayi_rengi, 600, -0.8)
        self.alt = etiket("", 12, SOLUK)
        self.yer.addWidget(self.deger)
        self.yer.addWidget(self.alt)
        self.yer.addStretch()
        self._bicim = str
        self._say = animasyon(self, 900, lambda v: self.deger.setText(self._bicim(v)))

    def yaz(self, metin, alt=None):
        self._say.stop()
        self.deger.setText(metin)
        if alt is not None:
            self.alt.setText(alt)

    def yukleniyor(self, acik):
        """Sayı hesaplanırken yerine parıldayan çubuklar gösterir."""
        if not hasattr(self, "_iskelet"):
            self._iskelet = Iskelet.cubuklar([(0.0, 6, 0.42, 26), (0.0, 42, 0.62, 10)], 56)
            self.yer.insertWidget(1, self._iskelet)
        self._iskelet.setVisible(acik)
        self.deger.setVisible(not acik)
        self.alt.setVisible(not acik)

    def say(self, hedef, bicim, alt=None):
        """hedef sayısına doğru sayma animasyonu başlatır; bicim(sayi) metni üretir."""
        self._bicim = bicim
        self.yaz(bicim(hedef), alt)
        oynat(self._say, 0.0, hedef)


class OlcekliResim(QLabel):
    """Pencere boyutuna göre küçülüp büyüyen, koyu temaya uyarlanmış grafik."""

    def __init__(self, dosya):
        super().__init__()
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(200, 150)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        self.kaynak = koyu_grafik(dosya) if Path(dosya).exists() else None
        if self.kaynak is None:
            self.setFont(yazi(13))
            self.setStyleSheet(f"color:{SILIK};")
            self.setText(f"{Path(dosya).name} bulunamadı.\n'python train.py' çalıştırın.")

    def resizeEvent(self, olay):
        super().resizeEvent(olay)
        if self.kaynak is not None:
            oran = self.devicePixelRatioF()
            pix = self.kaynak.scaled(self.size() * oran, Qt.KeepAspectRatio,
                                     Qt.SmoothTransformation)
            pix.setDevicePixelRatio(oran)
            self.setPixmap(pix)


class CubukGrafik(QWidget):
    """Etiket türü başına CRF ve kural tabanlı F1 değerlerini çizen, açılırken dolan grafik."""

    def __init__(self, satirlar):                 # [(ad, kural_f1, crf_f1, renk_kodu), ...]
        super().__init__()
        self.satirlar, self._t = satirlar, 0.0
        self.setMinimumHeight(len(satirlar) * 30 + 56)
        self._a = animasyon(self, 1000, self._ilerle)

    def _ilerle(self, v):
        self._t = v
        self.update()

    def showEvent(self, olay):
        super().showEvent(olay)
        oynat(self._a, 0.0, 1.0)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h, t = self.width(), self.height(), self._t
        sol, sag, ust, alt = 108, 104, 30, 24
        gen, adim = w - sol - sag, (h - ust - alt) / len(self.satirlar)
        p.setFont(yazi(10, 600, 0.9))                    # açıklama
        for i, (ad, c) in enumerate((("CRF", INDIGO), ("KURAL TABANLI", SILIK))):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c))
            p.drawEllipse(QPointF(sol + 4 + i * 64, 10), 3.5, 3.5)
            p.setPen(QColor(SOLUK))
            p.drawText(QRectF(sol + 14 + i * 64, 0, 140, 20), Qt.AlignLeft | Qt.AlignVCenter, ad)
        for i in range(5):                               # dikey ızgara ve eksen değerleri
            x = sol + gen * i / 4
            p.setPen(QPen(renk(ACIK, 0.06), 1))
            p.drawLine(QPointF(x, ust), QPointF(x, h - alt))
            p.setPen(QColor(SILIK))
            p.setFont(yazi(10))
            p.drawText(QRectF(x - 20, h - alt + 5, 40, 14), Qt.AlignCenter, tr(i / 4, 2))
        for i, (ad, kural, crf, c) in enumerate(self.satirlar):
            y = ust + adim * (i + 0.5)
            p.setPen(QColor(SOLUK))
            p.setFont(yazi(12, 500))
            p.drawText(QRectF(0, y - 10, sol - 14, 20), Qt.AlignRight | Qt.AlignVCenter, ad)
            p.setPen(Qt.NoPen)
            p.setBrush(renk(ACIK, 0.20))                 # kural tabanlı: ince gümüş çubuk
            p.drawRoundedRect(QRectF(sol, y + 3, max(gen * kural * t, 0.0), 4), 2, 2)
            g = QLinearGradient(sol, 0, sol + gen, 0)    # CRF: türün renginde kalın çubuk
            g.setColorAt(0, renk(c, 0.45))
            g.setColorAt(1, QColor(c))
            p.setBrush(g)
            p.drawRoundedRect(QRectF(sol, y - 8, max(gen * crf * t, 3.0), 9), 4.5, 4.5)
            p.setPen(QColor(METIN))
            p.setFont(yazi(12, 600))
            p.drawText(QRectF(sol + gen + 12, y - 10, 44, 20), Qt.AlignLeft | Qt.AlignVCenter,
                       tr(crf * t, 3))
            p.setPen(QColor(SILIK))
            p.setFont(yazi(11))
            p.drawText(QRectF(sol + gen + 58, y - 10, 44, 20), Qt.AlignLeft | Qt.AlignVCenter,
                       tr(kural, 3))


class JsonRenklendirici(QSyntaxHighlighter):
    """JSON çıktısında anahtarları, metinleri ve sayıları farklı renklerle gösterir."""

    def _boya(self, m, kod):
        bicim = QTextCharFormat()
        bicim.setForeground(QColor(kod))
        self.setFormat(m.start(), m.end() - m.start(), bicim)

    def highlightBlock(self, metin):
        for m in re.finditer(r"-?\b\d+(?:\.\d+)?\b", metin):
            self._boya(m, ALTIN)
        for m in re.finditer(r"\b(?:true|false|null)\b", metin):
            self._boya(m, GUL)
        for m in re.finditer(r'"(?:[^"\\]|\\.)*"', metin):      # tırnak içi: anahtar mı, değer mi?
            anahtar = metin[m.end():].lstrip().startswith(":")
            self._boya(m, "#A5B0FF" if anahtar else "#8FDDB8")


def bildir(ebeveyn, tur, baslik, mesaj):
    """Uygulamanın görsel diline uygun uyarı / hata / bilgi penceresi."""
    c, isaret = {"uyari": (ALTIN, "!"), "hata": (GUL, "×"), "bilgi": (ZUMRUT, "✓")}[tur]
    d = QDialog(ebeveyn)
    d.setWindowTitle(baslik)
    d.setModal(True)
    d.setMinimumWidth(440)
    yer = QVBoxLayout(d)
    yer.setContentsMargins(24, 22, 24, 18)
    yer.setSpacing(16)
    ust = QHBoxLayout()
    ust.setSpacing(14)
    simge = etiket(isaret, 18, c, 700)
    simge.setFixedSize(40, 40)
    simge.setAlignment(Qt.AlignCenter)
    simge.setStyleSheet(f"color:{c}; background:{qrgba(c, .13)}; border-radius:20px;"
                        f"border:1px solid {qrgba(c, .40)};")
    sag = QVBoxLayout()
    sag.setSpacing(5)
    sag.addWidget(etiket(baslik, 16, METIN, 600, -0.2, duz=True))
    sag.addWidget(etiket(mesaj, 13, SOLUK, sar=True, duz=True))
    ust.addWidget(simge, 0, Qt.AlignTop)
    ust.addLayout(sag, 1)
    yer.addLayout(ust)
    tamam = Buton("Tamam", "birincil", 36)
    tamam.clicked.connect(d.accept)
    yer.addWidget(tamam, 0, Qt.AlignRight)
    d.setWindowOpacity(0.0)                              # pencere yumuşakça belirsin
    giris = QPropertyAnimation(d, b"windowOpacity", d)
    giris.setDuration(260)
    giris.setStartValue(0.0)
    giris.setEndValue(1.0)
    giris.setEasingCurve(yay())
    QTimer.singleShot(0, giris.start)
    d.exec()


def uyari(ebeveyn, baslik, mesaj):
    bildir(ebeveyn, "uyari", baslik, mesaj)


def hata(ebeveyn, baslik, mesaj):
    bildir(ebeveyn, "hata", baslik, mesaj)


def tur_rozeti(tur, ek=""):
    """Etiket türünü, renkli noktasıyla gösteren küçük rozet (lejant)."""
    lbl = etiket(f'<span style="color:{RENKLER[tur]};">●</span>&nbsp;&nbsp;'
                 f'{buyut(ETIKET_TR[tur])}{ek}', 10, SOLUK, 600, 0.8)
    lbl.setStyleSheet(f"color:{SOLUK}; background:{qrgba(ACIK, .04)}; border-radius:10px;"
                      f"border:1px solid {qrgba(ACIK, .09)}; padding:4px 9px;")
    return lbl


def tablo_hazirla(tablo, satir_yuksekligi=34):
    """Tabloların ortak görünüm ayarları."""
    tablo.verticalHeader().setVisible(False)
    tablo.verticalHeader().setDefaultSectionSize(satir_yuksekligi)
    tablo.horizontalHeader().setFont(yazi(10, 600, 0.8))
    tablo.horizontalHeader().setHighlightSections(False)
    if isinstance(tablo, QTableWidget):          # başlık hücreleri de aynı yazı tipini kullansın
        for i in range(tablo.columnCount()):
            tablo.horizontalHeaderItem(i).setFont(yazi(10, 600, 0.8))
    tablo.setFont(yazi(13))
    tablo.setEditTriggers(QAbstractItemView.NoEditTriggers)
    tablo.setShowGrid(False)
    tablo.setWordWrap(False)


# ---------------------------------------------------------------- sayfa yardımcıları
class GirisKoreografisi(QWidget):
    """Sekme açılınca kartların sırayla, hafifçe yukarı süzülerek belirmesini sağlar.

    Yöntem: yeni sayfadaki her kartın o anki görüntüsü alınır, örtünün üzerinde
    kendi gecikmesiyle 16 piksel aşağıdan ve saydamdan yerine doğru çizilir. Örtü
    fareyi engellemez; hareket bitince kaybolur ve gerçek kartlar görünür kalır.
    """
    KAYMA, SURE, ARA = 16, 560, 70          # piksel, tek kartın süresi (ms), kartlar arası (ms)

    def __init__(self, ebeveyn, zemin):
        super().__init__(ebeveyn)
        self.zemin = zemin
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.kartlar, self._t = [], 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.Linear)   # her kart kendi eğrisini kullanır
        self._anim.valueChanged.connect(self._ilerle)
        self._anim.finished.connect(self._bitir)
        self._egri = yay()
        self.hide()

    def oynat(self, sayfa):
        """sayfa: QStackedWidget'ta yeni gösterilen bileşen (kaydırma alanı)."""
        self._anim.stop()
        hedef = self.parentWidget()
        hedef.layout() and hedef.layout().activate()
        ust = [k for k in sayfa.findChildren(CamKart) if k.isVisible()
               and not any(isinstance(a, CamKart) for a in self._atalar(k, sayfa))]
        self.kartlar = []
        for k in ust:
            konum = k.mapTo(hedef, QPoint(0, 0))
            alan = QRect(konum, k.size())
            if not alan.intersects(hedef.rect()):
                continue
            oran = k.devicePixelRatioF()
            resim = QPixmap(k.size() * oran)
            resim.setDevicePixelRatio(oran)
            resim.fill(Qt.transparent)
            k.render(resim, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)
            self.kartlar.append((alan, resim))
        self.kartlar.sort(key=lambda kr: (kr[0].y() // 40, kr[0].x()))
        if not self.kartlar:
            return
        self.setGeometry(hedef.rect())
        self._t = 0.0
        self.show()
        self.raise_()
        toplam = self.SURE + self.ARA * (len(self.kartlar) - 1)
        self._anim.setDuration(toplam)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(float(toplam))
        self._anim.start()

    @staticmethod
    def _atalar(w, dur):
        a = w.parentWidget()
        while a is not None and a is not dur:
            yield a
            a = a.parentWidget()

    def _ilerle(self, v):
        self._t = v
        self.update()

    def _bitir(self):
        self.hide()
        self.kartlar = []

    def paintEvent(self, _):
        p = QPainter(self)
        if self.zemin._resim is not None:               # örtünün altı: pencerenin zemini
            sol_ust = self.mapTo(self.zemin, QPoint(0, 0))
            oran = self.zemin._resim.devicePixelRatio()
            kaynak = QRectF(sol_ust.x() * oran, sol_ust.y() * oran,
                            self.width() * oran, self.height() * oran)
            p.drawPixmap(QRectF(self.rect()), self.zemin._resim, kaynak)
        for i, (alan, resim) in enumerate(self.kartlar):
            yerel = min(max((self._t - i * self.ARA) / self.SURE, 0.0), 1.0)
            ilerleme = self._egri.valueForProgress(yerel)
            if ilerleme <= 0:
                continue
            p.setOpacity(min(1.0, ilerleme * 1.15))
            p.drawPixmap(alan.topLeft() + QPoint(0, round(self.KAYMA * (1 - ilerleme))), resim)


class Iskelet(QWidget):
    """Yükleniyor durumu: yer tutucu çubuklar ve üzerlerinden geçen yumuşak bir parıltı."""

    def __init__(self, bicim, yukseklik):
        super().__init__()
        self.bicim = bicim                   # (genislik, yukseklik) -> [(QRectF, yaricap), ...]
        self.setMinimumHeight(yukseklik)
        self._faz = 0.0
        self._saat = QTimer(self)
        self._saat.setInterval(16)
        self._saat.timeout.connect(self._ilerle)

    @classmethod
    def kutu(cls, genislik, yukseklik, yaricap):
        """Tek bir yuvarlak köşeli kutu (ör. varlık kutucuğu yerine)."""
        w = cls(lambda gw, gh: [(QRectF(0, 0, gw, gh), yaricap)], yukseklik)
        w.setFixedSize(genislik, yukseklik)
        return w

    @classmethod
    def cubuklar(cls, parcalar, yukseklik):
        """parcalar: [(x oranı, y, genişlik oranı, yükseklik), ...]"""
        return cls(lambda gw, gh: [(QRectF(x * gw, y, max(gen * gw, 8), h), h / 2)
                                   for x, y, gen, h in parcalar], yukseklik)

    @classmethod
    def tablo(cls, satir=10, satir_yuksekligi=34):
        """Tablo yüklenirken: başlık şeridi ve sütunlara bölünmüş satırlar."""
        sutunlar = ((0.02, 0.26), (0.31, 0.07), (0.41, 0.09), (0.53, 0.11), (0.67, 0.13),
                    (0.83, 0.10))

        def ciz(gw, gh):
            parcalar = [(QRectF(0, 0, gw, 36), 10)]
            for i in range(satir):
                y = 36 + i * satir_yuksekligi + satir_yuksekligi / 2 - 5
                kisalt = 0.55 + 0.45 * ((i * 37) % 10) / 10   # her satır biraz farklı uzunlukta
                for j, (x, gen) in enumerate(sutunlar):
                    oran = kisalt if j == 0 else 0.6 + 0.4 * (((i + j) * 53) % 10) / 10
                    parcalar.append((QRectF(x * gw, y, gen * gw * oran, 10), 5))
            return parcalar
        return cls(ciz, 36 + satir * satir_yuksekligi)

    def showEvent(self, olay):
        self._saat.start()
        super().showEvent(olay)

    def hideEvent(self, olay):
        self._saat.stop()
        super().hideEvent(olay)

    def _ilerle(self):
        self._faz = (self._faz + 0.012) % 1.0
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        merkez = -0.3 * w + self._faz * 1.6 * w            # parıltı soldan sağa geçer
        g = QLinearGradient(merkez - w * 0.25, 0, merkez + w * 0.25, 0)
        g.setColorAt(0, renk(ACIK, 0.05))
        g.setColorAt(0.5, renk(ACIK, 0.13))
        g.setColorAt(1, renk(ACIK, 0.05))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        for alan, yaricap in self.bicim(w, self.height()):
            p.drawRoundedRect(alan, yaricap, yaricap)


class Halka(QWidget):
    """Boş durumlarda simgeyi taşıyan, hafif renkli halka."""

    def __init__(self, tur, vurgu=INDIGO, boyut=56):
        super().__init__()
        self.setFixedSize(boyut, boyut)
        self.vurgu = vurgu
        yer = QVBoxLayout(self)
        yer.setContentsMargins(0, 0, 0, 0)
        yer.addWidget(Simge(tur, round(boyut * 0.44), vurgu), 0, Qt.AlignCenter)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        b = self.width()
        ic = QRadialGradient(QPointF(b / 2, b / 2), b / 2)
        ic.setColorAt(0, renk(self.vurgu, 0.20))
        ic.setColorAt(1, renk(self.vurgu, 0.04))
        p.setBrush(ic)
        p.setPen(QPen(renk(self.vurgu, 0.30), 1))
        p.drawEllipse(QRectF(0.5, 0.5, b - 1, b - 1))


class BosDurum(QFrame):
    """Veri yokken gösterilen şık boş durum: halka içinde simge, başlık ve açıklama."""

    def __init__(self, simge, baslik, aciklama, vurgu=INDIGO):
        super().__init__()
        self.setObjectName("oyuk")
        # Boş durum yerleşimi büyütmesin: bulunduğu alana sığar, fazlası ortalanır
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Ignored)
        yer = QVBoxLayout(self)
        yer.setContentsMargins(40, 12, 40, 12)
        yer.setSpacing(8)
        yer.addStretch()
        yer.addWidget(Halka(simge, vurgu), 0, Qt.AlignHCenter)
        yer.addSpacing(4)
        b = etiket(baslik, 15, METIN, 600, -0.2)
        b.setAlignment(Qt.AlignCenter)
        a = etiket(aciklama, 12, SOLUK, sar=True)
        a.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        yer.addWidget(b)
        yer.addWidget(a)
        yer.addStretch()


class Bildirim(QFrame):
    """Sağ altta beliren, kendiliğinden kaybolan kısa durum bildirimi (başarı / hata / bilgi)."""
    TURLER = {"basari": (ZUMRUT, "onay"), "hata": (GUL, "hata"), "bilgi": (INDIGO, "uyari")}

    def __init__(self, pencere, tur, baslik, mesaj=""):
        super().__init__(pencere)
        c, simge = self.TURLER[tur]
        self.renk_kodu = c
        self.setAttribute(Qt.WA_DeleteOnClose)
        yer = QHBoxLayout(self)
        yer.setContentsMargins(14, 12, 18, 12)
        yer.setSpacing(12)
        yer.addWidget(Halka(simge, c, 34), 0, Qt.AlignVCenter)
        yazilar = QVBoxLayout()
        yazilar.setSpacing(2)
        yazilar.addWidget(etiket(baslik, 13, METIN, 600, duz=True))
        if mesaj:
            m = etiket(mesaj, 12, SOLUK, duz=True)
            m.setMaximumWidth(340)
            m.setWordWrap(True)
            yazilar.addWidget(m)
        yer.addLayout(yazilar)
        self.adjustSize()
        self._efekt = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._efekt)
        self._t = 0.0
        self._anim = animasyon(self, 420, self._ilerle)
        self._kapat = QTimer(self)
        self._kapat.setSingleShot(True)
        self._kapat.timeout.connect(self.git)
        self._gidiyor = False

    def _hedef(self):
        p = self.parentWidget()
        return QPoint(p.width() - self.width() - 24, p.height() - self.height() - 24)

    def _ilerle(self, v):
        self._t = v
        self._efekt.setOpacity(max(0.0, min(1.0, v)))
        h = self._hedef()
        self.move(h.x(), h.y() + round(18 * (1 - v)))

    def goster(self, sure=2800):
        self.move(self._hedef() + QPoint(0, 18))
        self._efekt.setOpacity(0.0)
        self.show()
        self.raise_()
        oynat(self._anim, 0.0, 1.0)
        self._kapat.start(sure)

    def git(self):
        """Bildirimi aşağı kaydırıp soldurarak kapatır."""
        if not self._gidiyor:
            self._gidiyor = True
            self._kapat.stop()
            self._anim.finished.connect(self.close)
            oynat(self._anim, self._t, 0.0)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        yol = QPainterPath()
        yol.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 14, 14)
        p.fillPath(yol, QColor("#151821"))
        p.fillPath(yol, renk(self.renk_kodu, 0.06))
        p.setPen(QPen(renk(ACIK, 0.12), 1))
        p.drawPath(yol)
        isik = QLinearGradient(14, 0, self.width() - 14, 0)
        isik.setColorAt(0, renk(ACIK, 0))
        isik.setColorAt(0.5, renk(ACIK, 0.22))
        isik.setColorAt(1, renk(ACIK, 0))
        p.setPen(QPen(QBrush(isik), 1))
        p.drawLine(QPointF(14, 1), QPointF(self.width() - 14, 1))


def bildirim(pencere, tur, baslik, mesaj="", sure=2800):
    """Pencerenin sağ altında kısa bir bildirim gösterir; öncekinin yerini alır."""
    onceki = getattr(pencere, "_son_bildirim", None)
    if onceki is not None:
        try:
            onceki.git()
        except RuntimeError:                         # önceki zaten kapanmış
            pass
    b = Bildirim(pencere, tur, baslik, mesaj)
    pencere._son_bildirim = b
    b.goster(sure)
    return b


class Sayfa(QWidget):
    """Sekme sayfalarının ortak tabanı.

    İçinde satır kaydıran (FlowLayout) bölümler olan sayfalarda en küçük yükseklik, en dar
    genişliğe göre hesaplandığı için gereğinden büyük çıkar; burada sıfırlanır ve gerçek
    yükseklik o anki genişliğe göre (heightForWidth) belirlenir.
    """

    def minimumSizeHint(self):
        ipucu = super().minimumSizeHint()
        if self.layout() is not None and self.layout().hasHeightForWidth():
            return QSize(ipucu.width(), 0)
        return ipucu


def kaydirilabilir(sayfa):
    """Küçük ekranlarda içerik sıkışmasın diye sayfayı kaydırma alanına yerleştirir."""
    alan = QScrollArea()
    alan.setWidgetResizable(True)
    alan.setFrameShape(QFrame.NoFrame)
    alan.setWidget(sayfa)
    sayfa.setAutoFillBackground(False)
    alan.viewport().setAutoFillBackground(False)
    return alan
