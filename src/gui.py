"""Masaüstü arayüz (PySide6): Tekli Analiz, Toplu İşlem, Model Bilgisi, Hakkında.

Arayüz, tahmin için yalnızca src.model içindeki predict(df) fonksiyonunu çağırır.
Düğme, kart, gösterge gibi görsel yapı taşları src/bilesenler.py dosyasındadır.
"""
import json
import sys
import traceback
from pathlib import Path

import pandas as pd
from PySide6.QtCore import (
    QAbstractTableModel, QEvent, QModelIndex, QObject, QRectF, Qt, QThread, QTimer, Signal,
)
from PySide6.QtGui import QColor, QFontDatabase, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QHeaderView, QLineEdit, QMainWindow, QPlainTextEdit, QPushButton, QSizePolicy,
    QStackedWidget, QTableView, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from src.bilesenler import (
    ACIK, ALTIN, GUL, INDIGO, METIN, MOR, OYUK, RENKLER, SILIK, SOLUK, STIL, ZEMIN_ALT, ZUMRUT,
    AkisKutusu, Anahtar, BosDurum, Buton, CamKart, CubukGrafik, EsikSecici, GirisKoreografisi,
    GuvenCubugu, GuvenGostergesi, IlerlemeCizgisi, Iskelet, JsonRenklendirici, OlcekliResim,
    OzetKarti, Sayfa, Sekmeler, Simge, VarlikSeridi, Zemin, belirt, bildirim, buyut, etiket, hata,
    kaydirilabilir, qrgba, renk, rozet, tablo_hazirla, tr, tur_rozeti, ust_baslik, uyari, yazi,
)
from src.model import ETIKET_TR, ETIKETLER, KOK, VARSAYILAN_ESIK, load_model, predict

RESULTS = KOK / "results"
UYGULAMA_ADI = "Ürün Metninden Marka ve Özellik Çıkarımı"
METIN_SUTUN_ADAYLARI = ["metin", "baslik", "başlık", "urun_adi", "ürün_adı", "urun",
                        "product_name", "title", "text", "name"]
ORNEKLER = [            # (kısa ad, tam başlık)
    ("Samsung Galaxy Buds2 Pro", "Samsung Galaxy Buds2 Pro Siyah Bluetooth Kulaklık"),
    ("Adidas Ultraboost 22", "Adidas Ultraboost 22 Beyaz Kadın Koşu Ayakkabısı 39"),
    ("Derimod Deri Kemer", "Derimod Hakiki Deri Erkek Kemer Siyah 95 cm"),
    ("Karaca Granit Tava", "Karaca Bio Granit 24 cm Tava Siyah"),
    ("Koton Tişört", "Koton Lacivert Pamuklu Erkek Tişört L Beden"),
    ("Philips Airfryer", "Philips Airfryer XXL Siyah 7.3 Litre Fritöz"),
]
MAKS_UZUNLUK = 300
SUTUN_ADLARI = {"metin": "Metin", "guven": "Güven", "manuel_kontrol": "Manuel kontrol",
                "varliklar_json": "Varlıklar (JSON)"}


# ---------------------------------------------------------------- dosya okuma
def tam_sayi(v):
    """Sayma animasyonlarında sayıyı ondalıksız yazar."""
    return f"{v:.0f}"


