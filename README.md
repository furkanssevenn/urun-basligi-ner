# Ürün Metninden Marka ve Özellik Çıkarımı

Yapay Zekâ Uygulamaları dönem projesi · **Proje 02** · Varlık tanıma (dizi etiketleme)

Türkçe bir ürün başlığındaki marka, model, ürün türü, renk, beden/ölçü, hedef kitle, malzeme ve
özellik bilgilerini bulan, internetsiz çalışan bir masaüstü uygulaması. Yapay zekâ yöntemi olarak
CRF (Conditional Random Fields) kullanılır; hiçbir bulut servisi kullanılmaz.

> **Not:** Bu depo yalnızca modelin ve arayüzün kodunu göstermek içindir; olduğu gibi çalışmaz.
> Veri hazırlama (`src/data.py`), kural tabanlı yöntem (`src/rules.py`), eğitim betiği
> (`train.py`) ve eğitilmiş model dosyaları depoya eklenmemiştir.

| | |
|---|---|
| Python sürümü | 3.12 |
| Arayüz | PySide6 |
| Yöntemler | Temel: sözlük + düzenli ifade · Yapay zekâ: CRF (sklearn-crfsuite) |
| Veri | [gururaser/turkish-ecommerce-ner-dataset](https://huggingface.co/datasets/gururaser/turkish-ecommerce-ner-dataset) (Hugging Face, MIT, **sentetik**) |

## Sonuçlar

- Test kümesinde CRF mikro F1 **0,870**, kural tabanlı temel yöntem **0,590**.
- Kural tabanlı yöntem yalnızca sözlük ve kalıp tanımlanan üç türü (marka, renk, ölçü) bulabilir;
  CRF sekiz türün tamamını öğrenir. En zayıf tür "Özellik"tir.
- Elle yazılmış 20 gerçekçi başlıkta CRF'in F1 değeri 0,741'e düşer.

## Yöntem

- Veri: 1.700 kayıt, tekrar eden başlıklar atılınca 1.407 kayıt; %70 / %15 / %15 bölünmüştür.
- Her kelime BIO etiketiyle etiketlenir (ör. `B-BRAND`, `I-MODEL`, `O`).
- CRF özellikleri: kelimenin küçük hali, son üç harfi, büyük harf ve rakam bilgisi, konumu,
  önceki ve sonraki kelime.
- CRF'in `c1`/`c2` değerleri ve güven eşiği yalnızca doğrulama kümesinde seçilmiştir; test kümesi
  en sonda bir kez kullanılmıştır.
- Güven puanı, CRF'in her kelimeye verdiği etiket olasılığından hesaplanır. Güveni eşiğin
  altında kalan başlıklar için "Manuel kontrol önerilir" uyarısı verilir.

## Uygulamanın sekmeleri

| Sekme | Ne yapar? |
|---|---|
| **Tekli Analiz** | Yazılan metindeki varlıkları renkli kutucuklarla gösterir; alanları ayrı kutularda, tablo ve JSON olarak listeler. Güven puanı eşiğin altındaysa "Manuel kontrol önerilir" uyarısı verir. İstenirse aynı metin temel yöntemle de etiketlenip karşılaştırılır. |
| **Toplu İşlem** | CSV (isteğe bağlı Excel) yüklenir veya pencereye sürüklenir; metin sütunu kontrol edilir, her satır için yapılandırılmış sütunlar üretilir, sonuç CSV olarak kaydedilir. |
| **Model Bilgisi** | Yöntemler, temel yöntem ile CRF'in test sonuçları yan yana, grafikler, eğitim tarihi ve veri boyutu. |
| **Hakkında** | Veri kaynağı, lisans, veri türü ve bilinen sınırlılıklar. |

## Klasör yapısı

```
src/model.py         CRF özellikleri ve arayüzden bağımsız predict(df) fonksiyonu
src/gui.py           Arayüz sayfaları (yalnızca predict(df) fonksiyonunu çağırır)
src/bilesenler.py    Arayüzün görsel yapı taşları (kartlar, düğmeler, göstergeler)
requirements.txt     Kullanılan kütüphaneler
```

## Bilinen sınırlılıklar

- Veri seti bir dil modeliyle üretilmiş **sentetik** veridir. Sentetik test kümesindeki başarı
  (mikro F1 0,870), elle yazılmış 20 gerçekçi başlıkta 0,741'e düşmektedir.
- Veri setinde bulunmayan ürün türlerinde model, tanımadığı kelimeleri tek bir varlıkta
  birleştirme eğilimindedir.
- Veri setinde etiket hataları ve tutarsızlıklar vardır; en zayıf tür "Özellik" türüdür.
- Model kelime düzeyinde çalışır; bir kelimenin yalnızca bir bölümünü etiketleyemez.
- Güven eşiği sentetik veride seçilmiştir; gerçek başlıklarda yeniden ayarlanması gerekir.
- Uygulama hiçbir şirketin gerçek sistemiyle bütünleşik değildir.
