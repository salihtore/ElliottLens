# P36 — Motor çizilen sayımları neden bulamıyor

Tarih: 2026-12-20. Kural ve motor değişmedi; yalnızca ölçüm. Betik `exp/p36-why` dalında (`scripts/experiments/range_why.py`), `main`'e gitmez.

## Kısa cevap
- **Alt veri eksik ya da kaba değil.** Takılan bacakların hepsini alt mumlar tam kapsıyor. Sorun çoğunlukla tersidir: alt TF'de tek ölçek N=2 kullanılıyor ve bu, bacağı çok sayıda küçük parçaya bölüyor.
- **Küçük parçalar sayım kurmaya yetmiyor.** Bir iç sayımın dalgaları da kendi iç yapısıyla doğrulanmalı. N=2'nin altında ölçek olmadığı için o dalgalar doğrulanamıyor ve bütün bacak düşüyor. Yalnızca tam 3 ya da tam 5 parçaya bölünen bacak bu koşuldan muaf.
- **Ölçeği değiştirmek tek başına yetmiyor.** Alt TF'de N=1–40 arası 12 ölçek ve N=2–40 zinciri denendi: 8 sayımın **hiçbiri** tümüyle geçerli olmadı.

## Kapsam
İlk engeli R-FRC-3 olan sayımlar: güncel kümede alt mumsuz 10, alt mumlu 9; P31'de 3 ve 3. SOL 5m c1 iki güncel dosyada da var; P31'in üç sayımı da güncel kümedekilerle aynı. Tekrarlar çıkınca alt mumsuz **9 sayım / 29 bacak**, alt mumlu **8 sayım / 22 bacak** kalıyor.

20 mumdan kısa seçimler reddedildiği için burada yok. Saatler UTC.