def json_oku(ad):
    """results/ içindeki bir JSON dosyasını okur; yoksa veya bozuksa None döner."""
    try:
        with open(RESULTS / ad, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def dosya_oku(yol):
    """CSV (veya varsa Excel) dosyasını okur; sorunları anlaşılır Türkçe mesajla bildirir."""
    yol = Path(yol)
    if not yol.is_file():
        raise ValueError("Seçilen dosya bulunamadı.")
    if yol.stat().st_size == 0:
        raise ValueError("Seçilen dosya boş.")
    if yol.suffix.lower() in (".xlsx", ".xls"):
        try:
            df = pd.read_excel(yol, dtype=str)
        except ImportError:
            raise ValueError("Excel dosyası okumak için 'openpyxl' paketi gerekli. "
                             "Dosyayı CSV olarak kaydedip tekrar deneyin.")
        except Exception:
            raise ValueError("Excel dosyası okunamadı; dosya bozuk olabilir.")
    else:
        ham, kodlama = yol.read_bytes(), None
        for aday in ("utf-8-sig", "cp1254"):     # Türkçe Windows Excel çoğu zaman cp1254 yazar
            try:
                metin = ham.decode(aday)
                kodlama = aday
                break
            except UnicodeDecodeError:
                continue
        if kodlama is None or "\x00" in metin:
            raise ValueError("Dosya metin tabanlı bir CSV değil veya karakter kodlaması "
                             "tanınamadı (UTF-8 önerilir).")
        satirlar = metin.splitlines()
        ilk = satirlar[0] if satirlar else ""
        ayrac = ";" if ilk.count(";") > ilk.count(",") else ","
        try:
            df = pd.read_csv(yol, sep=ayrac, encoding=kodlama, dtype=str)
        except pd.errors.EmptyDataError:
            raise ValueError("Dosyada okunabilir bir satır yok.")
        except Exception:
            raise ValueError("Dosya CSV olarak okunamadı. Ayraç (virgül/noktalı virgül) "
                             "ve tırnak işaretlerini kontrol edin.")
    if df.empty or len(df.columns) == 0:
        raise ValueError("Dosyada veri satırı bulunamadı.")
    df.columns = [str(c).strip() for c in df.columns]
    return df


# ---------------------------------------------------------------- tablo modeli
class PandasModel(QAbstractTableModel):
    """pandas DataFrame'i QTableView'da göstermek için."""

    def __init__(self):
        super().__init__()
        self.df = pd.DataFrame()

    def set_df(self, df):
        self.beginResetModel()
        self.df = df.reset_index(drop=True)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return len(self.df)

    def columnCount(self, parent=QModelIndex()):
        return len(self.df.columns)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        sutun = self.df.columns[index.column()]
        deger = self.df.iat[index.row(), index.column()]
        sonuc_tablosu = "manuel_kontrol" in self.df.columns
        manuel = sonuc_tablosu and self.df.at[index.row(), "manuel_kontrol"] == "Evet"
        if role == Qt.DisplayRole:
            if pd.isna(deger):
                return ""
            return f"%{float(deger) * 100:.0f}" if sutun == "guven" else str(deger)
        if role == Qt.TextAlignmentRole and sutun in ("guven", "manuel_kontrol"):
            return int(Qt.AlignCenter)
        if role == Qt.BackgroundRole and manuel:
            return renk(ALTIN, 0.20 if sutun == "guven" else 0.07)
        if role == Qt.ForegroundRole and sonuc_tablosu:
            if sutun in ("guven", "manuel_kontrol"):
                return QColor(ALTIN if manuel else ZUMRUT)
            if sutun != "metin":
                return QColor(RENKLER.get(sutun, SOLUK))
        if role == Qt.ToolTipRole:
            return "" if pd.isna(deger) else str(deger)
        return None

    def headerData(self, bolum, yon, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if yon == Qt.Horizontal:
            ad = str(self.df.columns[bolum])
            return buyut(ETIKET_TR.get(ad, SUTUN_ADLARI.get(ad, ad)))
        return str(bolum + 1)


# ---------------------------------------------------------------- toplu işlem iş parçacığı
class TopluIsci(QObject):
    """Toplu tahmini arayüzü dondurmadan, parça parça yapar."""
    ilerleme = Signal(int, int)
    bitti = Signal(object)
    hata = Signal(str)

    def __init__(self, metinler, esik, parca=25):
        super().__init__()
        self.metinler, self.esik, self.parca = metinler, esik, parca
        self.iptal = False

    def calistir(self):
        try:
            toplam = len(self.metinler)
            sonuclar = [predict(pd.DataFrame({"metin": []}), esik=self.esik)]
            for bas in range(0, toplam, self.parca):
                if self.iptal:
                    break
                dilim = pd.DataFrame({"metin": self.metinler[bas:bas + self.parca]})
                sonuclar.append(predict(dilim, esik=self.esik))
                self.ilerleme.emit(min(bas + self.parca, toplam), toplam)
            self.bitti.emit(pd.concat(sonuclar, ignore_index=True))
        except Exception as e:  # iş parçacığında hata olursa arayüze bildir
            self.hata.emit(str(e))


# ---------------------------------------------------------------- sekme 1
class AlanKutusu(QFrame):
    """Tek bir alanı (ör. Marka) küçük başlığı ve değeriyle gösteren kutu."""

    def __init__(self, tur):
        super().__init__()
        self.setObjectName("oyuk")
        yer = QVBoxLayout(self)
        yer.setContentsMargins(13, 9, 13, 10)
        yer.setSpacing(2)
        yer.addWidget(etiket(buyut(ETIKET_TR[tur]), 10, RENKLER[tur], 600, 1.0))
        self.deger = etiket("—", 14, SILIK, 500, duz=True)
        self.deger.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.deger.setTextInteractionFlags(Qt.TextSelectableByMouse)
        yer.addWidget(self.deger)

    def yaz(self, metin):
        self.deger.setText(metin or "—")
        self.deger.setStyleSheet(f"color:{METIN if metin else SILIK};")
        self.deger.setToolTip(metin)


class TekliAnaliz(Sayfa):
    BEKLEME = "Bir ürün metni yazıp Enter'a basın veya bir örnek seçin."

    def __init__(self, esik):
        super().__init__()
        self.metin, self.varliklar, self.guven = "", None, 0.0
        ana = QVBoxLayout(self)
        ana.setContentsMargins(0, 0, 0, 0)
        ana.setSpacing(14)

        # 1) Giriş: komut çubuğu görünümünde
        self.giris_kart = CamKart(INDIGO, 20, 16)
        satir = QHBoxLayout()
        satir.setSpacing(12)
        satir.addWidget(Simge("ara", 22))
        self.giris = QLineEdit()
        self.giris.setObjectName("anaGiris")
        self.giris.setFont(yazi(18, 500, -0.2))
        self.giris.setPlaceholderText("Ürün başlığını yazın…")
        self.giris.returnPressed.connect(self.analiz_et)
        self.giris.installEventFilter(self)
        analiz = Buton("Analiz Et", "birincil", 42)
        analiz.clicked.connect(self.analiz_et)
        temizle = Buton("Temizle", yukseklik=42)
        temizle.clicked.connect(self.temizle)
        satir.addWidget(self.giris, 1)
        satir.addWidget(rozet("↵ Enter"))
        satir.addWidget(analiz)
        satir.addWidget(temizle)
        self.giris_kart.yer.addLayout(satir)
        ornek_satir = QHBoxLayout()
        ornek_satir.setSpacing(12)
        ornek_satir.addWidget(ust_baslik("Örnekler"), 0, Qt.AlignTop)
        haplar = AkisKutusu(6)
        for kisa, tam in ORNEKLER:
            d = QPushButton(kisa)
            d.setObjectName("hap")
            d.setFont(yazi(12, 500))
            d.setCursor(Qt.PointingHandCursor)
            d.setToolTip(tam)
            d.clicked.connect(lambda _=False, t=tam: self.metni_analiz_et(t))
            haplar.ekle(d)
        ornek_satir.addWidget(haplar, 1)
        self.giris_kart.yer.addLayout(ornek_satir)
        ana.addWidget(self.giris_kart)

        # 2) Güven kartı + varlık kartı
        orta = QHBoxLayout()
        orta.setSpacing(14)
        gk = CamKart(ZUMRUT, 20)
        gk.setFixedWidth(272)
        gk.yer.addWidget(ust_baslik("Güven puanı"))
        self.gosterge = GuvenGostergesi()
        gk.yer.addWidget(self.gosterge, 0, Qt.AlignHCenter)
        self.durum_baslik = etiket("Analiz bekleniyor", 16, METIN, 600, -0.2)
        self.durum_baslik.setAlignment(Qt.AlignCenter)
        self.durum_detay = etiket(self.BEKLEME, 12, SOLUK, sar=True, duz=True)
        self.durum_detay.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.durum_detay.setMinimumHeight(46)
        gk.yer.addWidget(self.durum_baslik)
        gk.yer.addWidget(self.durum_detay)
        gk.yer.addStretch()
        self.esik = EsikSecici(esik)
        self.esik.degisti.connect(lambda _: self.durum_guncelle())
        gk.yer.addWidget(self.esik)
        orta.addWidget(gk)

        vk = CamKart(INDIGO, 20)
        ust = QHBoxLayout()
        ust.addWidget(ust_baslik("Varlıklar · CRF modeli"))
        ust.addStretch()
        self.karsilastir = Anahtar("Temel yöntemle karşılaştır")
        self.karsilastir.toggled.connect(self.kural_guncelle)
        ust.addWidget(self.karsilastir)
        vk.yer.addLayout(ust)
        self.serit = VarlikSeridi("Analiz sonucu burada renkli kutucuklar hâlinde görünür.")
        vk.yer.addWidget(self.serit)
        self.kural_baslik = ust_baslik("Temel yöntem · kural tabanlı · güven puanı üretmez")
        self.kural_serit = VarlikSeridi()
        vk.yer.addWidget(self.kural_baslik)
        vk.yer.addWidget(self.kural_serit)
        self.kural_baslik.hide()
        self.kural_serit.hide()
        vk.yer.addStretch()
        lejant = AkisKutusu(6)
        for tur in ETIKETLER:
            lejant.ekle(tur_rozeti(tur))
        vk.yer.addWidget(lejant)
        orta.addWidget(vk, 1)
        ana.addLayout(orta)

        # 3) Alanlar + tablo / JSON
        alt = QHBoxLayout()
        alt.setSpacing(14)
        ak = CamKart(ALTIN, 20)
        ak.yer.addWidget(ust_baslik("Alanlar"))
        izgara = QGridLayout()
        izgara.setSpacing(8)
        self.alanlar = {}
        for i, tur in enumerate(ETIKETLER):
            self.alanlar[tur] = AlanKutusu(tur)
            izgara.addWidget(self.alanlar[tur], i // 2, i % 2)
        ak.yer.addLayout(izgara)
        ak.yer.addStretch()
        alt.addWidget(ak, 5)

        ck = CamKart(MOR, 20)
        cust = QHBoxLayout()
        self.cikti_sekme = Sekmeler(["Varlık tablosu", "JSON çıktısı"], 12, 34)
        kopyala = Buton("JSON'u Kopyala", yukseklik=34)
        kopyala.clicked.connect(self.json_kopyala)
        cust.addWidget(self.cikti_sekme)
        cust.addStretch()
        cust.addWidget(kopyala)
        ck.yer.addLayout(cust)
        self.tablo = QTableWidget(0, 4)
        self.tablo.setHorizontalHeaderLabels(["TÜR", "METİN", "KONUM", "GÜVEN"])
        tablo_hazirla(self.tablo, 36)
        self.tablo.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tablo.setColumnWidth(0, 130)
        self.tablo.setColumnWidth(2, 90)
        self.tablo.setColumnWidth(3, 170)
        self.tablo.setSelectionMode(QAbstractItemView.NoSelection)
        self.tablo.setFocusPolicy(Qt.NoFocus)
        self.json = QPlainTextEdit()
        self.json.setReadOnly(True)
        sabit = QFontDatabase.systemFont(QFontDatabase.FixedFont)
        sabit.setPixelSize(13)
        self.json.setFont(sabit)
        self.json.setPlaceholderText('{\n  "metin": "…",\n  "guven": …,\n  "varliklar": [ … ]\n}'
                                     "\n\nAnaliz sonucu burada JSON olarak görünür.")
        self._renklendirici = JsonRenklendirici(self.json.document())
        self.tablo_yigini = QStackedWidget()
        self.tablo_yigini.addWidget(BosDurum(
            "tablo", "Henüz varlık yok", "Analiz edilen başlıktaki her varlık burada türü, "
            "metindeki konumu ve güven puanıyla listelenir."))
        self.tablo_yigini.addWidget(self.tablo)
        yigin = QStackedWidget()
        yigin.addWidget(self.tablo_yigini)
        yigin.addWidget(self.json)
        yigin.setMinimumHeight(196)
        self.cikti_sekme.degisti.connect(yigin.setCurrentIndex)
        ck.yer.addWidget(yigin, 1)
        alt.addWidget(ck, 6)
        ana.addLayout(alt, 1)

    def eventFilter(self, nesne, olay):
        """Giriş kutusu seçiliyken çevresindeki kartı parlak tutar."""
        if nesne is self.giris and olay.type() in (QEvent.FocusIn, QEvent.FocusOut):
            self.giris_kart.odakla(olay.type() == QEvent.FocusIn)
        return super().eventFilter(nesne, olay)

    def metni_analiz_et(self, metin):
        """Örnek düğmelerinden veya toplu işlem tablosundan gelen metni analiz eder."""
        self.giris.setText(metin)
        self.analiz_et()

    def temizle(self):
        self.giris.clear()
        self.metin, self.varliklar = "", None
        self.serit.temizle()
        self.kural_serit.temizle()
        self.kural_guncelle()
        self.tabloyu_bosalt()
        self.json.clear()
        for kutu in self.alanlar.values():
            kutu.yaz("")
        self.gosterge.ayarla(None, self.esik.deger())
        self.durum_baslik.setText("Analiz bekleniyor")
        self.durum_baslik.setStyleSheet(f"color:{METIN};")
        self.durum_detay.setText(self.BEKLEME)
        self.giris.setFocus()

    def analiz_et(self):
        metin = " ".join(self.giris.text().split())
        if not metin:
            uyari(self, "Boş giriş", "Lütfen analiz edilecek bir ürün metni yazın.")
            return
        if len(metin) > MAKS_UZUNLUK:
            uyari(self, "Metin çok uzun",
                  f"Ürün metni en fazla {MAKS_UZUNLUK} karakter olabilir "
                  f"(girilen: {len(metin)}).")
            return
        if not any(c.isalpha() for c in metin):
            uyari(self, "Geçersiz giriş",
                  "Girilen metinde hiç harf yok. Lütfen bir ürün başlığı yazın.")
            return
        try:
            satir = predict(pd.DataFrame({"metin": [metin]}), esik=self.esik.deger()).iloc[0]
        except Exception as e:
            hata(self, "Analiz yapılamadı", str(e))
            return
        self.metin = metin
        self.varliklar = json.loads(satir["varliklar_json"])
        self.guven = float(satir["guven"])
        self.serit.goster(metin, self.varliklar)
        for tur, kutu in self.alanlar.items():
            kutu.yaz(satir[tur])
        self.tabloyu_doldur()
        self.json.setPlainText(json.dumps(
            {"metin": metin, "guven": self.guven, "varliklar": self.varliklar},
            ensure_ascii=False, indent=2))
        self.kural_guncelle()
        self.durum_guncelle()

    def tabloyu_bosalt(self):
        for i in range(self.tablo.rowCount()):          # hücrelerdeki güven çubuklarını kaldır
            cubuk = self.tablo.cellWidget(i, 3)
            if cubuk is not None:
                cubuk.hide()
                self.tablo.removeCellWidget(i, 3)
        self.tablo.setRowCount(0)
        self.tablo_yigini.setCurrentIndex(0)

    def yukleniyor(self):
        """Açılışta ilk sonuç gelene kadar parıldayan yer tutucuları gösterir."""
        self.serit.yukleniyor()
        self.durum_baslik.setText("Model hazırlanıyor")
        self.durum_baslik.setStyleSheet(f"color:{METIN};")
        self.durum_detay.setText("Örnek bir başlık analiz ediliyor…")

    def tabloyu_doldur(self):
        self.tabloyu_bosalt()
        self.tablo_yigini.setCurrentIndex(1 if self.varliklar else 0)
        self.tablo.setRowCount(len(self.varliklar))
        for i, v in enumerate(self.varliklar):
            tur = QTableWidgetItem("  " + ETIKET_TR[v["label"]])
            tur.setForeground(QColor(RENKLER[v["label"]]))
            tur.setFont(yazi(13, 600))
            self.tablo.setItem(i, 0, tur)
            self.tablo.setItem(i, 1, QTableWidgetItem(v["text"]))
            konum = QTableWidgetItem(f"{v['start']}–{v['end']}")
            konum.setTextAlignment(Qt.AlignCenter)
            konum.setForeground(QColor(SOLUK))
            self.tablo.setItem(i, 2, konum)
            self.tablo.setCellWidget(i, 3, GuvenCubugu(v["confidence"], self.esik.deger()))

    def kural_guncelle(self):
        """Anahtar açıksa aynı metni temel yöntemle de etiketleyip alt satırda gösterir."""
        acik = self.karsilastir.isChecked() and bool(self.metin)
        self.kural_baslik.setVisible(acik)
        self.kural_serit.setVisible(acik)
        if not acik:
            return
        try:
            satir = predict(pd.DataFrame({"metin": [self.metin]}), yontem="kural").iloc[0]
        except Exception as e:
            self.karsilastir.setChecked(False)
            hata(self, "Karşılaştırma yapılamadı", str(e))
            return
        self.kural_serit.goster(self.metin, json.loads(satir["varliklar_json"]))

    def durum_guncelle(self):
        esik = self.esik.deger()
        if self.varliklar is None:
            self.gosterge.ayarla(None, esik)
            return
        for i in range(self.tablo.rowCount()):          # tablodaki çubukların rengini güncelle
            cubuk = self.tablo.cellWidget(i, 3)
            if cubuk is not None:
                cubuk.esik = esik
                cubuk.update()
        self.gosterge.ayarla(self.guven if self.varliklar else 0.0, esik)
        if not self.varliklar or self.guven < esik:
            self.durum_baslik.setText("Manuel kontrol önerilir")
            self.durum_baslik.setStyleSheet(f"color:{ALTIN};")
            if not self.varliklar:
                self.durum_detay.setText("Metinde hiçbir varlık bulunamadı.")
                return
            zayif = min(self.varliklar, key=lambda v: v["confidence"])
            self.durum_detay.setText(
                f"Güven {tr(self.guven, 2)}, eşik {tr(esik, 2)}. En belirsiz alan: "
                f"“{zayif['text']}” ({ETIKET_TR[zayif['label']]}).")
        else:
            self.durum_baslik.setText("Otomatik kabul edilebilir")
            self.durum_baslik.setStyleSheet(f"color:{ZUMRUT};")
            self.durum_detay.setText(f"{len(self.varliklar)} varlık bulundu. Güven "
                                     f"{tr(self.guven, 2)}, eşiğin ({tr(esik, 2)}) üzerinde.")

    def json_kopyala(self):
        if not self.json.toPlainText():
            uyari(self, "Kopyalanacak çıktı yok", "Önce bir metni analiz edin.")
            return
        QApplication.clipboard().setText(self.json.toPlainText())
        self.window().durum_goster("JSON panoya kopyalandı.", 3000)
        bildirim(self.window(), "basari", "JSON panoya kopyalandı",
                 f"{len(self.varliklar or [])} varlık · istediğiniz yere yapıştırabilirsiniz")


# ---------------------------------------------------------------- sekme 2
class BirakmaAlani(CamKart):
    """Dosyanın sürüklenip bırakılabildiği, kesik çizgili alan."""

    def paintEvent(self, olay):
        super().paintEvent(olay)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        kalem = QPen(renk(INDIGO if self._h > 0.5 else ACIK, 0.16 + 0.34 * self._h), 1.2)
        kalem.setDashPattern([5, 5])
        p.setPen(kalem)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(8, 8, -8, -8), 12, 12)


class TopluIslem(Sayfa):
    satir_secildi = Signal(str)

    def __init__(self, esik):
        super().__init__()
        self.girdi_df = self.sonuc_df = self.thread = self.isci = None
        self.bos_sayisi = 0
        self.setAcceptDrops(True)
        ana = QVBoxLayout(self)
        ana.setContentsMargins(0, 0, 0, 0)
        ana.setSpacing(14)

        # 1) Dosya bırakma alanı + ayarlar
        ust = QHBoxLayout()
        ust.setSpacing(14)
        self.birak = BirakmaAlani(INDIGO, 20, 26)
        bs = QHBoxLayout()
        bs.setSpacing(16)
        bs.addWidget(Simge("yukle", 34, INDIGO))
        yazilar = QVBoxLayout()
        yazilar.setSpacing(3)
        self.dosya_baslik = etiket("CSV dosyasını buraya sürükleyip bırakın", 16, METIN, 600,
                                   -0.2, duz=True)
        self.dosya_detay = etiket("veya “Dosya Seç” ile bulun · Excel isteğe bağlı · deneme "
                                  "dosyası: data/ornek_girdi.csv", 12, SOLUK, duz=True)
        yazilar.addWidget(self.dosya_baslik)
        yazilar.addWidget(self.dosya_detay)
        bs.addLayout(yazilar, 1)
        sec = Buton("Dosya Seç…")
        sec.clicked.connect(self.dosya_sec)
        bs.addWidget(sec)
        self.birak.yer.addStretch()
        self.birak.yer.addLayout(bs)
        self.birak.yer.addStretch()
        ust.addWidget(self.birak, 6)

        ayar = CamKart(MOR, 20)
        ayar.yer.addWidget(ust_baslik("Ayarlar"))
        ss = QHBoxLayout()
        ss.setSpacing(10)
        ss.addWidget(etiket("Metin sütunu", 13, SOLUK))
        self.sutun = QComboBox()
        self.sutun.setFont(yazi(13))
        self.sutun.setEnabled(False)
        ss.addWidget(self.sutun, 1)
        ayar.yer.addLayout(ss)
        self.esik = EsikSecici(esik)
        self.esik.degisti.connect(lambda _: self.esik_degisti())
        ayar.yer.addWidget(self.esik)
        ds = QHBoxLayout()
        ds.setSpacing(8)
        self.calistir_btn = Buton("Toplu Analiz Et", "birincil")
        self.calistir_btn.clicked.connect(self.calistir)
        self.iptal_btn = Buton("İptal")
        self.iptal_btn.clicked.connect(self.iptal_et)
        self.kaydet_btn = Buton("Sonuçları Kaydet")
        self.kaydet_btn.clicked.connect(self.kaydet)
        for b in (self.calistir_btn, self.iptal_btn, self.kaydet_btn):
            b.setEnabled(False)
            ds.addWidget(b, 3 if b is self.calistir_btn else 2)
        ayar.yer.addLayout(ds)
        ust.addWidget(ayar, 5)
        ana.addLayout(ust)

        # 2) Özet kartları
        ozet = QHBoxLayout()
        ozet.setSpacing(14)
        self.k_toplam = OzetKarti("İşlenen satır", INDIGO)
        self.k_otomatik = OzetKarti("Otomatik kabul", ZUMRUT, sayi_rengi=ZUMRUT)
        self.k_manuel = OzetKarti("Manuel kontrol", ALTIN, sayi_rengi=ALTIN)
        self.k_guven = OzetKarti("Ortalama güven", MOR)
        self.ozet_kartlari = (self.k_toplam, self.k_otomatik, self.k_manuel, self.k_guven)
        for k in self.ozet_kartlari:
            k.setFixedHeight(104)
            ozet.addWidget(k)
        ana.addLayout(ozet)

        # 3) Sonuç tablosu
        sk = CamKart(INDIGO, 20)
        fs = QHBoxLayout()
        fs.setSpacing(14)
        fs.addWidget(ust_baslik("Sonuçlar"))
        self.gorunen = etiket("henüz analiz yapılmadı", 12, SILIK)
        fs.addWidget(self.gorunen)
        fs.addStretch()
        self.yalniz_manuel = Anahtar("Yalnızca manuel kontrol")
        self.yalniz_manuel.toggled.connect(self.tabloyu_guncelle)
        fs.addWidget(self.yalniz_manuel)
        self.ara = QLineEdit()
        self.ara.setFont(yazi(13))
        self.ara.setPlaceholderText("Sonuçlarda ara…")
        self.ara.setClearButtonEnabled(True)
        self.ara.setFixedWidth(260)
        self.ara.textChanged.connect(self.tabloyu_guncelle)
        fs.addWidget(self.ara)
        sk.yer.addLayout(fs)
        self.model = PandasModel()
        self.tablo = QTableView()
        self.tablo.setModel(self.model)
        tablo_hazirla(self.tablo, 34)
        self.tablo.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tablo.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tablo.horizontalHeader().setDefaultSectionSize(138)
        self.tablo.setMinimumHeight(220)
        self.tablo.doubleClicked.connect(self.satira_cift_tik)
        iskelet = QFrame()                               # analiz sürerken: parıldayan satırlar
        iskelet.setObjectName("oyuk")
        iskelet.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Ignored)
        iy = QVBoxLayout(iskelet)
        iy.setContentsMargins(12, 10, 12, 10)
        satirlar = Iskelet.tablo(9)
        satirlar.setMinimumHeight(0)
        satirlar.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Ignored)
        iy.addWidget(satirlar, 1)
        self.tablo_yigini = QStackedWidget()
        self.tablo_yigini.addWidget(BosDurum(
            "yukle", "Henüz sonuç yok", "Bir CSV dosyası yükleyip “Toplu Analiz Et” düğmesine "
            "basın; her başlığın alanları burada listelenir."))
        self.tablo_yigini.addWidget(self.tablo)
        self.tablo_yigini.addWidget(iskelet)
        self.eslesme_yok = BosDurum("ara", "Eşleşen satır yok",
                                    "Arama metnini veya “Yalnızca manuel kontrol” süzgecini "
                                    "değiştirerek tekrar deneyin.", ALTIN)
        self.tablo_yigini.addWidget(self.eslesme_yok)
        sk.yer.addWidget(self.tablo_yigini, 1)
        self.ilerleme = IlerlemeCizgisi()
        sk.yer.addWidget(self.ilerleme)
        sk.yer.addWidget(etiket("Altın tonlu satırlar: güveni eşiğin altında kalan başlıklar. "
                                "Bir satıra çift tıklayınca ayrıntısı Tekli Analiz'de açılır.",
                                12, SILIK))
        ana.addWidget(sk, 1)

    def durum(self, mesaj, sure=0):
        self.window().durum_goster(mesaj, sure)

    # ---- sürükle-bırak
    def dragEnterEvent(self, olay):
        if olay.mimeData().hasUrls():
            self.birak.odakla(True)
            olay.acceptProposedAction()

    def dragLeaveEvent(self, olay):
        self.birak.odakla(False)

    def dropEvent(self, olay):
        self.birak.odakla(False)
        adresler = olay.mimeData().urls()
        if adresler and adresler[0].isLocalFile():
            self.dosya_yukle(adresler[0].toLocalFile())

    # ---- dosya
    def dosya_sec(self):
        yol, _ = QFileDialog.getOpenFileName(
            self, "Ürün metinleri dosyasını seçin", str(KOK / "data"),
            "CSV dosyaları (*.csv *.txt);;Excel dosyaları (*.xlsx *.xls);;Tüm dosyalar (*)")
        if yol:
            self.dosya_yukle(yol)

    def dosya_yukle(self, yol):
        if self.thread is not None and self.thread.isRunning():
            uyari(self, "İşlem sürüyor", "Yeni dosya yüklemeden önce süren analizin bitmesini "
                                         "bekleyin veya iptal edin.")
            return
        try:
            df = dosya_oku(yol)
        except ValueError as e:
            hata(self, "Dosya okunamadı", str(e))
            return
        self.girdi_df, self.sonuc_df = df, None
        self.model.set_df(df.head(200))
        self.tablo_yigini.setCurrentWidget(self.tablo)
        self.tablo.setColumnWidth(0, 560)              # önizlemede metin okunabilsin
        self.kaydet_btn.setEnabled(False)
        self.ilerleme.ayarla(0.0)
        for k in (self.k_toplam, self.k_otomatik, self.k_manuel, self.k_guven):
            k.yaz("—", "")
        self.dosya_baslik.setText(Path(yol).name)
        self.dosya_detay.setText(f"{len(df)} satır · {len(df.columns)} sütun · metin sütununu "
                                 "kontrol edip analizi başlatın")
        self.sutun.clear()
        self.sutun.addItems(list(df.columns))
        self.sutun.setEnabled(True)
        self.calistir_btn.setEnabled(True)
        self.gorunen.setText("önizleme · ilk 200 satır")

        # Sütun kontrolü
        kucuk = {c.lower(): c for c in df.columns}
        bulunan = next((kucuk[a] for a in METIN_SUTUN_ADAYLARI if a in kucuk), None)
        if bulunan:
            self.sutun.setCurrentText(bulunan)
            self.durum(f"“{bulunan}” sütunu metin sütunu olarak seçildi.", 5000)
            bildirim(self.window(), "bilgi", "Dosya yüklendi",
                     f"{Path(yol).name} · {len(df)} satır · metin sütunu: {bulunan}")
        else:
            self.sutun.setCurrentIndex(-1)
            uyari(self, "Metin sütunu bulunamadı",
                  "Dosyada 'metin' adlı bir sütun yok.\n\nBulunan sütunlar: "
                  + ", ".join(df.columns[:15])
                  + "\n\nÜrün başlıklarının bulunduğu sütunu “Metin sütunu” listesinden "
                    "seçin. Böyle bir sütun yoksa doğru dosyayı yükleyin.")

    # ---- analiz
    def calistir(self):
        if self.girdi_df is None:
            uyari(self, "Dosya yok", "Önce bir dosya seçin.")
            return
        sutun = self.sutun.currentText()
        if not sutun:
            uyari(self, "Sütun seçilmedi", "Lütfen ürün metinlerinin olduğu sütunu seçin.")
            return
        degerler = self.girdi_df[sutun].fillna("").astype(str).str.strip()
        dolu = degerler[degerler != ""]
        if dolu.empty:
            uyari(self, "Sütun boş", f"“{sutun}” sütununda hiç metin yok.")
            return
        if dolu.map(lambda s: any(c.isalpha() for c in s)).mean() < 0.5:
            uyari(self, "Yanlış sütun",
                  f"“{sutun}” sütunundaki değerlerin çoğu metin değil (sayı veya kod gibi "
                  "görünüyor). Ürün başlıklarının olduğu sütunu seçin.")
            return
        self.bos_sayisi = int((degerler == "").sum())
        self.calistir_btn.setEnabled(False)
        self.kaydet_btn.setEnabled(False)
        self.iptal_btn.setEnabled(True)
        self.ilerleme.ayarla(0.0)
        self.durum("Toplu analiz sürüyor…")
        self.tablo_yigini.setCurrentIndex(2)
        for k in self.ozet_kartlari:
            k.yukleniyor(True)

        self.thread = QThread()
        self.isci = TopluIsci(degerler.tolist(), self.esik.deger())
        self.isci.moveToThread(self.thread)
        self.thread.started.connect(self.isci.calistir)
        self.isci.ilerleme.connect(self.ilerleme_guncelle)
        self.isci.bitti.connect(self.bitti)   # arayüz yalnızca ana iş parçacığında güncellenir
        self.isci.hata.connect(self.is_hatasi)
        self.isci.bitti.connect(self.thread.quit)
        self.isci.hata.connect(self.thread.quit)
        self.thread.start()

    def iptal_et(self):
        if self.isci is not None:
            self.isci.iptal = True
            self.durum("İptal ediliyor…")

    def ilerleme_guncelle(self, yapilan, toplam):
        self.ilerleme.ayarla(yapilan / toplam)
        self.durum(f"Toplu analiz sürüyor… {yapilan}/{toplam}")

    def is_hatasi(self, mesaj):
        self.calistir_btn.setEnabled(True)
        self.iptal_btn.setEnabled(False)
        for k in self.ozet_kartlari:
            k.yukleniyor(False)
        self.tablo_yigini.setCurrentWidget(self.tablo)
        self.durum("Toplu analiz başarısız oldu.", 5000)
        hata(self, "Toplu analiz yapılamadı", mesaj)

    def bitti(self, df):
        self.sonuc_df = df
        self.calistir_btn.setEnabled(True)
        self.iptal_btn.setEnabled(False)
        self.kaydet_btn.setEnabled(len(df) > 0)
        for k in self.ozet_kartlari:
            k.yukleniyor(False)
        self.ozeti_guncelle(canli=True)
        self.tabloyu_guncelle()
        if self.isci.iptal:
            self.durum(f"İptal edildi: {len(df)} satır işlendi.", 8000)
            bildirim(self.window(), "bilgi", "Toplu analiz iptal edildi",
                     f"İptalden önce {len(df)} satır işlendi.")
            return
        ek = (f" {self.bos_sayisi} satır boştu; bu satırlar manuel kontrole ayrıldı."
              if self.bos_sayisi else "")
        self.durum(f"Tamamlandı: {len(df)} satır işlendi.{ek}", 8000)
        manuel = int((df["manuel_kontrol"] == "Evet").sum())
        bildirim(self.window(), "basari", "Toplu analiz tamamlandı",
                 f"{len(df)} satır işlendi · {manuel} satırda manuel kontrol önerilir")

    def esik_degisti(self):
        """Eşik değişince modeli yeniden çalıştırmadan manuel kontrol sütununu günceller."""
        if self.sonuc_df is not None:
            self.sonuc_df["manuel_kontrol"] = (
                self.sonuc_df["guven"] < self.esik.deger()).map({True: "Evet", False: "Hayır"})
            self.ozeti_guncelle(canli=False)
            self.tabloyu_guncelle()

    def ozeti_guncelle(self, canli):
        df = self.sonuc_df
        toplam = len(df)
        manuel = int((df["manuel_kontrol"] == "Evet").sum())

        def pay(n):
            return f"%{100 * n / toplam:.0f}" if toplam else ""

        ortalama = float(df["guven"].mean()) if toplam else 0.0
        degerler = [(self.k_toplam, toplam, tam_sayi, f"eşik {tr(self.esik.deger(), 2)}"),
                    (self.k_otomatik, toplam - manuel, tam_sayi, pay(toplam - manuel)),
                    (self.k_manuel, manuel, tam_sayi, pay(manuel)),
                    (self.k_guven, ortalama, lambda v: tr(v, 2), "0 ile 1 arasında")]
        for kart, hedef, bicim, alt in degerler:
            if canli:
                kart.say(hedef, bicim, alt)
            else:
                kart.yaz(bicim(hedef), alt)

    def tabloyu_guncelle(self):
        if self.sonuc_df is None:
            return
        df = self.sonuc_df
        if self.yalniz_manuel.isChecked():
            df = df[df["manuel_kontrol"] == "Evet"]
        aranan = self.ara.text().strip().lower()
        if aranan and not df.empty:
            birlesik = df.drop(columns=["varliklar_json"]).astype(str).agg(" ".join, axis=1)
            df = df[birlesik.str.lower().str.contains(aranan, regex=False)]
        # Ekranda güven sütunları metnin hemen yanında dursun (kaydedilen dosyanın sırası değişmez)
        self.model.set_df(df[["metin", "guven", "manuel_kontrol", *ETIKETLER]])
        self.tablo_yigini.setCurrentWidget(self.tablo if len(df) else self.eslesme_yok)
        for sutun, genislik in ((0, 350), (1, 84), (2, 150)):
            self.tablo.setColumnWidth(sutun, genislik)
        self.gorunen.setText(f"{len(df)} / {len(self.sonuc_df)} satır gösteriliyor")

    def satira_cift_tik(self, index):
        if self.sonuc_df is not None and "metin" in self.model.df.columns:
            metin = str(self.model.df.at[index.row(), "metin"])
            if metin:
                self.satir_secildi.emit(metin)

    def kaydet(self):
        if self.sonuc_df is None or self.sonuc_df.empty:
            uyari(self, "Kaydedilecek sonuç yok", "Önce toplu analizi çalıştırın.")
            return
        yol, _ = QFileDialog.getSaveFileName(self, "Sonuçları kaydet",
                                             str(KOK / "sonuclar.csv"), "CSV dosyası (*.csv)")
        if not yol:
            return
        if not yol.lower().endswith(".csv"):
            yol += ".csv"
        try:
            self.sonuc_df.to_csv(yol, index=False, encoding="utf-8-sig")
        except PermissionError:
            hata(self, "Kaydedilemedi", "Dosyaya yazma izni yok. Dosya başka bir programda "
                 "(ör. Excel) açık olabilir; kapatıp tekrar deneyin.")
            return
        except OSError as e:
            hata(self, "Kaydedilemedi", f"Dosya kaydedilemedi: {e}")
            return
        self.durum(f"Sonuçlar kaydedildi: {yol}", 8000)
        bildirim(self.window(), "basari", "Sonuçlar kaydedildi",
                 f"{len(self.sonuc_df)} satır · {Path(yol).name}")


