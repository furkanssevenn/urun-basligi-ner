"""CRF özellikleri ve arayüzden bağımsız tahmin fonksiyonları."""
import json
from pathlib import Path

import joblib
import pandas as pd

from src.data import tokenize, tr_lower
from src.rules import rule_tag

KOK = Path(__file__).resolve().parent.parent
MODEL_FILE = KOK / "models" / "crf_model.joblib"
SOZLUK_FILE = KOK / "models" / "kural_sozlugu.joblib"
ETIKETLER = ["BRAND", "MODEL", "CATEGORY", "COLOR", "SIZE_VARIANT",
             "GENDER_TARGET", "MATERIAL", "SPECIFICATION"]
ETIKET_TR = {
    "BRAND": "Marka", "MODEL": "Model", "CATEGORY": "Ürün türü", "COLOR": "Renk",
    "SIZE_VARIANT": "Beden / Ölçü", "GENDER_TARGET": "Hedef kitle",
    "MATERIAL": "Malzeme", "SPECIFICATION": "Özellik",
}
VARSAYILAN_ESIK = 0.80   # train.py doğrulama kümesinde öneri üretir; arayüzde değiştirilebilir
_model = None
_sozluk = None


def word_features(kelimeler, i):
    """i. kelime için CRF'in kullanacağı özellikler."""
    k = kelimeler[i]
    kucuk = tr_lower(k)
    oz = {
        "bias": 1.0,
        "kucuk": kucuk,                                # kelimenin küçük harfli hali
        "son3": kucuk[-3:],                            # son üç harf (ek bilgisi)
        "buyuk_basliyor": k[0].isupper(),
        "tamami_buyuk": k.isupper(),
        "rakam_var": any(c.isdigit() for c in k),
        "tamami_rakam": k.isdigit(),
        "ilk_kelime": i == 0,
        "son_kelime": i == len(kelimeler) - 1,
    }
    if i > 0:
        onceki = kelimeler[i - 1]
        oz["-1:kucuk"] = tr_lower(onceki)
        oz["-1:buyuk_basliyor"] = onceki[0].isupper()
        oz["-1:rakam_var"] = any(c.isdigit() for c in onceki)
    if i < len(kelimeler) - 1:
        sonraki = kelimeler[i + 1]
        oz["+1:kucuk"] = tr_lower(sonraki)
        oz["+1:buyuk_basliyor"] = sonraki[0].isupper()
        oz["+1:rakam_var"] = any(c.isdigit() for c in sonraki)
    return oz


def sentence_features(kelimeler):
    return [word_features(kelimeler, i) for i in range(len(kelimeler))]


def load_model():
    """Kaydedilmiş modeli bir kez yükler, sonra bellekten kullanır."""
    global _model
    if _model is None:
        if not MODEL_FILE.exists():
            raise FileNotFoundError(
                "Model dosyası bulunamadı. Önce 'python train.py' çalıştırın.")
        _model = joblib.load(MODEL_FILE)
    return _model


def tag_with_confidence(kelimeler):
    """Her kelime için (etiket, güven) döndürür. Güven = CRF'in o etikete verdiği olasılık."""
    crf = load_model()
    oz = sentence_features(kelimeler)
    etiketler = crf.predict_single(oz)
    marjinal = crf.predict_marginals_single(oz)   # her kelime için {etiket: olasılık}
    return [(e, float(m[e])) for e, m in zip(etiketler, marjinal)]


