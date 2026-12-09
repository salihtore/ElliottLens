# P28 — Altın etiket kümesi raporu

Üretim (yeniden üretilebilir, elle düzenlenmez):

```
.venv312/Scripts/python.exe scripts/gold_report.py --phase P28 --out docs/quality/P28_gold_report.md
```

Altın küme: `data/labels` (biçim: `docs/contracts/label_format.md`, schema_version 1 ve 2; v1 içe aktarımda v2'ye dönüştürülür). Kural belgesi değiştirilmedi; tablolar yalnızca raporlar.

P18 ekleri (P17 biçimine): P18.3 içe aktarım tablosu (schema_version 1 ve 2, v1 → v2 uyarıları), P18.4 karşılaştırması (`full` esas, `recent` ikincil sütun, derece, alt sayımlar) ve P18.5 R-FRC-3 nedenleri. Diyagonal tek yapıdır (R-DIA-2), üçlü üç `wxyxz` W-X-Y-XX-Z'dir (R-WXY-5).

P19 ekleri (P18 biçimine): P19.2 etiket-uyumlu N (N_label: 2..30 içinde sayımın tüm pivotlarının pivot olduğu en büyük N; ölçüm seçeneği, kural değil) ile denetim ve karşılaştırma oto N'nin yanında, P19.3 çözünürlük göstergesi ve R-FRC-3 neden dağılımı her iki N için.

P28 ekleri (P19 biçimine): alt zaman dilimi verisiyle (R-FRC-5) üretilir. P28.5 insan kararıyla bacak uçları alt dizide pivottur. P28.2: R-FRC-3 nedenlerine (d) 'alt veride de doğrulanmadı' eklendi: alt mumlar bacağın her mumunu kapsıyorsa ve bacağı orada da doğrulamıyorsa (a)/(b)/(c) yerine (d) yazılır, nedeni alt ölçek bazında verilir.

## Özet

- Etiket dosyası: 5 (5 geçerli); altın sayım: 9.
- P17.3 sonuç: geçersiz 5, geçersiz (pivot ölçekte yok) 4.
- R-FRC-3 nedenleri (doğrulanamayan bacak): (a) çözünürlük sınırı 0, (b) R-PIV-6 dış mum 0, (c) gerçek yapı uyumsuzluğu 0, (d) alt veride de doğrulanmadı 21, diğer: uç pivotlar ortak ölçekte yok 0, diğer: alt ölçekte uç yok / bütçe 0.
- P17.3 ihlal edilen kurallar (sayım adedi): R-DIA-3 3, R-FRC-3 9, R-WXY-2 1.
- P17.4/P18.4 (full esas): 36 analiz (altın sayım × N); geçerli sayım bulunan 3; birebir eşleşme 0; ±2 bar eşleşme 0; analiz hatası 0.
- recent (ikincil): geçerli sayım bulunan 13; birebir eşleşme 0; ±2 bar eşleşme 0; analiz hatası 0.
- Alt sayımlar (P18.4, full): 4 analiz; araç ağacında aynı bacakta birebir 0, ±2 bar 0.
- P19.2 N_label: 5/9 sayımda var (SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 16, SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 28, SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 5, SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 2, SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 3); yok 4 (neden tabloda).
- N_label denetimi: geçersiz 5; R-FRC-3 nedenleri: (a) çözünürlük sınırı 5, (b) R-PIV-6 dış mum 0, (c) gerçek yapı uyumsuzluğu 0, (d) alt veride de doğrulanmadı 14, diğer: uç pivotlar ortak ölçekte yok 0, diğer: alt ölçekte uç yok / bütçe 0.
- N_label karşılaştırma (full esas): 5 analiz; geçerli sayım bulunan 0; birebir 0; ±2 bar 0; analiz hatası 0. recent: geçerli sayım bulunan 3; birebir 0; ±2 bar 0.
- P19.3 en kısa bacağın iç yapısı en ince ölçekte görülebilir: oto N 1/9, N_label 1/5.

## Altın küme

| JSON | CSV | Durum | Sembol | Aralık | Mum | Sayım |
| --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z.json | AVAXUSDT_1h_20261202T2100Z_20261206T1700Z.csv | geçerli | AVAXUSDT | 1h (alt 5m) | 93 | 1 |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z.json | SOLUSDT_15m_20261203T1330Z_20261207T0115Z.csv | geçerli | SOLUSDT | 15m (alt 5m) | 336 | 1 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1).json | SOLUSDT_1m_20261206T1545Z_20261206T1952Z.csv | geçerli | SOLUSDT | 1m (alt 1s) | 248 | 3 |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z.json | SOLUSDT_1m_20261206T1830Z_20261206T1952Z.csv | geçerli | SOLUSDT | 1m (alt 1s) | 83 | 1 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z.json | SOLUSDT_5m_20261205T1535Z_20261206T2320Z.csv | geçerli | SOLUSDT | 5m (alt 1m) | 382 | 3 |

