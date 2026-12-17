# Teşhis: altın kümedeki 9 sayım neden #1 çıkmıyor?

Tarih: 2026-12-17. Dal `chore/deferred-questions`, commit `3709e7b`. Deney anahtarları yalnızca geçici bir script'te uygulandı; kural belgesi, config ve `src/` değişmedi. Test/verify çalıştırılmadı.

## Özet

| | A) Mevcut | B) R-FRC-3 kapalı | C) B + alternasyon diyagonalde yok | D) C + etiketten N |
|---|---|---|---|---|
| Geçerli | 0/9 | 9/9 | 9/9 | 9/9 |
| #1 | 0 | 0 | 0 | 0 |
| İlk 5'te (geniş havuz) | 0 | 7 | 7 | 2 |
| İlk 5'te (aynı aralık havuzu) | 0 | 8 | 9 | 7 |

- **Geçerliliğin tek engeli iç yapı doğrulaması.** 9 sayımın hiçbirinde fiyat kuralı ihlali yok. 41 bacağın 21'i R-FRC-3'te kalıyor ve her sayımda en az bir böyle bacak var.
- **#1 olmanın ikinci engeli puanlama.** R-FRC-3 kapanınca, etiketle aynı başlangıç ve bitişe sahip bir zigzag 9 sayımın 9'unda etiketin önünde (AVAX'ta puan eşit, sıra eşitlik bozucuyla belirleniyor).
- **Alternasyonun etkisi küçük.** C, aynı aralık havuzunda yalnızca SOL 15m c1'i 6'dan 5'e taşıyor; #1 sayısı değişmiyor.
- **D sıralamayı iyileştirmiyor.** Küçük N daha çok pivot, o da daha çok rakip aday getiriyor.
- **21 bacağın sınıfı:** (i) ölçek uymuyor **15**, (ii) alt veri yok/kısa **3**, (iii) etiket türü tutmuyor **1**, (iv) diğer **2**.
- **Ölçek tek başına yetmiyor.** Her bacak taranan ölçeklerden istediğini kullanabilse bile yalnızca 2/9 sayım geçerli oluyor (bölüm 4).

## 1. Yöntem

**Sayım kümesi.** `tests/gold/baseline.json` içindeki 9 sayım. `data/labels` altında 17 Aralık'ta eklenen BTC 1h dosyaları bu kümede değil ve dışarıda bırakıldı (biri geçerli, diğerleri içe aktarımda reddediliyor).

**Adlar.** SOL 1m(1) = `SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)`, SOL 1m(2) = `SOLUSDT_1m_20261206T1830Z_20261206T1952Z`. ZD = zaman dilimi.

**Zorlama.** Etiketin pivotları her ölçeğe (4N, 2N, N, N/2, N/4) pivot olarak yerleştirildi; etiketin bitişinden sonraki pivotlar atıldı. Bacak uçları alt verideki P28 uç kuralıyla aynı şekilde ele alındı. Zorlamanın kendisi önemli: oto N'de 9 sayımdan yalnızca birinin (SOL 1m(1) c2) bütün pivotları gerçek dedektör pivotu. Zorlamasız araçta baseline kaydı da 9 sayımın hiçbirini bulmuyor.