## Nedenler: alt mum varken (22 bacak)
Motorun bugün durduğu yer (alt TF'de N=2):

| Motorun durduğu yer | Bacak |
| --- | --- |
| Bacakta, hem tepe hem dip pivotu olan bir alt mum var; bacak o ölçekte hiç aranmıyor (R-PIV-6) | 13 |
| Arandı, ama hiçbir iç sayım doğrulanmadı | 8 |
| Bacağın içinde hiç pivot yok | 1 |

Asıl neden, "başka ayarla doğrulanır mıydı" denemesinden:

| Neden | Bacak | Hangileri |
| --- | --- | --- |
| **Alt TF'de ölçek fazla ince:** daha büyük bir N, aranan türü veriyor | 8 | AVAX A, B · ETH 1m A · SOL 15m 1 · SOL 1m c1 4 · SOL 5m c1 2 · SOL 5m c5 W, X |
| **Daha büyük N yalnızca 3'lü gösteriyor,** aranan 5'li | 3 | SOL 5m c1 3, 5 · SOL 5m c7 5 |
| **Yalnızca R-PIV-6 engeli** | 1 | SOL 5m c1 4 |
| **Bacak çok kısa:** 2 mum, alt TF'de 6 mum | 1 | SOL 5m c7 2 |
| **Denenen hiçbir ayarda doğrulanmıyor** | 9 | AVAX C · ETH 1m B · SOL 15m 4 · SOL 1m c1 2, 3 · SOL 1m c2 3, 4, 5 · SOL 5m c7 4 |
| Alt TF'de ölçek kaba | 0 | |
| Alt veri bacağı kapsamıyor | 0 | |

- **"Fazla ince" satırı zayıf kanıttır.** N büyüdükçe her bacak sonunda 3 parçaya iner, yani 3'lü bulmak kolaylaşır. Bu satır çizimin doğru olduğunu kanıtlamaz.
- Son satırdaki 9 bacağın yalnızca birinde kural çelişkisi somut: AVAX C aynı TF'de tam 5 parçadır, ama 3. dalga en kısa kalır (R-DIA-1). Öbürlerinde "kurala aykırı" değil, "doğrulanamadı" denebilir.
- Arama derinliğini bir artırmak, denenebilen (en çok 40 pivotlu) bacakların hiçbirini kurtarmadı.

## Nedenler: alt mum yokken (29 bacak)
| Neden | Bacak | Hangileri |
| --- | --- | --- |
| **Aynı TF'de bacağın içinde pivot yok;** N=2'nin altında ölçek de yok | 19 | AVAX A, B · ETH 1m A, B · ETH 5m c4 4 · SOL 15m 1–5 · SOL 5m c1 2–5 · SOL 5m c7 1–5 |
| **R-PIV-6:** hem tepe hem dip olan mum | 5 | SOL 1m c1 2, 3, 4 · SOL 1m c2 3, 4 |
| **Arandı, iç sayım doğrulanmadı** | 5 | AVAX C · ETH 5m c4 1 · SOL 1m c2 5 · SOL 5m c5 W, X |

Bu 19 bacağın uzunluğu 2–16 mumdur. Bu boydaki bacak kendi TF'sinde doğrulanamaz; alt mum şarttır.

## Bacak bacak: alt mumlu
"Pivot": alt TF'de N=2 ile bacakta bulunan pivot, iki uç dahil. "Başka N": aranan türü veren alt TF ölçekleri. Aynı TF'de kullanılan ölçek, tersi yazmıyorsa N=2'dir.

| Sayım | Bacak | Zaman | Mum | Aranan | Alt TF | Pivot | En yakın iç sayım → eleyen kural | Başka N |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AVAX 1h c1 | A | 12-04 23:00 – 12-05 08:00 | 10 | 3'lü | 5m | 28 | zigzag → R-FRC-3 (A) | 10, 15 |
| | B | 12-05 08:00 – 13:00 | 6 | 3'lü | 5m | 14 | zigzag → R-FRC-3 (A) | 4–15 |
| | C | 12-05 13:00 – 12-06 16:00 | 28 | 5'li | 5m | 86 | aynı TF: diyagonal → R-DIA-1 (3. dalga en kısa) | yok |
| ETH 1m c1 | A | 12-19 17:04 – 17:11 | 8 | 5'li | 1s | 187 | kurulamadı → R-PIV-6 | 40 |
| | B | 12-19 17:11 – 17:17 | 7 | 3'lü | 1s | 155 | kurulamadı → R-PIV-6 | yok |
| SOL 15m c1 | 1 | 12-06 16:30 – 19:15 | 12 | 5'li | 5m | 10 | zigzag → R-FRC-3 (A); 5'li aday ilk üçte yok | 3, 4, 5 |
| | 4 | 12-06 22:45 – 12-07 00:15 | 7 | 3'lü | 5m | 8 | zigzag → R-FRC-3 (A, B) | yok |
| SOL 1m c1 | 2 | 12-06 16:55 – 17:06 | 12 | 3'lü | 1s | 410 | kurulamadı → R-PIV-6 (aynı TF'de de) | yok |
| | 3 | 12-06 17:06 – 17:23 | 18 | 5'li | 1s | 595 | kurulamadı → R-PIV-6 (aynı TF'de de) | yok |
| | 4 | 12-06 17:23 – 17:29 | 7 | 3'lü | 1s | 243 | kurulamadı → R-PIV-6 (aynı TF'de de) | 30, 40 |
| SOL 1m c2 | 3 | 12-06 18:07 – 18:45 | 39 | 5'li | 1s | 1448 | aynı TF, N=5: zigzag → R-FRC-3 (A), R-ZZ-1 (C) | yok |
| | 4 | 12-06 18:45 – 19:02 | 18 | 3'lü | 1s | 602 | kurulamadı → R-PIV-6 (aynı TF'de de) | yok |
| | 5 | 12-06 19:02 – 19:20 | 19 | 5'li | 1s | 662 | aynı TF, N=2: zigzag → R-FRC-3 (A), R-ZZ-1 (C) | yok |
| SOL 5m c1 | 2 | 12-06 17:45 – 18:05 | 5 | 3'lü | 1m | 6 | zigzag → R-FRC-3 (A, C) | 3–8 |
| | 3 | 12-06 18:05 – 18:45 | 9 | 5'li | 1m | 11 | kurulamadı → R-PIV-6 | yok (N=8: 3'lü) |
| | 4 | 12-06 18:45 – 19:00 | 4 | 3'lü | 1m | 6 | kurulamadı → R-PIV-6 | yok |
| | 5 | 12-06 19:00 – 19:20 | 5 | 5'li | 1m | 11 | zigzag → R-FRC-3 (A), R-ZZ-1 (C) | yok (N=3: 3'lü) |
| SOL 5m c5 | W | 12-06 17:05 – 22:45 | 69 | 3'lü | 1m | 109 | aynı TF, N=3: zigzag → R-FRC-3 (C) | 40 |
| | X | 12-06 22:45 – 12-07 00:20 | 20 | 3'lü | 1m | 25 | aynı TF, N=2: zigzag → R-FRC-3 (A, B) | 15 |
| SOL 5m c7 | 2 | 12-06 20:50 – 20:55 | 2 | 3'lü | 1m | 2 | yok: içinde pivot yok | yok |
| | 4 | 12-06 21:15 – 21:30 | 4 | 3'lü | 1m | 4 | kurulamadı → R-PIV-6 | yok |
| | 5 | 12-06 21:30 – 22:45 | 16 | 5'li | 1m | 25 | itki → R-FRC-3 (1, 5) | yok (N=8, 10: 3'lü) |