## P18.3 — İçe aktarım (schema_version 1 ve 2)

v1 dosyaları sözleşmenin 'v1 → v2 farkları' bölümüne göre v2'ye dönüştürülür: derece metni listedeki bir adla eşleşmezse null (LBL-V1-DEGREE), `leading_diagonal` / `ending_diagonal` → `diagonal` (LBL-V1-DIAGONAL). Uyarılar içe aktarımı engellemez.

| JSON | Sürüm | Sayım | Yapılar | Dereceler | Uyarılar (v1 → v2) |
| --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z.json | 2 | 1 | flat | — | yok |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z.json | 2 | 1 | diagonal | minor | yok |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1).json | 2 | 3 | diagonal, diagonal, diagonal | —, —, — | None: LBL-LOWER-TICK; None: LBL-LOWER-TICK |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z.json | 2 | 1 | wxy | — | None: LBL-LOWER-TICK |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z.json | 2 | 3 | diagonal, diagonal, wxyxz | micro, submicro, micro | yok |

## P19.2 — Etiket-uyumlu N: oto N ve N_label yan yana

N_label: 2..30 tam sayılarından, sayımın tüm pivotlarının aynı bar ve türde ölçek-N pivotu olduğu (R-PIV-1 N-mum fitil ucu, R-PIV-3 dönüşüm) en büyük N. Denetimde sayım ölçeği N_label, doğrulama ölçekleri N_label/2, N_label/4 (en az 2); karşılaştırmada taban N = N_label (full esas, recent ikincil). Böyle bir N yoksa nedeni 'Not' sütunundadır. Kural değişmez; bu bir ölçüm seçeneğidir.

| Altın sayım | Yapı | Oto N | Oto N sonuç | N_label | N_label adayları | N_label sonuç | N_label ihlaller | full geçerli | full birebir sıra | full ±2 bar sıra | recent geçerli | recent birebir sıra | recent ±2 bar sıra | Not |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | flat | 7 | geçersiz (pivot ölçekte yok) | — | — | — | — | — | — | — | — | — | — | C@91: veri sonuna 1 mum (R-PIV-1 her yanda N mum ister, en küçük N=2) |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | diagonal | 9 | geçersiz (pivot ölçekte yok) | — | — | — | — | — | — | — | — | — | — | 5@334: veri sonuna 1 mum (R-PIV-1 her yanda N mum ister, en küçük N=2) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | diagonal | 17 | geçersiz | 16 | 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16 | geçersiz | R-FRC-3 (1, 3, 4, 5) | 0 | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday zigzag (ölçek 32, bar 50-121-142-215): 0 +0, 5 +94; ihlaller R-ZZ-1 (C) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | diagonal | 17 | geçersiz | 28 | 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28 | geçersiz | R-FRC-3 (3, 4, 5) | 0 | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 28, bar 50-121-142-180-197-215): 0 +0, 1 +0, 2 +0, 3 +0, 4 +0, 5 +0; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | diagonal | 17 | geçersiz (pivot ölçekte yok) | — | — | — | — | — | — | — | — | — | — | 0@106: hiçbir N'de (2–30) N-mum uç değil (R-PIV-1) |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | wxy | 18 | geçersiz (pivot ölçekte yok) | — | — | — | — | — | — | — | — | — | — | Y@82: veri sonuna 0 mum (R-PIV-1 her yanda N mum ister, en küçük N=2) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | diagonal | 7 | geçersiz | 5 | 2, 3, 4, 5 | geçersiz | R-FRC-3 (2, 3, 4, 5) | 0 | — | — | 33 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | diagonal | 7 | geçersiz | 2 | 2 | geçersiz | R-FRC-3 (1, 2, 3, 4, 5) | 0 | — | — | 16 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | wxyxz | 7 | geçersiz | 3 | 2, 3 | geçersiz | R-FRC-3 (X, XX, Z); R-WXY-2 (W, Y) | 0 | — | — | 35 | — | — | geçerli sayım ve aday yok |

## P19.3 — Çözünürlük göstergesi