**Koşullar.**
- A: gerçek ayrıştırıcı ve gerçek sıralama, oto N, alt veri açık.
- B: yapı yalnızca fiyat kurallarıyla denetlenir; iç yapı varsayılır (itkisel yuva 5'li, düzeltici yuva zigzag). Rakip adaylara da aynı muafiyet verildi.
- C: kökü diyagonal olan adayda G-ALT-1 bileşeni, kodun "uygulanmaz" değeri olan 0,5'e sabitlendi; R-DEC-1 alternasyon önceliği kaldırıldı. R-DEC-1 önceliğinin son sıraya zaten etkisi yok: `rank_counts` adayları R-DEC-6 ve puana göre yeniden sıralıyor.
- D: **N = min(30, max(2, ⌊medyan(bacak mum sayısı) / 2⌋))**; bacak mum sayısı = bitiş mumu − başlangıç mumu.

**Havuzlar.**
- *Geniş havuz:* etiketin bitişinde biten, herhangi bir yerde başlayan bütün adaylar. Aracın `recent` sıralamasına en yakın olan bu; R-DEC-6 gereği uzun aday öne geçer.
- *Aynı aralık havuzu:* yalnızca etiketin başlangıç ve bitişini paylaşan adaylar. Kapsam etkisini dışarıda bırakır.

**Düzenek kontrolü.** Regresyon fikstüründeki geçerli zigzag (`SYNZZUSDT`) aynı A düzeneğinde iki havuzda da geçerli ve #1 çıktı.

## 2. A/B/C/D sonuçları

Hücre: geçerlilik, **sıra**/aday sayısı.

### Geniş havuz (aracın sıralamasına yakın)

| Sayım | Yapı | N | N (D) | A | B | C | D |
|---|---|---|---|---|---|---|---|
| AVAX 1h c1 | flat | 7 | 4 | geçersiz | geçerli, **2**/3 | geçerli, **2**/3 | geçerli, **2**/10 |
| SOL 15m c1 | diagonal | 9 | 3 | geçersiz | geçerli, ilk 5 dışı (751/754) | geçerli, ilk 5 dışı (750/754) | geçerli, ilk 5 dışı (20830/20834) |
| SOL 1m(1) c1 | diagonal | 17 | 8 | geçersiz | geçerli, **3**/10 | geçerli, **3**/10 | geçerli, **3**/10 |
| SOL 1m(1) c2 | diagonal | 17 | 10 | geçersiz | geçerli, **2**/10 | geçerli, **2**/10 | geçerli, ilk 5 dışı (7/77) |
| SOL 1m(1) c3 | diagonal | 17 | 9 | geçersiz | geçerli, **3**/11 | geçerli, **3**/11 | geçerli, ilk 5 dışı (61/69) |
| SOL 1m(2) c1 | wxy | 18 | 5 | geçersiz | geçerli, **2**/2 | geçerli, **2**/2 | geçerli, ilk 5 dışı (7/7) |
| SOL 5m c1 | diagonal | 7 | 2 | geçersiz | geçerli, **4**/24 | geçerli, **4**/24 | geçerli, ilk 5 dışı (34/242) |
| SOL 5m c2 | diagonal | 7 | 2 | geçersiz | geçerli, **5**/12 | geçerli, **5**/12 | geçerli, ilk 5 dışı (18/46) |
| SOL 5m c3 | wxyxz | 7 | 2 | geçersiz | geçerli, ilk 5 dışı (1469/1474) | geçerli, ilk 5 dışı (1469/1474) | geçerli, ilk 5 dışı (442352/442357) |
| **Toplam** |  |  |  | 0 geçerli, 0 #1, 0 ilk 5'te | 9 geçerli, 0 #1, 7 ilk 5'te | 9 geçerli, 0 #1, 7 ilk 5'te | 9 geçerli, 0 #1, 2 ilk 5'te |

### Aynı aralık havuzu

| Sayım | Yapı | N | N (D) | A | B | C | D |
|---|---|---|---|---|---|---|---|
| AVAX 1h c1 | flat | 7 | 4 | geçersiz | geçerli, **2**/3 | geçerli, **2**/3 | geçerli, **2**/8 |
| SOL 15m c1 | diagonal | 9 | 3 | geçersiz | geçerli, ilk 5 dışı (6/7) | geçerli, **5**/7 | geçerli, **5**/7 |
| SOL 1m(1) c1 | diagonal | 17 | 8 | geçersiz | geçerli, **3**/8 | geçerli, **3**/8 | geçerli, **3**/8 |
| SOL 1m(1) c2 | diagonal | 17 | 10 | geçersiz | geçerli, **2**/8 | geçerli, **2**/8 | geçerli, ilk 5 dışı (7/46) |
| SOL 1m(1) c3 | diagonal | 17 | 9 | geçersiz | geçerli, **3**/9 | geçerli, **3**/9 | geçerli, **3**/9 |
| SOL 1m(2) c1 | wxy | 18 | 5 | geçersiz | geçerli, **2**/2 | geçerli, **2**/2 | geçerli, **2**/2 |
| SOL 5m c1 | diagonal | 7 | 2 | geçersiz | geçerli, **2**/8 | geçerli, **2**/8 | geçerli, ilk 5 dışı (10/46) |
| SOL 5m c2 | diagonal | 7 | 2 | geçersiz | geçerli, **3**/8 | geçerli, **3**/8 | geçerli, **3**/8 |
| SOL 5m c3 | wxyxz | 7 | 2 | geçersiz | geçerli, **4**/7 | geçerli, **4**/7 | geçerli, **4**/7 |
| **Toplam** |  |  |  | 0 geçerli, 0 #1, 0 ilk 5'te | 9 geçerli, 0 #1, 8 ilk 5'te | 9 geçerli, 0 #1, 9 ilk 5'te | 9 geçerli, 0 #1, 7 ilk 5'te |

R-FRC-3 açıkken D'nin N'i de denendi (A + D'nin N'i): yine 0/9 geçerli. Doğrulanan bacak sayısı 20'den 13'e düşüyor; AVAX ve SOL 1m(1) c1'de artıyor, beş sayımda azalıyor, ikisinde aynı.

### Etiketin önüne ne geçiyor? (B)

Fark sütunu, #1 adayın etikete göre ağırlıklı puan üstünlüğü.

| Sayım | Etiketin puanı (B) | #1 aday, aynı aralık (B) | puan | fark: fib / alt / süre / G-DIA-1 | Geniş havuzda daha uzun geçerli aday (B) |
|---|---|---|---|---|---|
| AVAX 1h c1 | 0.783 | zigzag 50-59-64-91 | 0.783 | +0.000 / +0.000 / +0.000 / +0.000 | 0 |
| SOL 15m c1 | 0.643 | zigzag 300-311-316-334 | 0.858 | +0.015 / +0.024 / +0.020 / +0.200 | 745 |
| SOL 1m(1) c1 | 0.711 | zigzag 50-70-81-121 | 0.843 | +0.140 / +0.021 / -0.004 / +0.000 | 0 |
| SOL 1m(1) c2 | 0.701 | zigzag 50-121-142-215 | 0.758 | +0.055 / -0.006 / +0.018 / +0.000 | 0 |
| SOL 1m(1) c3 | 0.759 | zigzag 106-181-197-215 | 0.791 | +0.065 / -0.006 / -0.022 / +0.000 | 0 |
| SOL 1m(2) c1 | 0.629 | zigzag 50-61-77-82 | 0.836 | +0.250 / +0.000 / +0.000 / +0.000 | 0 |
| SOL 5m c1 | 0.702 | zigzag 300-314-318-333 | 0.757 | +0.055 / -0.006 / +0.016 / +0.000 | 2 |
| SOL 5m c2 | 0.712 | zigzag 300-304-306-314 | 0.841 | +0.140 / +0.021 / -0.006 / +0.000 | 2 |
| SOL 5m c3 | 0.662 | zigzag 333-341-346-348 | 0.816 | +0.205 / +0.000 / -0.018 / +0.000 | 1465 |

- Etiketin 3., 4. ve 5. bacağını (ya da benzer bir üçlüyü) tek bacakta birleştiren zigzag, çoğunlukla Fibonacci bileşeninden kazanıyor. `wxy` ve `wxyxz` için Fibonacci puanı 0,5'te kalıyor.
- SOL 15m c1'de asıl fark G-DIA-1: 4. dalga 1. dalganın ucuna tam değiyor (61,43), içine girmiyor; bileşen 0 oluyor.
- SOL 15m c1 ve SOL 5m c3'te geniş havuzda yüzlerce daha uzun fiyat-geçerli aday var; orada belirleyici olan R-DEC-6 kapsamı. SOL 5m c3 ayrıca sonradan fiyatla geçersizleşmiş (R-DEC-5) sayılıyor.
- B'nin rakipleri de iç yapı denetiminden muaf. A'da, geniş havuzda 9 sayımın 8'inde hiç geçerli rakip yok; tek istisna SOL 5m c3 (67 geçerli aday).

## 3. Bacak bacak R-FRC-3 (koşul A)

- Sayılar, bacağın o ölçekte kaç alt bacağa bölündüğüdür: 1 = iç pivot yok; 3'lü için 2, 5'li için 4 iç pivot gerekir. ✓ = o ölçek doğruluyor. Aynı fiyatlı ikizler (R-PIV-2) listede ayrı görünür, sayımda tektir.
- Üst satır N, altındakiler N/2 ve N/4. Alt veride yalnızca N/2 ve N/4 denenir (R-FRC-5); alt veri 9 sayımın bütün bacaklarını kapsıyor.
- "Kısa": uçlar dahil 8 mumdan az (LBL-SHORT-LEG eşiği).
- "Uçtan daha uç": bacak içinde uç fiyatı aşan mum. 41 bacağın hiçbirinde yok, ne etiket diliminde ne alt veride; bu neden elendi.

| Sayım | Bacak | Mumlar | Uzunluk (mum) | İstenen | Etiket ZD: ölçek → alt bacak (iç pivot mumu) | Alt veri: ölçek → alt bacak | Uçtan daha uç | Sonuç |
|---|---|---|---|---|---|---|---|---|
| AVAX 1h c1 | A | 50→59 | 10 | 3 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 5m, 117 mum<br>N=3: 17<br>N=2: 27 | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=3: 14 fazla pivot; alt N=2: 24 fazla pivot |
| AVAX 1h c1 | B | 59→64 | 6 (kısa) | 3 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 5m, 53 mum<br>N=3: 5<br>N=2: 13 | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=3: 5 alt bacak, 3'lü ve 5'li olarak tutmuyor; alt N=2: 10 fazla pivot |
| AVAX 1h c1 | C | 64→91 | 28 | 5 | N=7: 1 (iç pivot yok)<br>N=3: 5 (68,74,78,81)<br>N=2: 5 (68,74,78,81) | 5m, 328 mum<br>N=3: 57<br>N=2: 79 | yok | **R-FRC-3**: N=3: 5 alt bacak, 5'li fiyat kuralı tutmuyor; N=2: 5 alt bacak, 5'li fiyat kuralı tutmuyor; alt N=3: 52 fazla pivot; alt N=2: 74 fazla pivot |
| SOL 15m c1 | 1 | 300→311 | 12 | 3 ya da 5 | N=9: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 5m, 34 mum<br>N=4: 5 ✓<br>N=2: 9 | yok | doğrulandı: 5'li (diyagonal) |
| SOL 15m c1 | 2 | 311→316 | 6 (kısa) | 3 | N=9: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 5m, 16 mum<br>N=4: 3 ✓<br>N=2: 5 ✓ | yok | doğrulandı: 3'lü |
| SOL 15m c1 | 3 | 316→325 | 10 | 3 ya da 5 | N=9: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 5m, 27 mum<br>N=4: 1 (iç pivot yok)<br>N=2: 5 ✓ | yok | doğrulandı: 5'li (itki) |
| SOL 15m c1 | 4 | 325→331 | 7 (kısa) | 3 | N=9: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 5m, 20 mum<br>N=4: 1 (iç pivot yok)<br>N=2: 7 | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=4: ara pivotlar eksik; alt N=2: 4 fazla pivot |
| SOL 15m c1 | 5 | 331→334 | 4 (kısa) | 3 ya da 5 | N=9: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 5m, 10 mum<br>N=4: 1 (iç pivot yok)<br>N=2: 3 ✓ | yok | doğrulandı: 3'lü |
| SOL 1m(1) c1 | 1 | 50→70 | 21 | 3 ya da 5 | N=17: 1 (iç pivot yok)<br>N=8: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok) | 1s, 1200 mum<br>N=8: R-PIV-6, 3 dış mum (ilki 06.12 16:48:16)<br>N=4: R-PIV-6, 18 dış mum (ilki 06.12 16:35:23) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=8: R-PIV-6; alt N=4: R-PIV-6 |
| SOL 1m(1) c1 | 2 | 70→81 | 12 | 3 | N=17: 1 (iç pivot yok)<br>N=8: 1 (iç pivot yok)<br>N=4: 3 (72,74,76) ✓ | 1s, 665 mum<br>gerekmedi (R-FRC-4 doğruladı) | yok | doğrulandı: 3'lü |
| SOL 1m(1) c1 | 3 | 81→98 | 18 | 3 ya da 5 | N=17: 1 (iç pivot yok)<br>N=8: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok) | 1s, 1037 mum<br>N=8: R-PIV-6, 1 dış mum (ilki 06.12 17:14:33)<br>N=4: R-PIV-6, 10 dış mum (ilki 06.12 17:08:17) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=8: R-PIV-6; alt N=4: R-PIV-6 |
| SOL 1m(1) c1 | 4 | 98→104 | 7 (kısa) | 3 | N=17: 1 (iç pivot yok)<br>N=8: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok) | 1s, 377 mum<br>N=8: R-PIV-6, 2 dış mum (ilki 06.12 17:24:52)<br>N=4: R-PIV-6, 7 dış mum (ilki 06.12 17:24:17) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=8: R-PIV-6; alt N=4: R-PIV-6 |
| SOL 1m(1) c1 | 5 | 104→121 | 18 | 3 ya da 5 | N=17: 1 (iç pivot yok)<br>N=8: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok) | 1s, 969 mum<br>N=8: R-PIV-6, 2 dış mum (ilki 06.12 17:33:42)<br>N=4: R-PIV-6, 22 dış mum (ilki 06.12 17:30:35) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=8: R-PIV-6; alt N=4: R-PIV-6 |
| SOL 1m(1) c2 | 1 | 50→121 | 72 | 3 ya da 5 | N=17: 1 (iç pivot yok)<br>N=8: 5 (70,80,81,98,99,104) ✓<br>N=4: 7 (70,72,74,76,80,81,98,99,104) | 1s, 4244 mum<br>gerekmedi (R-FRC-4 doğruladı) | yok | doğrulandı: 5'li (diyagonal) |
| SOL 1m(1) c2 | 2 | 121→142 | 22 | 3 | N=17: 1 (iç pivot yok)<br>N=8: 3 (127,132) ✓<br>N=4: 3 (127,132) ✓ | 1s, 1262 mum<br>gerekmedi (R-FRC-4 doğruladı) | yok | doğrulandı: 3'lü |
| SOL 1m(1) c2 | 3 | 142→180 | 39 | 3 ya da 5 | N=17: 1 (iç pivot yok)<br>N=8: 3 (167,175) ✓<br>N=4: 7 (147,151,152,156,161,167,175) | 1s, 2329 mum<br>gerekmedi (R-FRC-4 doğruladı) | yok | doğrulandı: 3'lü |
| SOL 1m(1) c2 | 4 | 180→197 | 18 | 3 | N=17: 1 (iç pivot yok)<br>N=8: R-PIV-6, dış mum 182<br>N=4: R-PIV-6, dış mum 182 | 1s, 967 mum<br>N=8: R-PIV-6, 5 dış mum (ilki 06.12 18:46:15)<br>N=4: R-PIV-6, 21 dış mum (ilki 06.12 18:46:01) | yok | **R-FRC-3**: N=8: R-PIV-6; N=4: R-PIV-6; alt N=8: R-PIV-6; alt N=4: R-PIV-6 |
| SOL 1m(1) c2 | 5 | 197→215 | 19 | 3 ya da 5 | N=17: 1 (iç pivot yok)<br>N=8: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok) | 1s, 1096 mum<br>N=8: R-PIV-6, 8 dış mum (ilki 06.12 19:05:24)<br>N=4: R-PIV-6, 32 dış mum (ilki 06.12 19:02:48) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=8: R-PIV-6; alt N=4: R-PIV-6 |
| SOL 1m(1) c3 | 1 | 106→121 | 16 | 3 ya da 5 | N=17: 1 (iç pivot yok)<br>N=8: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok) | 1s, 907 mum<br>N=8: R-PIV-6, 2 dış mum (ilki 06.12 17:33:42)<br>N=4: R-PIV-6, 19 dış mum (ilki 06.12 17:31:52) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=8: R-PIV-6; alt N=4: R-PIV-6 |
| SOL 1m(1) c3 | 2 | 121→142 | 22 | 3 | N=17: 1 (iç pivot yok)<br>N=8: 3 (127,132) ✓<br>N=4: 3 (127,132) ✓ | 1s, 1262 mum<br>gerekmedi (R-FRC-4 doğruladı) | yok | doğrulandı: 3'lü |
| SOL 1m(1) c3 | 3 | 142→181 | 40 | 3 ya da 5 | N=17: 1 (iç pivot yok)<br>N=8: 3 (167,175) ✓<br>N=4: 7 (147,151,152,156,161,167,175) | 1s, 2334 mum<br>gerekmedi (R-FRC-4 doğruladı) | yok | doğrulandı: 3'lü |
| SOL 1m(1) c3 | 4 | 181→197 | 17 | 3 | N=17: 1 (iç pivot yok)<br>N=8: R-PIV-6, dış mum 182<br>N=4: R-PIV-6, dış mum 182 | 1s, 962 mum<br>N=8: R-PIV-6, 5 dış mum (ilki 06.12 18:46:15)<br>N=4: R-PIV-6, 21 dış mum (ilki 06.12 18:46:01) | yok | **R-FRC-3**: N=8: R-PIV-6; N=4: R-PIV-6; alt N=8: R-PIV-6; alt N=4: R-PIV-6 |
| SOL 1m(1) c3 | 5 | 197→215 | 19 | 3 ya da 5 | N=17: 1 (iç pivot yok)<br>N=8: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok) | 1s, 1096 mum<br>N=8: R-PIV-6, 8 dış mum (ilki 06.12 19:05:24)<br>N=4: R-PIV-6, 32 dış mum (ilki 06.12 19:02:48) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=8: R-PIV-6; alt N=4: R-PIV-6 |
| SOL 1m(2) c1 | W | 50→61 | 12 | 3 | N=18: 1 (iç pivot yok)<br>N=9: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok) | 1s, 695 mum<br>N=9: R-PIV-6, 3 dış mum (ilki 06.12 19:26:24)<br>N=4: R-PIV-6, 19 dış mum (ilki 06.12 19:20:29) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=9: R-PIV-6; alt N=4: R-PIV-6 |
| SOL 1m(2) c1 | X | 61→77 | 17 | 3 | N=18: 1 (iç pivot yok)<br>N=9: 1 (iç pivot yok)<br>N=4: 3 (66,74) ✓ | 1s, 963 mum<br>gerekmedi (R-FRC-4 doğruladı) | yok | doğrulandı: 3'lü |
| SOL 1m(2) c1 | Y | 77→82 | 6 (kısa) | 3 | N=18: 1 (iç pivot yok)<br>N=9: 1 (iç pivot yok)<br>N=4: 1 (iç pivot yok) | 1s, 299 mum<br>N=9: R-PIV-6, 1 dış mum (ilki 06.12 19:50:06)<br>N=4: R-PIV-6, 3 dış mum (ilki 06.12 19:48:15) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=9: R-PIV-6; alt N=4: R-PIV-6 |
| SOL 5m c1 | 1 | 300→314 | 15 | 3 ya da 5 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 5 (304,306,309,310) ✓ | 1m, 72 mum<br>gerekmedi (R-FRC-4 doğruladı) | yok | doğrulandı: 5'li (diyagonal) |
| SOL 5m c1 | 2 | 314→318 | 5 (kısa) | 3 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 22 mum<br>N=3: 3 ✓<br>N=2: 5 | yok | doğrulandı: 3'lü |
| SOL 5m c1 | 3 | 318→326 | 9 | 3 ya da 5 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 39 mum<br>N=3: 7<br>N=2: R-PIV-6, 1 dış mum (ilki 06.12 18:37:00) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=3: 4 fazla pivot; alt N=2: R-PIV-6 |
| SOL 5m c1 | 4 | 326→329 | 4 (kısa) | 3 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 18 mum<br>N=3: R-PIV-6, 1 dış mum (ilki 06.12 18:47:00)<br>N=2: R-PIV-6, 1 dış mum (ilki 06.12 18:47:00) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=3: R-PIV-6; alt N=2: R-PIV-6 |
| SOL 5m c1 | 5 | 329→333 | 5 (kısa) | 3 ya da 5 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 19 mum<br>N=3: 3 ✓<br>N=2: 7 | yok | doğrulandı: 3'lü |
| SOL 5m c2 | 1 | 300→304 | 5 (kısa) | 3 ya da 5 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 21 mum<br>N=3: 1 (iç pivot yok)<br>N=2: 5 ✓ | yok | doğrulandı: 5'li (diyagonal)/5'li (itki) |
| SOL 5m c2 | 2 | 304→306 | 3 (kısa) | 3 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 11 mum<br>N=3: 3 ✓<br>N=2: R-PIV-6, 1 dış mum (ilki 06.12 17:01:00) | yok | doğrulandı: 3'lü |
| SOL 5m c2 | 3 | 306→309 | 4 (kısa) | 3 ya da 5 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 19 mum<br>N=3: R-PIV-6, 1 dış mum (ilki 06.12 17:23:00)<br>N=2: R-PIV-6, 1 dış mum (ilki 06.12 17:23:00) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=3: R-PIV-6; alt N=2: R-PIV-6 |
| SOL 5m c2 | 4 | 309→310 | 2 (kısa) | 3 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 7 mum<br>N=3: R-PIV-6, 1 dış mum (ilki 06.12 17:23:00)<br>N=2: R-PIV-6, 1 dış mum (ilki 06.12 17:23:00) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=3: R-PIV-6; alt N=2: R-PIV-6 |
| SOL 5m c2 | 5 | 310→314 | 5 (kısa) | 3 ya da 5 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 18 mum<br>N=3: 1 (iç pivot yok)<br>N=2: 3 ✓ | yok | doğrulandı: 3'lü |
| SOL 5m c3 | W | 333→335 | 3 (kısa) | 3 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 12 mum<br>N=3: 3 ✓<br>N=2: 3 ✓ | yok | doğrulandı: 3'lü |
| SOL 5m c3 | X | 335→338 | 4 (kısa) | 3 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 17 mum<br>N=3: 3 ✓<br>N=2: 5 | yok | doğrulandı: 3'lü |
| SOL 5m c3 | Y | 338→341 | 4 (kısa) | 3 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 18 mum<br>N=3: 3 ✓<br>N=2: 3 ✓ | yok | doğrulandı: 3'lü |
| SOL 5m c3 | XX | 341→346 | 6 (kısa) | 3 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 25 mum<br>N=3: 7<br>N=2: R-PIV-6, 1 dış mum (ilki 06.12 20:28:00) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=3: 4 fazla pivot; alt N=2: R-PIV-6 |
| SOL 5m c3 | Z | 346→348 | 3 (kısa) | 3 | N=7: 1 (iç pivot yok)<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | 1m, 9 mum<br>N=3: 1 (iç pivot yok)<br>N=2: 1 (iç pivot yok) | yok | **R-FRC-3**: etiket ZD: bütün ara pivotlar eksik; alt N=3: ara pivotlar eksik; alt N=2: ara pivotlar eksik |