# ---------------------------------------------------------------- sekme 3
class ModelBilgisi(Sayfa):
    GRAFIKLER = [("Karışıklık matrisi", "karisiklik_matrisi_test.png"),
                 ("Güven eşiği", "esik_analizi.png"), ("Veri dağılımı", "veri_dagilimi.png")]
    YONTEMLER = [
        ("Temel yöntem · kural tabanlı", ACIK,
         "Eğitim kümesinden çıkarılan marka ve renk sözlüğü ile ölçü/beden için düzenli "
         "ifadeler. Diğer türler için kural yoktur; güven puanı üretmez."),
        ("Yapay zekâ yöntemi · CRF", INDIGO,
         "sklearn-crfsuite. Kelime özellikleri: küçük hali, son üç harf, büyük harf, rakam, "
         "konum, önceki/sonraki kelime. c1/c2 doğrulama kümesinde seçildi."),
        ("Değerlendirme", ZUMRUT,
         "seqeval ile varlık düzeyinde precision, recall ve F1. Değerler, yalnızca bir kez "
         "kullanılan test kümesine aittir. Güven puanı CRF'in etiket olasılığıdır."),
    ]

    def __init__(self, metrikler, gercekci):
        super().__init__()
        ana = QVBoxLayout(self)
        ana.setContentsMargins(0, 0, 0, 0)
        ana.setSpacing(14)
        if metrikler is None:
            bos = CamKart(ALTIN, 20, 28)
            bos.yer.addWidget(etiket("Sonuç dosyası bulunamadı", 18, METIN, 600, -0.3))
            bos.yer.addWidget(etiket("results/metrics.json yok. Terminalde 'python train.py' "
                                     "komutunu çalıştırıp uygulamayı yeniden açın.", 13, SOLUK))
            ana.addWidget(bos)
            ana.addStretch()
            return

        v, test = metrikler["veri"], metrikler["test"]
        crf, kural = test["crf"]["micro avg"], test["kural"]["micro avg"]

        # 1) Üst sıra: büyük sonuç kartı + dört küçük kart
        ust = QHBoxLayout()
        ust.setSpacing(14)
        ana_kart = OzetKarti("CRF · mikro F1 · test kümesi", INDIGO, 58)
        ana_kart.say(crf["f1-score"], tr,
                     f"precision {tr(crf['precision'])}  ·  recall {tr(crf['recall'])}  ·  "
                     f"makro F1 {tr(test['crf']['macro avg']['f1-score'])}")
        fark = etiket(f"▲  {tr(crf['f1-score'] - kural['f1-score'])}  temel yönteme göre", 12,
                      ZUMRUT, 600)
        fark.setStyleSheet(f"color:{ZUMRUT}; background:{qrgba(ZUMRUT, .12)}; padding:5px 11px;"
                           f"border:1px solid {qrgba(ZUMRUT, .32)}; border-radius:12px;")
        ana_kart.yer.insertWidget(3, fark, 0, Qt.AlignLeft)
        ust.addWidget(ana_kart, 5)
        izgara = QGridLayout()
        izgara.setSpacing(14)
        k1 = OzetKarti("Kural tabanlı · mikro F1", ACIK, 26)
        k1.say(kural["f1-score"], tr, f"makro F1 {tr(test['kural']['macro avg']['f1-score'])}")
        k2 = OzetKarti("Gerçekçi başlıklar · F1", ALTIN, 26, ALTIN)
        if gercekci:
            k2.say(gercekci["crf"]["TOPLAM"]["f1"], tr,
                   f"elle yazılmış {gercekci['baslik_sayisi']} başlık")
        else:
            k2.yaz("—", "notebooks/gercekci_test.py çalıştırılmadı")
        k3 = OzetKarti("Veri · tekrarsız kayıt", MOR, 26)
        k3.say(v["tekrarsiz_kayit"], tam_sayi,
               f"{v['ham_kayit']} kayıttan · {v['egitim']} / {v['dogrulama']} / {v['test']}")
        k4 = OzetKarti("Eğitim tarihi", ZUMRUT, 26)
        k4.yaz(metrikler.get("egitim_tarihi", "—")[:10],
               f"c1 {metrikler['crf_secilen']['c1']} · c2 {metrikler['crf_secilen']['c2']} · "
               f"eşik {metrikler.get('esik', {}).get('onerilen', '—')}")
        for i, k in enumerate((k1, k2, k3, k4)):
            izgara.addWidget(k, i // 2, i % 2)
        ust.addLayout(izgara, 7)
        ana.addLayout(ust)

        # 2) Orta sıra: tablo + grafikler
        orta = QHBoxLayout()
        orta.setSpacing(14)
        tk = CamKart(INDIGO, 20)
        tk.yer.addWidget(ust_baslik("Test sonuçları · temel yöntem ve CRF yan yana"))
        satirlar = ETIKETLER + ["micro avg", "macro avg"]
        tablo = QTableWidget(len(satirlar), 8)
        tablo.setHorizontalHeaderLabels(["TÜR", "KURAL P", "KURAL R", "KURAL F1",
                                         "CRF P", "CRF R", "CRF F1", "ADET"])
        tablo_hazirla(tablo, 30)
        tablo.setSelectionMode(QAbstractItemView.NoSelection)
        tablo.setFocusPolicy(Qt.NoFocus)
        tablo.setMinimumHeight(30 * len(satirlar) + 40)
        for i, ad in enumerate(satirlar):
            ortalama_adi = {"micro avg": "Mikro ortalama", "macro avg": "Makro ortalama"}
            ilk = QTableWidgetItem("  " + ETIKET_TR.get(ad, ortalama_adi.get(ad)))
            ilk.setFont(yazi(13, 600))
            ilk.setForeground(QColor(RENKLER.get(ad, METIN)))
            tablo.setItem(i, 0, ilk)
            sutun = 1
            for yontem in ("kural", "crf"):
                for olcut in ("precision", "recall", "f1-score"):
                    deger = test[yontem].get(ad, {}).get(olcut, 0.0)
                    oge = QTableWidgetItem(tr(deger))
                    oge.setTextAlignment(Qt.AlignCenter)
                    oge.setForeground(QColor(SOLUK if deger else SILIK))
                    if olcut == "f1-score" and deger:
                        c = ZUMRUT if deger >= 0.85 else ALTIN if deger >= 0.6 else GUL
                        oge.setFont(yazi(13, 600))
                        oge.setForeground(QColor(c))
                        oge.setBackground(renk(c, 0.10))
                    tablo.setItem(i, sutun, oge)
                    sutun += 1
            adet = QTableWidgetItem(str(int(test["crf"].get(ad, {}).get("support", 0))))
            adet.setTextAlignment(Qt.AlignCenter)
            adet.setForeground(QColor(SILIK))
            tablo.setItem(i, 7, adet)
        tablo.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tablo.horizontalHeader().setSectionResizeMode(0, QHeaderView.Fixed)
        tablo.setColumnWidth(0, 140)
        tk.yer.addWidget(tablo, 1)
        orta.addWidget(tk, 6)

        gk = CamKart(MOR, 20)
        gust = QHBoxLayout()
        gust.addWidget(ust_baslik("Grafikler"))
        gust.addStretch()
        secici = Sekmeler(["Etiket F1"] + [ad for ad, _ in self.GRAFIKLER], 12, 34)
        gust.addWidget(secici)
        gk.yer.addLayout(gust)
        yigin = QStackedWidget()
        yigin.addWidget(CubukGrafik([
            (ETIKET_TR[t], test["kural"].get(t, {}).get("f1-score", 0.0),
             test["crf"].get(t, {}).get("f1-score", 0.0), RENKLER[t]) for t in ETIKETLER]))
        for _, dosya in self.GRAFIKLER:
            yigin.addWidget(OlcekliResim(RESULTS / dosya))
        secici.degisti.connect(yigin.setCurrentIndex)
        gk.yer.addWidget(yigin, 1)
        orta.addWidget(gk, 5)
        ana.addLayout(orta, 1)

        # 3) Yöntem açıklamaları
        yk = CamKart(ALTIN, 20)
        ys = QHBoxLayout()
        ys.setSpacing(26)
        for baslik, c, aciklama in self.YONTEMLER:
            sutun_yer = QVBoxLayout()
            sutun_yer.setSpacing(5)
            sutun_yer.addWidget(ust_baslik(baslik, c if c != ACIK else SOLUK))
            sutun_yer.addWidget(etiket(aciklama, 12, SOLUK, sar=True))
            sutun_yer.addStretch()
            ys.addLayout(sutun_yer, 1)
        yk.yer.addLayout(ys)
        ana.addWidget(yk)


# ---------------------------------------------------------------- sekme 4
class Hakkinda(Sayfa):
    SINIRLILIKLAR = [
        "Sentetik veride elde edilen başarı, gerçek pazaryeri başlıklarında aynı başarının elde "
        "edileceğini göstermez; elle yazılmış gerçekçi başlıklarda başarı belirgin biçimde düşer.",
        "Veri setinde bulunmayan ürün türlerinde (ör. fritöz, oyuncak) model, tanımadığı "
        "kelimeleri tek bir varlıkta birleştirme eğilimindedir.",
        "Veri setinde etiket hataları ve tutarsızlıklar vardır; aynı ifade bir kayıtta özellik, "
        "başka kayıtta ürün türü olarak etiketlenmiştir.",
        "Model kelime düzeyinde çalışır; “Şampuanı” gibi bir kelimenin yalnızca bir bölümünü "
        "etiketleyemez.",
        "Güven eşiği sentetik veride seçilmiştir; gerçek başlıklarda yeniden ayarlanmalıdır.",
        "En zayıf tür “Özellik” türüdür; tanımı bulanık ve örnek sayısı azdır.",
        "Uygulama hiçbir şirketin gerçek sistemiyle bütünleşik değildir; internetsiz çalışır ve "
        "bulut yapay zekâ servisi kullanmaz.",
    ]

    def __init__(self, metrikler):
        super().__init__()
        veri = (metrikler or {}).get("veri", {})
        ana = QHBoxLayout(self)
        ana.setContentsMargins(0, 0, 0, 0)
        ana.setSpacing(14)

        sol = CamKart(INDIGO, 20, 26)
        sol.yer.setSpacing(12)
        sol.yer.addWidget(Simge("logo", 46))
        sol.yer.addWidget(etiket(UYGULAMA_ADI, 24, METIN, 600, -0.7, sar=True))
        sol.yer.addWidget(etiket("Yapay Zekâ Uygulamaları dönem projesi · Proje 02 · Varlık "
                                 "tanıma (dizi etiketleme)", 13, SOLUK, sar=True))
        sol.yer.addWidget(etiket(
            "Türkçe ürün başlığındaki bilgileri ayrı alanlara ayırır; her varlığın türünü, "
            "metindeki yerini ve güven puanını JSON ve tablo olarak verir. Amaç, katalogdaki boş "
            "kalan alanların doldurulmasına yardım etmektir.", 14, METIN, sar=True))
        sol.yer.addSpacing(6)
        bag = ("https://huggingface.co/datasets/gururaser/turkish-ecommerce-ner-dataset")
        satirlar = [
            ("Veri kaynağı", f'<a href="{bag}" style="color:#A5B0FF; text-decoration:none;">'
                             "gururaser/turkish-ecommerce-ner-dataset</a> · Hugging Face"),
            ("Lisans", "MIT · ticari kullanım kısıtı yok"),
            ("Veri türü", f'<span style="color:{ALTIN};">Sentetik</span> · bir dil modeliyle '
                          "(DeepSeek, NVIDIA NeMo Data Designer) üretilmiştir"),
            ("Boyut", f"{veri.get('ham_kayit', 1700)} kayıt · tekrarsız "
                      f"{veri.get('tekrarsiz_kayit', '—')} · 8 etiket türü"),
            ("Model", "CRF (sklearn-crfsuite) · bu bilgisayarda eğitildi · eğitim tarihi "
                      f"{(metrikler or {}).get('egitim_tarihi', '—')}"),
        ]
        for baslik, deger in satirlar:
            satir = QHBoxLayout()
            satir.setSpacing(14)
            b = ust_baslik(baslik)
            b.setFixedWidth(104)
            d = etiket(deger, 13, METIN, sar=True)
            d.setOpenExternalLinks(True)
            satir.addWidget(b, 0, Qt.AlignTop)
            satir.addWidget(d, 1)
            sol.yer.addLayout(satir)
        sol.yer.addStretch()
        rozetler = QHBoxLayout()
        rozetler.setSpacing(8)
        for metin in ("Çevrimdışı çalışır", "GPU gerekmez", "Bulut servisi yok"):
            rozetler.addWidget(rozet(metin, ZUMRUT))
        rozetler.addStretch()
        sol.yer.addLayout(rozetler)
        ana.addWidget(sol, 5)

        sag = QVBoxLayout()
        sag.setSpacing(14)
        ek = CamKart(MOR, 20)
        ek.yer.addWidget(ust_baslik("Etiket türleri · veri setindeki varlık sayıları"))
        akis = AkisKutusu(8)
        sayilar = veri.get("etiket_sayilari", {})
        for tur in ETIKETLER:
            akis.ekle(tur_rozeti(tur, f"&nbsp;&nbsp;{sayilar[tur]}" if tur in sayilar else ""))
        ek.yer.addWidget(akis)
        sag.addWidget(ek)
        sk = CamKart(ALTIN, 20)
        sk.yer.setSpacing(9)
        sk.yer.addWidget(ust_baslik("Bilinen sınırlılıklar"))
        for i, madde in enumerate(self.SINIRLILIKLAR, 1):
            satir = QHBoxLayout()
            satir.setSpacing(12)
            satir.addWidget(etiket(f"{i:02d}", 11, ALTIN, 600, 0.6), 0, Qt.AlignTop)
            satir.addWidget(etiket(madde, 13, SOLUK, sar=True), 1)
            sk.yer.addLayout(satir)
        sk.yer.addStretch()
        sag.addWidget(sk, 1)
        ana.addLayout(sag, 6)


# ---------------------------------------------------------------- ana pencere
class AnaPencere(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(UYGULAMA_ADI)
        self.resize(1320, 900)
        self.setMinimumSize(1060, 700)
        metrikler = json_oku("metrics.json")
        gercekci = json_oku("gercekci_test_metrikleri.json")
        esik = (metrikler or {}).get("esik", {}).get("onerilen", VARSAYILAN_ESIK)
        try:
            load_model()
            model_hatasi = None
        except Exception as e:
            model_hatasi = str(e)

        self.zemin = zemin = Zemin()
        ml = QVBoxLayout(zemin)
        ml.setContentsMargins(24, 18, 24, 18)
        ml.setSpacing(14)

        # Üst şerit: logo, başlık, durum rozetleri
        ust = QHBoxLayout()
        ust.setSpacing(14)
        self.ust_ogeler = [Simge("logo", 40)]
        ust.addWidget(self.ust_ogeler[0])
        yazilar = QVBoxLayout()
        yazilar.setSpacing(1)
        yazilar.addWidget(etiket(UYGULAMA_ADI, 18, METIN, 600, -0.5))
        yazilar.addWidget(etiket("Türkçe ürün başlıkları için varlık tanıma", 12, SOLUK))
        ust.addLayout(yazilar)
        ust.addStretch()
        rozetler = [rozet("Model yüklenemedi", GUL) if model_hatasi
                    else rozet("Model hazır", ZUMRUT)]
        if metrikler:
            rozetler.append(rozet(
                f"Test F1 {tr(metrikler['test']['crf']['micro avg']['f1-score'])}"))
        rozetler += [rozet("CRF"), rozet("Çevrimdışı")]
        for r in rozetler:
            ust.addWidget(r)
        self.ust_ogeler += [yazilar.itemAt(i).widget() for i in range(yazilar.count())]
        self.ust_ogeler += rozetler
        ml.addLayout(ust)

        # Gezinme: sekmeler + durum mesajı
        gez = QHBoxLayout()
        self.sekmeler = Sekmeler(["Tekli Analiz", "Toplu İşlem", "Model Bilgisi", "Hakkında"])
        self.durum_etiket = etiket("Hazır", 12, SILIK, duz=True)
        gez.addWidget(self.sekmeler)
        gez.addStretch()
        gez.addWidget(self.durum_etiket)
        ml.addLayout(gez)
        self._durum_sayaci = QTimer(self)
        self._durum_sayaci.setSingleShot(True)
        self._durum_sayaci.timeout.connect(lambda: self.durum_etiket.setText("Hazır"))

        self.tekli = TekliAnaliz(esik)
        self.toplu = TopluIslem(esik)
        self.yigin = QStackedWidget()
        for sayfa in (self.tekli, self.toplu, ModelBilgisi(metrikler, gercekci),
                      Hakkinda(metrikler)):
            self.yigin.addWidget(kaydirilabilir(sayfa))
        self.koreografi = GirisKoreografisi(self.yigin, zemin)
        self.sekmeler.degisti.connect(self.sayfa_degistir)
        self.toplu.satir_secildi.connect(self.tekli_analize_gonder)
        ml.addWidget(self.yigin, 1)
        self.setCentralWidget(zemin)

        self.model_hatasi = model_hatasi
        self._acildi = False
        if not model_hatasi:
            self.tekli.yukleniyor()                 # ilk sonuç gelene kadar iskelet görünür
        self.tekli.giris.setFocus()

    def showEvent(self, olay):
        """İlk açılışta üst şerit ve kartlar sırayla, hafifçe yukarı süzülerek belirir."""
        super().showEvent(olay)
        if self._acildi:
            return
        self._acildi = True
        for i, w in enumerate(self.ust_ogeler + [self.sekmeler, self.durum_etiket]):
            belirt(w, 40 * i, 500)
        QTimer.singleShot(80, lambda: self.koreografi.oynat(self.yigin.currentWidget()))
        if self.model_hatasi:
            self.durum_goster("Model yüklenemedi!")
            QTimer.singleShot(700, lambda: hata(self, "Model yüklenemedi", self.model_hatasi))
        else:                                       # giriş bitince bir örnekle dolsun
            QTimer.singleShot(1100, lambda: self.tekli.metni_analiz_et(ORNEKLER[0][1]))

    def sayfa_degistir(self, i):
        self.yigin.setCurrentIndex(i)
        self.zemin.sahne(i)
        self.koreografi.oynat(self.yigin.currentWidget())

    def durum_goster(self, mesaj, sure=0):
        """Sağ üstteki durum satırına mesaj yazar; süre verilirse sonra 'Hazır'a döner."""
        self.durum_etiket.setText(mesaj)
        self._durum_sayaci.stop()
        if sure:
            self._durum_sayaci.start(sure)

    def tekli_analize_gonder(self, metin):
        self.tekli.metni_analiz_et(metin)          # önce içerik dolsun, sonra sayfa açılsın
        self.sekmeler.sec(0)

    def closeEvent(self, olay):
        """Süren bir toplu işlem varsa kapatmadan önce düzgünce durdurur."""
        if self.toplu.thread is not None and self.toplu.thread.isRunning():
            self.toplu.iptal_et()
            self.toplu.thread.quit()
            self.toplu.thread.wait(3000)
        super().closeEvent(olay)


def uygulamayi_hazirla(app):
    """Koyu tema: stil, renk paleti, yazı tipi ve stil sayfası."""
    app.setApplicationName(UYGULAMA_ADI)
    app.setStyle("Fusion")                       # Windows, macOS ve Linux'ta aynı görünüm
    try:                                         # pencere başlığı da koyu olsun (Qt 6.8+)
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    except Exception:
        pass
    palet = QPalette()
    for rol, kod in [
        (QPalette.Window, ZEMIN_ALT), (QPalette.WindowText, METIN), (QPalette.Base, OYUK),
        (QPalette.AlternateBase, "#10131B"), (QPalette.Text, METIN), (QPalette.Button, "#161922"),
        (QPalette.ButtonText, METIN), (QPalette.Highlight, INDIGO),
        (QPalette.HighlightedText, ACIK), (QPalette.ToolTipBase, "#171A24"),
        (QPalette.ToolTipText, METIN), (QPalette.PlaceholderText, SILIK),
    ]:
        palet.setColor(rol, QColor(kod))
    app.setPalette(palet)
    app.setFont(yazi(14))
    app.setStyleSheet(STIL)


def run():
    app = QApplication(sys.argv)
    uygulamayi_hazirla(app)
    pencere = AnaPencere()

    def beklenmeyen_hata(tip, deger, iz):
        """Beklenmeyen bir hata olursa uygulama kapanmasın, kullanıcıya gösterilsin."""
        traceback.print_exception(tip, deger, iz)
        hata(pencere, "Beklenmeyen hata",
             f"Bir hata oluştu, ancak uygulama çalışmaya devam ediyor.\n\n{deger}")

    sys.excepthook = beklenmeyen_hata
    pencere.show()
    sys.exit(app.exec())