Bacak uzunluğu mum sayısıdır (iki uç mum dahil). 'Görülebilir': en kısa bacağın içinde, analiz seviyelerinin en ince ölçeğinde (R-FRC-4: N/2, N/4, en az 2) en az 2 pivot var, yani alt ölçekte en az 3 bacak görünebilir (R-FRC-1, R-FRC-4). Parantezde en kısa bacaktaki iç pivot sayısı ve iç yapısı görülebilen bacak sayısı.

| Altın sayım | Yapı | En kısa bacak (mum) | Oto N | Oto N en ince ölçek | Oto N: en kısa bacak görülebilir | N_label | N_label en ince ölçek | N_label: en kısa bacak görülebilir |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | flat | 6 (B: 59→64) | 7 | 2 | hayır (iç pivot 0; 1/3 bacak) | — | — | — |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | diagonal | 4 (5: 331→334) | 9 | 2 | hayır (iç pivot 0; 0/5 bacak) | — | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | diagonal | 7 (4: 98→104) | 17 | 4 | hayır (iç pivot 1; 1/5 bacak) | 16 | 4 | hayır (iç pivot 1; 1/5 bacak) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | diagonal | 18 (4: 180→197) | 17 | 4 | evet (iç pivot 3; 4/5 bacak) | 28 | 7 | evet (iç pivot 3; 4/5 bacak) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | diagonal | 16 (1: 106→121) | 17 | 4 | hayır (iç pivot 0; 3/5 bacak) | — | — | — |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | wxy | 6 (Y: 77→82) | 18 | 4 | hayır (iç pivot 0; 1/3 bacak) | — | — | — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | diagonal | 4 (4: 326→329) | 7 | 2 | hayır (iç pivot 0; 1/5 bacak) | 5 | 2 | hayır (iç pivot 0; 1/5 bacak) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | diagonal | 2 (4: 309→310) | 7 | 2 | hayır (iç pivot 0; 0/5 bacak) | 2 | 2 | hayır (iç pivot 0; 0/5 bacak) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | wxyxz | 3 (W: 333→335) | 7 | 2 | hayır (iç pivot 0; 0/5 bacak) | 3 | 2 | hayır (iç pivot 0; 0/5 bacak) |

## P28.2 — Alt veride de doğrulanmayan bacaklar (R-FRC-5)

Her bacak tek bir satıra düşer: R-FRC-4 ile doğrulandı, R-FRC-5 (alt veri) ile doğrulandı ya da R-FRC-3 nedeni (oto N). (d) bacaklarında alt ölçek bazında durum: aranan ölçekte en iyi adayın yapısı ve düşen kuralları (kural(alt bacak)); 'R-PIV-6 dış mum' o ölçekte bacağın içinde tepe ve dibi aynı alt mumda olan bir mum var; 'uç aşılıyor (R-PIV-3)' ucun yanındaki aynı tür alt pivot uçtan daha uç (P28.5); 'arama sınırı' ölçekte 40'tan fazla pivot. Ölçekler alt mum birimindedir.

### Bacak sonuçları (oto N, tüm etiketler)

| Etiket | Alt | Bacak sayısı | R-FRC-4 | R-FRC-5 | (d) alt veride de doğrulanmadı |
| --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z | 5m | 3 | 0 | 0 | 3 |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z | 5m | 5 | 0 | 4 | 1 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1) | 1s | 15 | 6 | 0 | 9 |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z | 1s | 3 | 1 | 0 | 2 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z | 1m | 15 | 1 | 8 | 6 |
| toplam |  | 41 | 8 | 12 | 21 |

### (d) bacakları: alt ölçek bazında neden