- Alt TF'de kullanılan ölçek her satırda N=2'dir: aralık analizinde N en çok 5 olduğu için N/2 ve N/4 hep 2'ye iner.
- Aynı bacaklar alt mumsuz da takılıyor. Ayrıca yalnızca alt mumsuz takılanlar: SOL 15m 2, 3, 5 ve SOL 5m c7 1, 3 (2–10 mum, içinde pivot yok).
- ETH 5m c4 (1m çizim, alt mumu yok):
  - 1. bacak (12-18 14:57 – 15:26, 30 mum): N=4'te 5, N=2'de 9 parça. En yakın aday diyagonal, R-DIA-1 (3) eliyor.
  - 4. bacak (12-18 16:00 – 16:09, 10 mum): içinde pivot yok.
- Diyagonalde 1., 3. ve 5. dalga birlikte 5'li ya da birlikte 3'lü olabilir (R-DIA-3). Tabloda motorun en az ihlal bulduğu tür yazılı.

## Çizdiğin iç sayımlar
Çoğu başka dosyada duruyor: SOL 15m'in bacaklarını 5m'de de çizmişsin.

| Bacak | Çizdiğin iç sayım | Motor ne yapıyor |
| --- | --- | --- |
| **SOL 15m 1** (takılan) | 5m c1, diyagonal | Beş dalganın pivotlarını 5m N=2'de görüyor, fiyat kuralları da tamam. Reddetme nedeni: 2–5. dalgaların kendi iç yapısı doğrulanamıyor (R-FRC-3). Onlar için gereken 1m mumlar kullanılmıyor, çünkü tek alt TF var. |
| SOL 15m 2 | 5m c3, üçlü kombo | Bacağı 5'li okuyor; 2. dalga 5'li olamaz (R-DIA-4). Kombonun dalgaları 3–6 mum, hiçbiri doğrulanamıyor. |
| SOL 15m 3 | 5m c7, itki | Aynı türü okuyor (5'li). Alt mum yoksa takılıyor. |
| SOL 15m 5 | 5m c6, zigzag | Aynı türü okuyor (3'lü). Alt mum yoksa takılıyor. |
| ETH 1m c1 C | c2, itki (bağlı) | `3` ve `4` pivotları 1m'de hiçbir ölçekte yok. 1s'de görünüyorlar, ama dalgaların iç yapısı doğrulanamıyor. Motor C'yi 3'lü okuyor (R-ZZ-1). |
| SOL 5m c1 1 | 5m c2 (bağlı) ve 1m c1, diyagonal | Bacağı diyagonal olarak doğruluyor; takılmıyor. |
| SOL 1m c2 1 | 1m c1, diyagonal | Bacağı diyagonal olarak doğruluyor; takılmıyor. |
| SOL 5m c5 Y | 5m c6, zigzag | Yalnızca "3'lü" olduğunu görüyor, zigzag olduğunu doğrulayamıyor (R-WXY-2). |

- R-FRC-3'e takılan öbür bacaklarda çizilmiş iç sayım yok.
- **`/analyze` çizdiğin iç sayımları hiç okumaz.** Onları yalnızca etiket denetimi kullanır.
- **SOL 15m c1 kendi iç çizimlerinle çelişiyor:** 1. ve 3. dalgayı 5'li, 5. dalgayı 3'lü (zigzag) çizmişsin. R-DIA-3 karışık diyagonale izin vermez; iç çizimler esas alınırsa bu sayım geçersizdir. Hangisinin doğru olduğuna senin bakman gerekir.

## "Pivot ölçekte yok"
| Sayım | Pivot | Yeri | Neden | 20 mum pay çözüyor mu |
| --- | --- | --- | --- | --- |
| ETH 5m c2 (güncel) | A, dip, 12-18 17:15 | İçeride (baştan 7., sondan 42. mum) | Bir sonraki mum daha düşük: 1486,01 ve 1485,99 | Hayır. Çizim 1 mum kaymış. |
| SOL 1m c3 (güncel ve P31) | 0, tepe, 12-06 17:31 | Seçimin ilk mumu | Önceki dört mum daha yüksek; asıl tepe 2 mum önce (17:29) | Hayır. Başlangıç gerçek tepe değil. |
| SOL 1m (18:30) c1 (güncel) | Y, tepe, 12-06 19:52 | Seçimin son mumu | Sonraki iki mum daha yüksek (62,08 → 62,15) | Hayır. Pay, hareketin sürdüğünü gösteriyor. |
| SOL 1m (18:30) c1 (P31) | Y | Seçimin son mumu | Dosyada sonrası yok (0 pay) | Hayır; güncel veride pay var, yukarıdaki sonuç çıkıyor. |
| AVAX 1h c1 (P31) | C, tepe, 12-06 16:00 | Seçimin son mumu | Sağda 1 mum var, 2 gerekli | **Evet.** Güncel dosyada pay tam ve pivot var; sayım bu kez R-FRC-3'e takılıyor. |
| SOL 15m c1 (P31) | 5, dip, 12-07 01:00 | Seçimin son mumu | Sağda 1 mum var, 2 gerekli | **Evet.** Aynı durum. |

Alt mum olması bu tabloyu değiştirmiyor. Özet: 5 farklı durumun 2'sini pay çözüyor; 3'ünde çizilen nokta 1–2 mum kaymış ya da hareket henüz bitmemiş.

## Başka ayar denemesi
Alt mumlu 8 sayımda, motor kodu değişmeden yalnızca alt TF ölçeği değiştirildi:

| Alt TF ayarı | Takılan bacak | Tümüyle geçerli sayım |
| --- | --- | --- |
| Bugünkü (N=2) | 22 | 0 |
| En iyi tek ölçek (N=3) | 19 | 0 |
| Zincir (N=40'tan 2'ye, hangisi doğrularsa) | 11 | 0 |
| N=2, R-PIV-6 mumları çıkarılmış | 21 | 0 |

Zincirde kalan ihlaller yalnızca R-FRC-3 değil: R-DIA-3, R-ZZ-1, R-IMP-4 ve R-WXY-2 de çıkıyor. Yani iç yapı görününce çizimle çelişebiliyor.

## Öneriler (uygulanmadı)
1. **Önce: "iç yapısı doğrulanamadı" listesi.** Aralık analizi, fiyat ve konum kurallarına uyan ama R-FRC-3'e takılan sayımları ayrı ve açıkça işaretli bir listede göstersin; asıl sıralamaya karışmasınlar.
   - Alt mumlu 8 sayımın 3'ünde (AVAX c1, SOL 1m c2, SOL 5m c1) tek engel R-FRC-3'tür.
   - Riski: liste kalabalık ve zayıf olabilir. Fikstürlerde sahte pozitif ölçülmeden açılmamalı. "Doğrulanamayanı etiketleme" ilkesine dokunduğu için insan kararı ister.
2. **Pivot yakalama (crypto-chart).** Çizilen nokta 1–2 mum yanındaki gerçek tepe ya da dibe otursun; son pivottan sonra N mum yoksa uyarı çıksın. Ucuz ve kurala dokunmaz. ETH 5m c2 ve SOL 1m c3'ün pivotunu düzeltir; iç yapı engeli sonra yine çıkabilir.
3. **Aralık analizinde alt TF için ölçek zinciri.** Takılan bacağı 22'den 11'e indirir, ama tek başına hiçbir sayımı kurtarmaz. R-FRC-5 değişikliği gerektirir ve büyük N'de her bacak 3'lü göründüğü için sahte doğrulama riski yüksektir. 1. öneriden sonra bakılmalı.
4. **Çizilen iç sayımı aralık analizine girdi yapmak.** Bu kümede takılan 22 bacağın yalnızca 1'inde çizilmiş iç sayım var; etkisi şimdilik küçük.
5. **R-PIV-6'yı gevşetmek önerilmez:** 13 bacağı durduruyor gibi görünse de kaldırınca yalnızca 1 bacak düzeliyor.