def bio_to_entities(metin, parcalar, sonuc):
    """(etiket, güven) dizisini tür, konum ve güven içeren varlık listesine çevirir."""
    varliklar, acik = [], None
    for (_, bas, son), (etiket, guven) in zip(parcalar, sonuc):
        if etiket == "O":
            acik = None
            continue
        tur = etiket[2:]
        if etiket.startswith("I-") and acik is not None and acik["label"] == tur:
            acik["end"] = son                          # açık varlık devam ediyor
            acik["_g"].append(guven)
        else:
            acik = {"label": tur, "start": bas, "end": son, "_g": [guven]}
            varliklar.append(acik)
    for v in varliklar:
        v["text"] = metin[v["start"]:v["end"]]
        g = v.pop("_g")
        # varlığın güveni = en zayıf kelimesinin güveni (kural tabanlı yöntemde güven yoktur)
        v["confidence"] = None if g[0] is None else round(min(g), 4)
    return [{k: v[k] for k in ("text", "label", "start", "end", "confidence")}
            for v in varliklar]


def extract_entities(metin):
    """CRF ile tek bir metindeki varlıkları tür, konum ve güven puanıyla döndürür."""
    parcalar = tokenize(metin)
    if not parcalar:
        return []
    return bio_to_entities(metin, parcalar, tag_with_confidence([p[0] for p in parcalar]))


def load_dictionary():
    """Temel yöntemin (kural tabanlı) eğitim kümesinden çıkarılmış sözlüğünü yükler."""
    global _sozluk
    if _sozluk is None:
        if not SOZLUK_FILE.exists():
            raise FileNotFoundError(
                "Kural sözlüğü bulunamadı. Önce 'python train.py' çalıştırın.")
        _sozluk = joblib.load(SOZLUK_FILE)
    return _sozluk


def extract_entities_rules(metin):
    """Temel yöntem (sözlük + düzenli ifade) ile varlıkları döndürür; güven puanı yoktur."""
    parcalar = tokenize(metin)
    if not parcalar:
        return []
    etiketler = rule_tag([p[0] for p in parcalar], load_dictionary())
    return bio_to_entities(metin, parcalar, [(e, None) for e in etiketler])


def title_confidence(varliklar):
    """Başlığın genel güveni: en düşük güvenli varlık. Varlık yoksa 0."""
    return min((v["confidence"] for v in varliklar), default=0.0)


def predict(df, esik=VARSAYILAN_ESIK, yontem="crf"):
    """'metin' sütunlu DataFrame alır; her satır için varlıkları sütunlara ayırır.

    yontem: "crf" (yapay zekâ yöntemi) veya "kural" (temel yöntem; güven puanı üretmez).
    """
    if "metin" not in df.columns:
        raise ValueError("Girdi tablosunda 'metin' sütunu bulunamadı.")
    if yontem not in ("crf", "kural"):
        raise ValueError("yontem 'crf' veya 'kural' olmalıdır.")
    satirlar = []
    for metin in df["metin"]:
        metin = "" if pd.isna(metin) else str(metin).strip()
        satir = {"metin": metin}
        if yontem == "crf":
            varliklar = extract_entities(metin)
            guven = title_confidence(varliklar)
            satir["guven"] = round(guven, 4)
            satir["manuel_kontrol"] = "Evet" if guven < esik else "Hayır"
        else:
            varliklar = extract_entities_rules(metin)
            satir["guven"] = None
            satir["manuel_kontrol"] = ""
        for tur in ETIKETLER:
            satir[tur] = " | ".join(v["text"] for v in varliklar if v["label"] == tur)
        satir["varliklar_json"] = json.dumps(varliklar, ensure_ascii=False)
        satirlar.append(satir)
    return pd.DataFrame(
        satirlar, columns=["metin", *ETIKETLER, "guven", "manuel_kontrol", "varliklar_json"])


if __name__ == "__main__":
    ornek = pd.DataFrame({"metin": [
        "Samsung Galaxy Buds2 Pro Siyah Bluetooth Kulaklık",
        "Nike Air Max 270 Beyaz Erkek Spor Ayakkabı 42 Numara",
    ]})
    for _, satir in predict(ornek).iterrows():
        print(f"\n{satir['metin']}  (güven {satir['guven']:.2f}, "
              f"manuel kontrol: {satir['manuel_kontrol']})")
        for tur in ETIKETLER:
            if satir[tur]:
                print(f"   {tur:15s} {satir[tur]}")