| Altın sayım | Bacak | Barlar | Alt | Neden (R-FRC-5) | Alt ölçekler |
| --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | A | 50→59 | 5m | R-FRC-3 | ölçek 3: diagonal: R-DIA-3; ölçek 2: diagonal: R-FRC-3(3) |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | B | 59→64 | 5m | R-FRC-3 | ölçek 3: impulse: R-IMP-3(4); ölçek 2: zigzag: R-FRC-3(A) |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | C | 64→91 | 5m | R-FRC-3 | ölçek 3: arama sınırı; ölçek 2: arama sınırı |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 4 | 325→331 | 5m | R-FRC-3 | ölçek 4: atomik; ölçek 2: zigzag: R-FRC-3(A), R-FRC-3(B) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 1 | 50→70 | 1s | R-FRC-3 | ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 3 | 81→98 | 1s | R-FRC-3 | ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 4 | 98→104 | 1s | R-FRC-3 | ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 5 | 104→121 | 1s | R-FRC-3 | ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 4 | 180→197 | 1s | R-FRC-3 | ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 5 | 197→215 | 1s | R-FRC-3 | ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 1 | 106→121 | 1s | R-FRC-3 | ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 4 | 181→197 | 1s | R-FRC-3 | ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 5 | 197→215 | 1s | R-FRC-3 | ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | W | 50→61 | 1s | R-FRC-3 | ölçek 9: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | Y | 77→82 | 1s | R-FRC-3 | ölçek 9: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 3 | 318→326 | 1m | R-FRC-3 | ölçek 3: zigzag: R-FRC-3(A), R-ZZ-1(C); ölçek 2: R-PIV-6 dış mum |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 4 | 326→329 | 1m | R-FRC-3 | ölçek 3: R-PIV-6 dış mum; ölçek 2: R-PIV-6 dış mum |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 3 | 306→309 | 1m | R-FRC-3 | ölçek 3: R-PIV-6 dış mum; ölçek 2: R-PIV-6 dış mum |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 4 | 309→310 | 1m | R-FRC-3 | ölçek 3: R-PIV-6 dış mum; ölçek 2: R-PIV-6 dış mum |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | XX | 341→346 | 1m | R-FRC-3 | ölçek 3: zigzag: R-FRC-3(A), R-FRC-3(B); ölçek 2: R-PIV-6 dış mum |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | Z | 346→348 | 1m | R-FRC-3 | ölçek 3: atomik; ölçek 2: atomik |

## P17.3 — İnsan sayımlarının kural denetimi

Her altın sayım kendi mumlarında, aracın gördüğü ölçeklerde (R-PIV-5 oto N; sayım ölçekleri N, 2N, 4N ve R-FRC-4 doğrulama ölçekleri N/2, N/4) denetlenir. Sayım, tüm pivotlarını taşıyan en kaba ölçekte mevcut doğrulayıcılarla ve fraktal denetimle (her bacak için R-FRC-3, R-FRC-4 inişi; tüm bacaklar doğrulanırsa `check_wave_fractal`) değerlendirilir. Bir el pivotu hiçbir ölçekte pivot değilse düzeltilmez (R-DEC-3); sayım o zaman fiyat kurallarıyla ve bacak doğrulamasıyla raporlanır. 'Yalnız fiyat kuralları' sütunu yapı doğrulayıcısını el pivotlarının fiyatlarıyla, alt yapıdan bağımsız uygular.

### Özet tablo

| Altın sayım | Yapı | N | Sayım ölçeği | Sonuç | İhlaller (kural (bacak)) | Yalnız fiyat kuralları | Bacak: doğrulama ölçeği |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | flat | 7 (oto) | — | geçersiz (pivot ölçekte yok) | R-FRC-3 (A, B, C) | yok | A: —, B: —, C: — |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | diagonal | 9 (oto) | — | geçersiz (pivot ölçekte yok) | R-FRC-3 (4) | yok | 1: 4, 2: 4, 3: 2, 4: —, 5: 2 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | diagonal | 17 (oto) | 8 | geçersiz | R-FRC-3 (1, 3, 4, 5) | yok | 1: —, 2: 4, 3: —, 4: —, 5: — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | diagonal | 17 (oto) | 17 | geçersiz | R-FRC-3 (4, 5); R-DIA-3 | yok | 1: 8, 2: 8, 3: 8, 4: —, 5: — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | diagonal | 17 (oto) | — | geçersiz (pivot ölçekte yok) | R-FRC-3 (1, 4, 5) | yok | 1: —, 2: 8, 3: 8, 4: —, 5: — |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | wxy | 18 (oto) | — | geçersiz (pivot ölçekte yok) | R-FRC-3 (W, Y) | yok | W: —, X: 4, Y: — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | diagonal | 7 (oto) | 3 | geçersiz | R-FRC-3 (3, 4); R-DIA-3 | yok | 1: 2, 2: 3, 3: —, 4: —, 5: 3 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | diagonal | 7 (oto) | 2 | geçersiz | R-FRC-3 (3, 4); R-DIA-3 | yok | 1: 2, 2: 3, 3: —, 4: —, 5: 2 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | wxyxz | 7 (oto) | 3 | geçersiz | R-FRC-3 (XX, Z); R-WXY-2 (W, Y) | yok | W: 3, X: 3, Y: 3, XX: —, Z: — |

### Bacaklar (R-FRC-3/4)

