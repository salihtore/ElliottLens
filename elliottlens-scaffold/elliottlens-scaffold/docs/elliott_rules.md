# ElliottLens – Elliott Kural Belgesi (tek doğruluk kaynağı)

Sürüm: v1 (taslak). Düzenleyen: YALNIZCA insan. Ajan bu dosyayı değiştirmez; eksik veya belirsiz bulursa `PROGRESS.md` > "Kural soruları"na yazar.
`TODO(user)` = varsayılan değer önerilmiştir, onayın veya düzeltmen gerekir.
Fiyat yönü: "yukarı" = fiyat artışı. Tüm karşılaştırmalar fiyat üzerinden yapılır (piksel y'si değil).

## 1. Ölçüm ve pivot
- **R-MEAS-1** Karşılaştırmalarda yalnızca fitil (high/low) kullanılır, tolerans yoktur. Eşitlik durumu: `TODO(user)` tam eşitlik ihlal sayılmaz (yalnızca aşma ihlaldir).
- **R-PIV-1** Bir mum, çevresindeki N muma (her iki yan) göre en uç high ise tepe, en uç low ise dip pivotudur. Birden çok N ile çok ölçekli pivot çıkarılır.
- **R-PIV-2** Fitilleri tam eşit ikili tepe/dip: pivot motoru ikisini de aday olarak işaretler (`tie_group`). Seçim sayım katmanında, iç sayıma veya önceki yapının parçası olup olmamasına göre yapılır.
- **R-PIV-3** Pivotlar sırayla tepe/dip olarak değişir. Ardışık aynı tip pivotta uç olan korunur.

## 2. İtki (5 dalga, iç yapı 5-3-5-3-5)
- **R-IMP-1** 2. dalga 1. dalganın başlangıcını geçemez.
- **R-IMP-2** 3. dalga 1., 3. ve 5. dalgalar arasında en kısa olamaz.
- **R-IMP-3** 4. dalga 1. dalga fiyat bölgesine giremez (örtüşme yok).
- **R-IMP-4** 1, 3, 5 itkisel (5 alt dalga); 2 ve 4 düzeltici (3 alt dalga veya karmaşık).

## 3. Diyagonal
- **R-DIA-1** 4. dalga 1. dalga bölgesine girebilir (örtüşme serbest). 3. dalga en kısa olamaz.
- **R-DIA-2** Bitiş diyagonali: iç yapı 3-3-3-3-3, yakınsayan (daralan) kama. Genişleyen bitiş diyagonali nadir; `TODO(user)` kabul edilsin mi?
- **R-DIA-3** Öncü diyagonal: iç yapı 5-3-5-3-5 veya 3-3-3-3-3.
- **R-DIA-4** Diyagonalde 2. ve 4. dalgalar flat OLAMAZ (zigzag veya zigzag türevi olmalı).
- **R-DIA-5** Sonlanan (bitiş) diyagonal 1. dalga olarak da sayılabilir.
- **R-DIA-6** 2. dalga 1. dalganın başlangıcını geçemez. `TODO(user)` onay.

## 4. Düzeltmeler
- **R-ZZ-1** Zigzag 5-3-5 (a ve c itkisel veya diyagonal, b üçlü).
- **R-ZZ-2** b dalgası a'nın başlangıcını geçemez.
- **R-ZZ-3** c dalgası a'nın sonunu geçer. Kısalmış c (truncated): `TODO(user)` izin verilsin mi?
- **R-FLT-1** Flat 3-3-5.
- **R-FLT-2** Düzenli flat: b, a'nın en az %90'ı kadar geri alır. `TODO(user)` eşik.
- **R-FLT-3** Genişleyen flat: b, a'nın başlangıcını aşar; c, a'nın sonunu aşar. Koşan flat: c, a'nın sonuna ulaşmaz. `TODO(user)` b üst sınırı (öneri %138).
- **R-TRI-1** Üçgen 3-3-3-3-3 (a-b-c-d-e); yakınsayan trend çizgileri.
- **R-TRI-2** Üçgen yalnızca 4. dalga, B veya X konumunda aranır.
- **R-WXY-1** Çift/üçlü düzeltme: W-X-Y(-X-Z); X bağlantı dalgası üçlüdür.
- **R-WXY-2** W, Y, Z basit düzeltmelerdir (zigzag, flat, üçgen).

## 5. Fraktal tutarlılık
- **R-FRC-1** İtkisel bacak 5, düzeltici bacak 3 alt dalgaya bölünür.
- **R-FRC-2** İç yapı net seçilemiyorsa ve geometrik olarak bariz 3'lü görünüyorsa, bacak düzeltici sayılır (herhangi bir düzeltici yapı).
- **R-FRC-3** İç yapısı doğrulanmamış bir bacak "5'li" etiketlenemez; sonuç "belirsiz" olur.

## 6. Karar prosedürü
- **R-DEC-1** Birden çok geçerli sayım varsa hepsi döndürülür; kuralları en az zorlayan ve alternasyona uyan önde.
- **R-DEC-2** Hiçbir sayım kurallara uymuyorsa yapı düzeltici/belirsizdir; itkiye sığdırılmaz.
- **R-DEC-3** Pivot sayıma uydurulmaz; sayım pivotlara uydurulur.
- **R-DEC-4** Veri kesikse (başlangıç görünmüyorsa) ilgili kısım "olası" işaretlenir.

## 7. Yönergeler (puanlama; ihlal değildir)
- **G-ALT-1** Alternasyon: 2. dalga sert ise 4. dalga yatay (veya tersi).
- **G-FIB-1** 2. dalga genelde 0.5–0.618; 4. dalga genelde 0.236–0.382 geri alım. `TODO(user)` onay.
- **G-FIB-2** 3. dalga genelde 1.618 × 1. dalga; 5. dalga ≈ 1. dalga veya 0.618 × (1–3 mesafesi). `TODO(user)` onay.
- **G-TIME-1** Süre oranları puanlamaya girer, ihlal sayılmaz.

## 8. Kullanıcı eklemeleri
(Buraya yaz; kimlik ver: R-USR-1, R-USR-2 ...)