Doğrulanmayan 21 bacakta nedenlerin dağılımı (örtüşebilir):

| Neden | Bacak |
|---|---|
| Etiket ZD'de hiçbir ölçekte iç pivot yok | 18 |
| En az bir ölçekte R-PIV-6 engeli | 16 |
| Denenen alt veri ölçeklerinin hepsinde R-PIV-6 engeli | 14 |
| Kısa bacak (etiket ZD'de 8 mumdan az) | 9 |
| Uçtan daha uç iç pivot | 0 |

1 saniyelik veride N/2 ve N/4 (8 ve 4 saniye), yüzlerce ya da binlerce mumluk bir bacağı onlarca ya da yüzlerce alt bacağa bölüyor; bu yoğunlukta en az bir dış mum hep çıkıyor ve bacak engelleniyor.

### Doğrulanan ama türü uymayan bacaklar

R-FRC-3'ten ayrı bir engel. Yalnızca doğrulanmamış bacaklar muaf tutulsa 9 sayımın 4'ü geçerli olur (AVAX, SOL 1m(1) c1, SOL 1m(1) c3, SOL 1m(2) c1). Kalan 5'i şunlara takılır:

| Sayım | Kural | Doğrulanan türler |
|---|---|---|
| SOL 15m c1 | R-DIA-3 | 1 ve 3 → 5'li, 5 → 3'lü |
| SOL 1m(1) c2 | R-DIA-3 | 1 → 5'li, 3 → 3'lü |
| SOL 5m c1 | R-DIA-3 | 1 → 5'li, 5 → 3'lü |
| SOL 5m c2 | R-DIA-3 | 1 → 5'li, 5 → 3'lü |
| SOL 5m c3 | R-WXY-2 | W ve Y yalnızca "3'lü"; zigzag ya da flat olduğu gösterilemiyor |

## 4. İç yapı sorununun sınıfı (B'de geçerli, A'da doğrulanmayan 21 bacak)

**Sınıflama ölçütü.** Her bacak, motorun kendi zinciriyle (N, N/2, N/4) başka N değerlerinde yeniden doğrulandı: etiket ZD'de N = 2–30, alt veride bacak uzunluğuna göre en çok N = 400.
- (i) istenen tür, denenmemiş en az bir ölçekte doğrulanıyor.
- (ii) hiçbir ölçek doğrulamıyor ve alt veride bacak çok kısa.
- (iii) yeterli veri var, ama yalnızca istenenden başka bir tür doğrulanıyor.
- (iv) hiçbir ölçek doğrulamıyor; engel R-PIV-6.

| Sınıf | Bacak sayısı |
|---|---|
| (i) pivot ölçeği uymuyor | **15** |
| (ii) alt veri yok ya da kısa | **3** |
| (iii) istenen tür değil (etiket hatası adayı) | **1** |
| (iv) diğer | **2** |

Kanıt sütunundaki N, zincirin başıdır; "…" ile kısaltılan listelerin son değeri verildi.

| Sayım | Bacak | Sınıf | Kanıt |
|---|---|---|---|
| AVAX 1h c1 | A | (i) | alt veri 3'lü N=10-30,32,34,36…75 |
| AVAX 1h c1 | B | (i) | alt veri 3'lü N=4-30,32,34,36,…52 |
| AVAX 1h c1 | C | (iii) | istenen tür 2–30 (etiket ZD) ve 2–320 (alt veri) taramasının hiçbirinde yok; görülen: etiket ZD 3'lü N=4,8-9,16-19 · alt veri zigzag N=11-14,22-29; alt veri 3'lü N=42,44,46,48,50…230 |
| SOL 15m c1 | 4 | (ii) | bacak yalnızca 20 alt mum; hiçbir ölçek doğrulamıyor |
| SOL 1m(1) c1 | 1 | (i) | etiket ZD 5'li (diyagonal) N=2-11; etiket ZD 5'li (itki) N=2-11 · alt veri 5'li (diyagonal) N=130,140,150,16…390; alt veri 5'li (itki) N=130,140,150,16…390; alt veri 3'lü N=200,210,220,400 |
| SOL 1m(1) c1 | 3 | (i) | alt veri 3'lü N=170,180,190,20…400 |
| SOL 1m(1) c1 | 4 | (i) | alt veri 3'lü N=27-30,32,34,36…200 |
| SOL 1m(1) c1 | 5 | (i) | etiket ZD 3'lü N=2-11 · alt veri 3'lü N=140,150,160,17…350 |
| SOL 1m(1) c2 | 4 | (i) | alt veri flat N=65,70; alt veri 3'lü N=95,100,105,110…400 |
| SOL 1m(1) c2 | 5 | (i) | etiket ZD 3'lü N=3,6-7,12-15 |
| SOL 1m(1) c3 | 1 | (i) | etiket ZD 3'lü N=2-11 · alt veri 5'li (diyagonal) N=130,250,260,270; alt veri 3'lü N=140,150,160,17…350 |
| SOL 1m(1) c3 | 4 | (i) | alt veri flat N=65,70; alt veri 3'lü N=95,100,105,110…400 |
| SOL 1m(1) c3 | 5 | (i) | etiket ZD 3'lü N=3,6-7,12-15 |
| SOL 1m(2) c1 | W | (i) | etiket ZD 3'lü N=2-15 · alt veri 3'lü N=100,105,110,11…400 |
| SOL 1m(2) c1 | Y | (i) | alt veri 3'lü N=46,48,50,52,54…290 |
| SOL 5m c1 | 3 | (i) | alt veri 3'lü N=8,16-17,32,34 |
| SOL 5m c1 | 4 | (iv) | alt veride R-PIV-6: denenen iki ölçekte de dış mum var; taramada hiçbir ölçek doğrulamıyor (18 alt mum) |
| SOL 5m c2 | 3 | (iv) | alt veride R-PIV-6: denenen iki ölçekte de dış mum var; taramada hiçbir ölçek doğrulamıyor (19 alt mum) |
| SOL 5m c2 | 4 | (ii) | bacak yalnızca 7 alt mum; hiçbir ölçek doğrulamıyor |
| SOL 5m c3 | XX | (i) | alt veri 3'lü N=4,8-9,16-19 |
| SOL 5m c3 | Z | (ii) | bacak yalnızca 9 alt mum; hiçbir ölçek doğrulamıyor |

- **(iii) AVAX C:** 1h'de N=3 ve N=2 tam 5 alt bacak gösteriyor (68, 74, 78, 81), ama 3. alt dalga en kısa olduğu için ne itki ne diyagonal oluyor (R-IMP-2, R-DIA-1; itkide ayrıca R-IMP-3). Daha kaba ölçekler 3'lü gösteriyor; R-FLT-1 ise C'nin 5'li olmasını istiyor.
- **(iv) bacakları daha ince veride çözülebiliyor:** SOL 5m c1/4, SOL 1m(1) c2/4 ile aynı hareket; SOL 5m c2/3 de SOL 1m(1) c1/3 ile aynı. İkisi de 1s veride 3'lü çıkıyor, ama 5m dosyası yalnızca 1m alt veri taşıyor.

**Üst sınır: her bacak istediği ölçeği seçebilseydi.** Yalnızca SOL 1m(1) c1 ve c3 geçerli olur (ikisi de 3-3-3-3-3). Diğerleri:

| Sayım | Neden yine geçersiz |
|---|---|
| AVAX 1h c1 | C hiçbir ölçekte 5'li değil |
| SOL 1m(1) c2 | 1 yalnızca 5'li, 3 ve 5 yalnızca 3'lü (R-DIA-3) |
| SOL 1m(2) c1 | W ve Y zigzag/flat olarak gösterilemiyor (R-WXY-2) |
| SOL 15m c1, SOL 5m c1, c2, c3 | en az bir bacak hiçbir ölçekte doğrulanmıyor: 4; 4; 3 ve 4; Z |

## 5. Sınırlar

- (i) "başka bir ölçekte tutuyor" demektir, "etiket doğrulandı" demek değildir. Yeterince kaba bir ölçekte çoğu bacak 3 alt bacak gösterir; bazı bacaklarda hem 3'lü hem 5'li sonuç veren ölçekler var (ör. SOL 1m(1) c1/1 ve c3/1).
- (iii) motorun ölçümüdür; grafiğe gözle bakılmadı.
- Etiket eşleşmesi aynı yapı ve birebir aynı pivot mumlarıdır. B, C ve D'de aynı pivotlu diyagonalin 5-3-5-3-5 ve 3-3-3-3-3 biçimleri tek aday sayıldı.
- A düzeneğinde yapı başına 32 adaylık arama sınırı kaldırıldı ki etiket bu sınır yüzünden elenmesin.