| Altın sayım | Bacak | Barlar | Uç ölçeği | Doğrulama ölçeği | Doğrulanan yapı | R-FRC-3 nedeni | Neden |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | A | 50→59 | 7 | — | — | (d) alt veride de doğrulanmadı | alt veri 5m: ölçek 3: diagonal: R-DIA-3; ölçek 2: diagonal: R-FRC-3(3) \| üst: atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | B | 59→64 | 7 | — | — | (d) alt veride de doğrulanmadı | alt veri 5m: ölçek 3: impulse: R-IMP-3(4); ölçek 2: zigzag: R-FRC-3(A) \| üst: atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | C | 64→91 | — | — | — | (d) alt veride de doğrulanmadı | alt veri 5m: ölçek 3: arama sınırı; ölçek 2: arama sınırı \| üst: uç pivotlar hiçbir ölçekte birlikte yok |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 1 | 300→311 | 9 | 4 | diagonal | — | — |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 2 | 311→316 | 9 | 4 | corrective | — | — |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 3 | 316→325 | 4 | 2 | impulse | — | — |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 4 | 325→331 | 4 | — | — | (d) alt veride de doğrulanmadı | alt veri 5m: ölçek 4: atomik; ölçek 2: zigzag: R-FRC-3(A), R-FRC-3(B) \| üst: atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 5 | 331→334 | — | 2 | corrective | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 1 | 50→70 | 8 | — | — | (d) alt veride de doğrulanmadı | alt veri 1s: ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum \| üst: atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 2 | 70→81 | 8 | 4 | corrective | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 3 | 81→98 | 8 | — | — | (d) alt veride de doğrulanmadı | alt veri 1s: ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum \| üst: atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 4 | 98→104 | 8 | — | — | (d) alt veride de doğrulanmadı | alt veri 1s: ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum \| üst: atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 5 | 104→121 | 8 | — | — | (d) alt veride de doğrulanmadı | alt veri 1s: ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum \| üst: atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 1 | 50→121 | 34 | 8 | diagonal | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 2 | 121→142 | 34 | 8 | corrective | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 3 | 142→180 | 34 | 8 | corrective | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 4 | 180→197 | 17 | — | — | (d) alt veride de doğrulanmadı | alt veri 1s: ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum \| üst: R-PIV-6 dış mum: ölçek 8, 4 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 5 | 197→215 | 17 | — | — | (d) alt veride de doğrulanmadı | alt veri 1s: ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum \| üst: atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 1 | 106→121 | — | — | — | (d) alt veride de doğrulanmadı | alt veri 1s: ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum \| üst: uç pivotlar hiçbir ölçekte birlikte yok |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 2 | 121→142 | 34 | 8 | corrective | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 3 | 142→181 | 17 | 8 | corrective | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 4 | 181→197 | 17 | — | — | (d) alt veride de doğrulanmadı | alt veri 1s: ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum \| üst: R-PIV-6 dış mum: ölçek 8, 4 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 5 | 197→215 | 17 | — | — | (d) alt veride de doğrulanmadı | alt veri 1s: ölçek 8: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum \| üst: atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | W | 50→61 | 18 | — | — | (d) alt veride de doğrulanmadı | alt veri 1s: ölçek 9: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum \| üst: atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | X | 61→77 | 4 | 4 | corrective | — | — |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | Y | 77→82 | — | — | — | (d) alt veride de doğrulanmadı | alt veri 1s: ölçek 9: R-PIV-6 dış mum; ölçek 4: R-PIV-6 dış mum \| üst: uç pivotlar hiçbir ölçekte birlikte yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 1 | 300→314 | 3 | 2 | diagonal | — | — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 2 | 314→318 | 3 | 3 | corrective | — | — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 3 | 318→326 | 3 | — | — | (d) alt veride de doğrulanmadı | alt veri 1m: ölçek 3: zigzag: R-FRC-3(A), R-ZZ-1(C); ölçek 2: R-PIV-6 dış mum \| üst: atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 4 | 326→329 | 3 | — | — | (d) alt veride de doğrulanmadı | alt veri 1m: ölçek 3: R-PIV-6 dış mum; ölçek 2: R-PIV-6 dış mum \| üst: atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 5 | 329→333 | 3 | 3 | corrective | — | — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 1 | 300→304 | 2 | 2 | impulse, diagonal | — | — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 2 | 304→306 | 2 | 3 | corrective | — | — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 3 | 306→309 | 2 | — | — | (d) alt veride de doğrulanmadı | alt veri 1m: ölçek 3: R-PIV-6 dış mum; ölçek 2: R-PIV-6 dış mum \| üst: atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 4 | 309→310 | 2 | — | — | (d) alt veride de doğrulanmadı | alt veri 1m: ölçek 3: R-PIV-6 dış mum; ölçek 2: R-PIV-6 dış mum \| üst: atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 5 | 310→314 | 2 | 2 | corrective | — | — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | W | 333→335 | 3 | 3 | corrective | — | — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | X | 335→338 | 3 | 3 | corrective | — | — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | Y | 338→341 | 3 | 3 | corrective | — | — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | XX | 341→346 | 3 | — | — | (d) alt veride de doğrulanmadı | alt veri 1m: ölçek 3: zigzag: R-FRC-3(A), R-FRC-3(B); ölçek 2: R-PIV-6 dış mum \| üst: atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | Z | 346→348 | 3 | — | — | (d) alt veride de doğrulanmadı | alt veri 1m: ölçek 3: atomik; ölçek 2: atomik \| üst: atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |

### R-FRC-3 nedenleri: oto N ve N_label (P19.5)

Doğrulanamayan her bacak tek bir nedene ayrılır (P18.5; yalnızca raporlama, kural değişmedi). Öncelik: alt sayım arandıysa (c); aranmadıysa ve R-PIV-6 engeli varsa (b); en ince ölçeğe kadar atomikse (a); kalanlar 'diğer'. N_label sütunu yalnızca N_label'ı olan sayımları içerir; aynı sayımların oto N değerleri ayrı sütundadır.

| Neden | Oto N (tüm sayımlar) | Oto N (N_label'lı sayımlar) | N_label | Anlamı |
| --- | --- | --- | --- | --- |
| sayım | 9 | 5 | 5 | denetlenen altın sayım |
| (a) çözünürlük sınırı | 0 | 0 | 5 | bacak en ince R-FRC-4 ölçeğine kadar her ölçekte atomik (iç pivot yok) |
| (b) R-PIV-6 dış mum | 0 | 0 | 0 | iç yapı hiçbir ölçekte aranamadı; en az bir ölçekte bacak R-PIV-6 dış mumuna dokunuyor (başladığı, bittiği ya da içerdiği mum) |
| (c) gerçek yapı uyumsuzluğu | 0 | 0 | 0 | en az bir ölçekte iç pivot var ve alt sayım arandı, ama 3'lü/5'li olarak doğrulanmadı |
| (d) alt veride de doğrulanmadı | 21 | 12 | 14 | alt zaman dilimi mumları bacağın her mumunu kapsıyor; R-FRC-5 denendi, alt veride de doğrulanmadı (P28.2; neden bacak tablosunda) |
| diğer: uç pivotlar ortak ölçekte yok | 0 | 0 | 0 | bacağın iki ucu aynı ölçekte (aynı türde) pivot değil |
| diğer: alt ölçekte uç yok / bütçe | 0 | 0 | 0 | iniş, ince ölçekte eksik uç, derinlik bütçesi ya da arama sınırıyla durdu |
| toplam doğrulanamayan bacak | 21 | 12 | 19 | |

### El pivotlarının ölçeklerdeki karşılığı

| Altın sayım | Ölçekler | Pivotlar (etiket@bar tür: ölçekler) |
| --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | 2, 3, 7, 14, 28 | 0@50 L: 2, 3, 7, 14, 28; A@59 H: 2, 3, 7; B@64 L: 2, 3, 7; C@91 H: yok (veri sonuna 1 mum) |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 2, 4, 9, 18, 36 | 0@300 H: 2, 4, 9, 18; 1@311 L: 2, 4, 9; 2@316 H: 2, 4, 9; 3@325 L: 2, 4; 4@331 H: 2, 4; 5@334 L: yok (veri sonuna 1 mum) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 4, 8, 17, 34, 68 | 0@50 H: 4, 8, 17, 34; 1@70 L: 4, 8; 2@81 H: 4, 8; 3@98 L: 4, 8; 4@104 H: 4, 8; 5@121 L: 4, 8, 17, 34 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 4, 8, 17, 34, 68 | 0@50 H: 4, 8, 17, 34; 1@121 L: 4, 8, 17, 34; 2@142 H: 4, 8, 17, 34; 3@180 L: 4, 8, 17, 34; 4@197 H: 4, 8, 17; 5@215 L: 4, 8, 17 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 4, 8, 17, 34, 68 | 0@106 H: yok; 1@121 L: 4, 8, 17, 34; 2@142 H: 4, 8, 17, 34; 3@181 L: 4, 8, 17; 4@197 H: 4, 8, 17; 5@215 L: 4, 8, 17 |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | 4, 9, 18, 36, 72 | 0@50 L: 4, 9, 18; W@61 H: 4, 9, 18; X@77 L: 4; Y@82 H: yok (veri sonuna 0 mum) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 2, 3, 7, 14, 28 | 0@300 H: 2, 3, 7, 14, 28; 1@314 L: 2, 3; 2@318 H: 2, 3; 3@326 L: 2, 3; 4@329 H: 2, 3; 5@333 L: 2, 3, 7, 14, 28 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 2, 3, 7, 14, 28 | 0@300 H: 2, 3, 7, 14, 28; 1@304 L: 2; 2@306 H: 2; 3@309 L: 2; 4@310 H: 2; 5@314 L: 2, 3 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | 2, 3, 7, 14, 28 | 0@333 L: 2, 3, 7, 14, 28; W@335 H: 2, 3; X@338 L: 2, 3; Y@341 H: 2, 3; XX@346 L: 2, 3; Z@348 H: 2, 3, 7, 14, 28 |

## P17.4 — Araçla karşılaştırma

P18.4 (insan kararı): esas sonuç `full` (tüm CSV), `recent` ikincil sütundur. Analiz `/analyze` ile aynıdır (derinlik 2) ama tüm geçerli sayımlar sıralanır (`/analyze` en fazla 10 döndürür). Birebir: aynı kök yapı ve tüm pivot barları aynı. ±2 bar: aynı kök yapı, aynı pivot adedi, her pivot en fazla 2 bar farklı. Sıra, eşleşen en iyi sayımın sırasıdır. Eşleşme yoksa en yakın sayım ve bar farkları (araç − insan); hiç geçerli sayım yoksa en yakın reddedilen aday (P13.2 yakın-ıska araması) ve tüm ihlalleri verilir. tie_group, end_provisional ve en yakın sütunu full sonucuna aittir.

| Altın sayım | N | Derece | full geçerli | full birebir sıra | full ±2 bar sıra | tie_group | end_provisional | recent geçerli | recent birebir sıra | recent ±2 bar sıra | En yakın (full, eşleşme yoksa) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | oto → 7 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım ve aday yok |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | 10 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım ve aday yok |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | 15 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım ve aday yok |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | 20 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | oto → 9 | minor | 0 | — | — | — | — | 2 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 10 | minor | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 10, bar 134-168-190-248-262-316): 0 -166, 1 -143, 2 -126, 3 -77, 4 -69, 5 -18; ihlaller R-FRC-3 (1), R-FRC-3 (2) |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 15 | minor | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 15, bar 134-168-190-248-262-300): 0 -166, 1 -143, 2 -126, 3 -77, 4 -69, 5 -34; ihlaller R-FRC-3 (1), R-FRC-3 (2), R-FRC-3 (3), R-FRC-3 (4) |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 20 | minor | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 20, bar 134-168-190-248-262-300): 0 -166, 1 -143, 2 -126, 3 -77, 4 -69, 5 -34; ihlaller R-FRC-3 (1), R-FRC-3 (2), R-FRC-3 (4), R-DIA-3 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | oto → 17 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday zigzag (ölçek 34, bar 50-121-142-180): 0 +0, 5 +59; ihlaller R-ZZ-1 (C) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 10 | — | 0 | — | — | — | — | 16 | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 20, bar 50-121-142-180-197-215): 0 +0, 1 +51, 2 +61, 3 +82, 4 +93, 5 +94; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 15 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday zigzag (ölçek 30, bar 50-121-142-215): 0 +0, 5 +94; ihlaller R-ZZ-1 (C) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 20 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 20, bar 50-121-142-180-197-215): 0 +0, 1 +51, 2 +61, 3 +82, 4 +93, 5 +94; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | oto → 17 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday zigzag (ölçek 34, bar 50-121-142-180): 0 +0, 5 -35; ihlaller R-ZZ-1 (C) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 10 | — | 0 | — | — | — | — | 16 | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 20, bar 50-121-142-180-197-215): 0 +0, 1 +0, 2 +0, 3 +0, 4 +0, 5 +0; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 15 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday zigzag (ölçek 30, bar 50-121-142-215): 0 +0, 5 +0; ihlaller R-ZZ-1 (C) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 20 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 20, bar 50-121-142-180-197-215): 0 +0, 1 +0, 2 +0, 3 +0, 4 +0, 5 +0; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | oto → 17 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday zigzag (ölçek 34, bar 50-121-142-180): 0 -56, 5 -35; ihlaller R-ZZ-1 (C) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 10 | — | 0 | — | — | — | — | 16 | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 20, bar 50-121-142-180-197-215): 0 -56, 1 +0, 2 +0, 3 -1, 4 +0, 5 +0; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 15 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday zigzag (ölçek 30, bar 50-121-142-215): 0 -56, 5 +0; ihlaller R-ZZ-1 (C) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 20 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 20, bar 50-121-142-180-197-215): 0 -56, 1 +0, 2 +0, 3 -1, 4 +0, 5 +0; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | oto → 18 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | 10 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday wxy (ölçek 10, bar 15-32-50-61): 0 -35, W -29, X -27, Y -21; ihlaller R-FRC-3 (W), R-FRC-3 (X), R-WXY-2 (Y), R-WXY-3 (X) |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | 15 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım yok; en yakın reddedilen aday wxy (ölçek 15, bar 15-32-50-61): 0 -35, W -29, X -27, Y -21; ihlaller R-FRC-3 (W), R-WXY-2 (Y), R-WXY-3 (X) |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | 20 | — | 0 | — | — | — | — | 0 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | oto → 7 | micro | 14 | — | — | — | — | 97 | — | — | #4 diagonal: 0 -251, 1 -236, 2 -229, 3 -182, 4 -142, 5 +15 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 10 | micro | 0 | — | — | — | — | 28 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 15 | micro | 0 | — | — | — | — | 4 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 20 | micro | 0 | — | — | — | — | 0 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | oto → 7 | submicro | 14 | — | — | — | — | 97 | — | — | #4 diagonal: 0 -251, 1 -226, 2 -217, 3 -165, 4 -123, 5 +34 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 10 | submicro | 0 | — | — | — | — | 28 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 15 | submicro | 0 | — | — | — | — | 4 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 20 | submicro | 0 | — | — | — | — | 0 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | oto → 7 | micro | 14 | — | — | — | — | 97 | — | — | #4 diagonal (yapı diagonal): 0 -284, W -257, X -249, Y -197, XX -159, Z +0 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | 10 | micro | 0 | — | — | — | — | 28 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | 15 | micro | 0 | — | — | — | — | 4 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | 20 | micro | 0 | — | — | — | — | 0 | — | — | geçerli sayım ve aday yok |

### Alt sayımlar (P18.4)

`parent_id` dolu her altın sayım, kök olarak karşılaştırılmasının yanında aracın ağacında da aranır: aynı üst bacağın (`parent_label`) alt yapısı, yani o etiketi taşıyan, uçları üst bacağın uçlarına ±2 bar içinde olan kök olmayan düğüm (her derinlikte). Birebir / ±2 bar ölçütleri kökteki gibidir; sıra, düğümü içeren kök sayımın sırasıdır.

| Alt sayım | Üst sayım | Bacak | Derece | N | Yapı | full birebir sıra | full ±2 bar sıra | recent birebir sıra | recent ±2 bar sıra | Araçtaki bacağın alt yapısı (full, eşleşme yoksa) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 1 (300→314) | submicro | oto → 7 | diagonal | — | — | — | — | araçta bu bacak yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 1 (300→314) | submicro | 10 | diagonal | — | — | — | — | araçta bu bacak yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 1 (300→314) | submicro | 15 | diagonal | — | — | — | — | araçta bu bacak yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 1 (300→314) | submicro | 20 | diagonal | — | — | — | — | araçta bu bacak yok |

## P17.6 — `data/xrp_c_5m.csv`

P17'de atlanan testler (P18.6'da kaldırıldı):
- `tests/test_golden_xrp_pivots.py::test_golden_xrp_real_ohlcv_when_provided_in_data_dir`
- `tests/test_fractal_verification.py::test_invariant_5_real_xrp_has_no_zigzag_with_three_leg_impulses`

P18.6: aynı değişmezler kaynağı bilinen veriyle sınanıyor (atlanan test yok):
- `tests/test_golden_xrp_pivots.py::test_gold_counts_are_reproduced_by_their_count_scale_pivots`
- `tests/test_fractal_verification.py::test_invariant_5_real_xrp_has_no_zigzag_with_three_leg_impulses (data/xrpusdt_5m.csv)`
- `tests/test_fractal_verification.py::test_invariant_5_gold_set_has_no_zigzag_with_three_leg_impulses`

`data/xrp_c_5m.csv` yok.
Elde tek XRP 5m verisi `data/xrpusdt_5m.csv`: 1000 mum, 2026-12-01 12:30 – 2026-12-04 23:45 UTC. N=25 pivotlarında ekran görüntüsünden çıkarılan altın yapı (14 pivot, tür dizisi + göreli fiyat sırası): **bulunamadı** (hiçbir alt pencerede).
