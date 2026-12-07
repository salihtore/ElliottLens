# P17 — Altın etiket kümesi raporu

Üretim (yeniden üretilebilir, elle düzenlenmez):

```
.venv312/Scripts/python.exe scripts/gold_report.py --out docs/quality/P17_gold_report.md
```

Altın küme: `data/labels` (biçim: `docs/contracts/label_format.md`, schema_version 1). Kural belgesi değiştirilmedi; tablolar yalnızca raporlar.

## Özet

- Etiket dosyası: 3 (3 geçerli); altın sayım: 5.
- P17.3 sonuç: geçersiz 2, geçersiz (pivot ölçekte yok) 3.
- R-FRC-3 nedenleri (doğrulanamayan bacak): (a) çözünürlük sınırı 9, (b) R-PIV-6 dış mum 2, (c) gerçek yapı uyumsuzluğu 0, diğer: uç pivotlar ortak ölçekte yok 3, diğer: alt ölçekte uç yok / bütçe 0.
- P17.3 ihlal edilen kurallar (sayım adedi): R-DIA-3 1, R-FRC-3 5.
- P17.4: 20 analiz (altın sayım × N); geçerli sayım bulunan 3; birebir eşleşme 0; ±2 bar eşleşme 0; analiz hatası 0.

## Altın küme

| JSON | CSV | Durum | Sembol | Aralık | Mum | Sayım |
| --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z.json | AVAXUSDT_1h_20261202T2100Z_20261206T1700Z.csv | geçerli | AVAXUSDT | 1h | 93 | 1 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1).json | SOLUSDT_1m_20261206T1545Z_20261206T1952Z.csv | geçerli | SOLUSDT | 1m | 248 | 3 |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z.json | SOLUSDT_1m_20261206T1830Z_20261206T1952Z.csv | geçerli | SOLUSDT | 1m | 83 | 1 |

## P17.3 — İnsan sayımlarının kural denetimi

Her altın sayım kendi mumlarında, aracın gördüğü ölçeklerde (R-PIV-5 oto N; sayım ölçekleri N, 2N, 4N ve R-FRC-4 doğrulama ölçekleri N/2, N/4) denetlenir. Sayım, tüm pivotlarını taşıyan en kaba ölçekte mevcut doğrulayıcılarla ve fraktal denetimle (her bacak için R-FRC-3, R-FRC-4 inişi; tüm bacaklar doğrulanırsa `check_wave_fractal`) değerlendirilir. Bir el pivotu hiçbir ölçekte pivot değilse düzeltilmez (R-DEC-3); sayım o zaman fiyat kurallarıyla ve bacak doğrulamasıyla raporlanır. 'Yalnız fiyat kuralları' sütunu yapı doğrulayıcısını el pivotlarının fiyatlarıyla, alt yapıdan bağımsız uygular.

### Özet tablo

| Altın sayım | Yapı | N | Sayım ölçeği | Sonuç | İhlaller (kural (bacak)) | Yalnız fiyat kuralları | Bacak: doğrulama ölçeği |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | flat | 7 (oto) | — | geçersiz (pivot ölçekte yok) | R-FRC-3 (A, B, C) | yok | A: —, B: —, C: — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | leading_diagonal | 17 (oto) | 8 | geçersiz | R-FRC-3 (1, 3, 4, 5) | yok | 1: —, 2: 4, 3: —, 4: —, 5: — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | leading_diagonal | 17 (oto) | 17 | geçersiz | R-FRC-3 (4, 5); R-DIA-3 | yok | 1: 8, 2: 8, 3: 8, 4: —, 5: — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | ending_diagonal | 17 (oto) | — | geçersiz (pivot ölçekte yok) | R-FRC-3 (1, 4, 5) | yok | 1: —, 2: 8, 3: 8, 4: —, 5: — |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | wxy | 18 (oto) | — | geçersiz (pivot ölçekte yok) | R-FRC-3 (W, Y) | yok | W: —, X: 4, Y: — |

### Bacaklar (R-FRC-3/4)

| Altın sayım | Bacak | Barlar | Uç ölçeği | Doğrulama ölçeği | Doğrulanan yapı | R-FRC-3 nedeni | Neden |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | A | 50→59 | 7 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | B | 59→64 | 7 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | C | 64→91 | — | — | — | diğer: uç pivotlar ortak ölçekte yok | uç pivotlar hiçbir ölçekte birlikte yok |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 1 | 50→70 | 8 | — | — | (a) çözünürlük sınırı | atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 2 | 70→81 | 8 | 4 | corrective | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 3 | 81→98 | 8 | — | — | (a) çözünürlük sınırı | atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 4 | 98→104 | 8 | — | — | (a) çözünürlük sınırı | atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 5 | 104→121 | 8 | — | — | (a) çözünürlük sınırı | atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 1 | 50→121 | 34 | 8 | diagonal | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 2 | 121→142 | 34 | 8 | corrective | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 3 | 142→180 | 34 | 8 | corrective | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 4 | 180→197 | 17 | — | — | (b) R-PIV-6 dış mum | R-PIV-6 dış mum: ölçek 8, 4 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 5 | 197→215 | 17 | — | — | (a) çözünürlük sınırı | atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 1 | 106→121 | — | — | — | diğer: uç pivotlar ortak ölçekte yok | uç pivotlar hiçbir ölçekte birlikte yok |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 2 | 121→142 | 34 | 8 | corrective | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 3 | 142→181 | 17 | 8 | corrective | — | — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 4 | 181→197 | 17 | — | — | (b) R-PIV-6 dış mum | R-PIV-6 dış mum: ölçek 8, 4 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 5 | 197→215 | 17 | — | — | (a) çözünürlük sınırı | atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | W | 50→61 | 18 | — | — | (a) çözünürlük sınırı | atomik (ölçek 4 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | X | 61→77 | 4 | 4 | corrective | — | — |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | Y | 77→82 | — | — | — | diğer: uç pivotlar ortak ölçekte yok | uç pivotlar hiçbir ölçekte birlikte yok |

### R-FRC-3 nedenleri (P18.5)

Doğrulanamayan her bacak tek bir nedene ayrılır (yalnızca raporlama; kural değişmedi). Öncelik: alt sayım arandıysa (c); aranmadıysa ve R-PIV-6 engeli varsa (b); en ince ölçeğe kadar atomikse (a); kalanlar 'diğer'.

| Neden | Bacak sayısı | Anlamı |
| --- | --- | --- |
| (a) çözünürlük sınırı | 9 | bacak en ince R-FRC-4 ölçeğine kadar her ölçekte atomik (iç pivot yok) |
| (b) R-PIV-6 dış mum | 2 | iç yapı hiçbir ölçekte aranamadı; en az bir ölçekte bacak R-PIV-6 dış mumuna dokunuyor (başladığı, bittiği ya da içerdiği mum) |
| (c) gerçek yapı uyumsuzluğu | 0 | en az bir ölçekte iç pivot var ve alt sayım arandı, ama 3'lü/5'li olarak doğrulanmadı |
| diğer: uç pivotlar ortak ölçekte yok | 3 | bacağın iki ucu aynı ölçekte (aynı türde) pivot değil |
| diğer: alt ölçekte uç yok / bütçe | 0 | iniş, ince ölçekte eksik uç, derinlik bütçesi ya da arama sınırıyla durdu |
| toplam doğrulanamayan bacak | 14 | |

### El pivotlarının ölçeklerdeki karşılığı

| Altın sayım | Ölçekler | Pivotlar (etiket@bar tür: ölçekler) |
| --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | 2, 3, 7, 14, 28 | 0@50 L: 2, 3, 7, 14, 28; A@59 H: 2, 3, 7; B@64 L: 2, 3, 7; C@91 H: yok (veri sonuna 1 mum) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 4, 8, 17, 34, 68 | 0@50 H: 4, 8, 17, 34; 1@70 L: 4, 8; 2@81 H: 4, 8; 3@98 L: 4, 8; 4@104 H: 4, 8; 5@121 L: 4, 8, 17, 34 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 4, 8, 17, 34, 68 | 0@50 H: 4, 8, 17, 34; 1@121 L: 4, 8, 17, 34; 2@142 H: 4, 8, 17, 34; 3@180 L: 4, 8, 17, 34; 4@197 H: 4, 8, 17; 5@215 L: 4, 8, 17 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 4, 8, 17, 34, 68 | 0@106 H: yok; 1@121 L: 4, 8, 17, 34; 2@142 H: 4, 8, 17, 34; 3@181 L: 4, 8, 17; 4@197 H: 4, 8, 17; 5@215 L: 4, 8, 17 |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | 4, 9, 18, 36, 72 | 0@50 L: 4, 9, 18; W@61 H: 4, 9, 18; X@77 L: 4; Y@82 H: yok (veri sonuna 0 mum) |

## P17.4 — Araçla karşılaştırma

Analiz `/analyze` varsayılanıyla aynıdır (recent, derinlik 2) ama tüm geçerli sayımlar sıralanır (`/analyze` en fazla 10 döndürür). Birebir: aynı kök yapı ve tüm pivot barları aynı. ±2 bar: aynı kök yapı, aynı pivot adedi, her pivot en fazla 2 bar farklı. Sıra, eşleşen en iyi sayımın sırasıdır. Eşleşme yoksa en yakın sayım ve bar farkları (araç − insan); hiç geçerli sayım yoksa en yakın reddedilen aday (P13.2 yakın-ıska araması) ve tüm ihlalleri verilir.

| Altın sayım | N | Geçerli sayım | Birebir sıra | ±2 bar sıra | tie_group | end_provisional | En yakın (eşleşme yoksa) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | oto → 7 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday flat (ölçek 7, bar 24-50-59-64): 0 -26, A -9, B -5, C -27; ihlaller R-FRC-3 (B), R-FRC-3 (C), R-FLT-2 (B) |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | 10 | 0 | — | — | — | — | geçerli sayım ve aday yok |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | 15 | 0 | — | — | — | — | geçerli sayım ve aday yok |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | 20 | 0 | — | — | — | — | geçerli sayım ve aday yok |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | oto → 17 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 17, bar 121-142-180-197-215-226): 0 +71, 1 +72, 2 +99, 3 +99, 4 +111, 5 +105; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5), R-DIA-1 (3), R-DIA-6 (2), R-DIA-2 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 10 | 16 | — | — | — | — | #1 zigzag (yapı zigzag): 0 +0, 5 +94 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 15 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 15, bar 98-104-121-142-215-226): 0 +48, 1 +34, 2 +40, 3 +44, 4 +111, 5 +105; ihlaller R-FRC-3 (1), R-FRC-3 (2), R-DIA-6 (2), R-DIA-2 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | 20 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 20, bar 50-121-142-180-197-215): 0 +0, 1 +51, 2 +61, 3 +82, 4 +93, 5 +94; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | oto → 17 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 17, bar 121-142-180-197-215-226): 0 +71, 1 +21, 2 +38, 3 +17, 4 +18, 5 +11; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5), R-DIA-1 (3), R-DIA-6 (2), R-DIA-2 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 10 | 16 | — | — | — | — | #1 zigzag (yapı zigzag): 0 +0, 5 +0 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 15 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 15, bar 98-104-121-142-215-226): 0 +48, 1 -17, 2 -21, 3 -38, 4 +18, 5 +11; ihlaller R-FRC-3 (1), R-FRC-3 (2), R-DIA-6 (2), R-DIA-2 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | 20 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 20, bar 50-121-142-180-197-215): 0 +0, 1 +0, 2 +0, 3 +0, 4 +0, 5 +0; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | oto → 17 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 17, bar 121-142-180-197-215-226): 0 +15, 1 +21, 2 +38, 3 +16, 4 +18, 5 +11; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5), R-DIA-1 (3), R-DIA-6 (2), R-DIA-2 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 10 | 16 | — | — | — | — | #1 zigzag (yapı zigzag): 0 -56, 5 +0 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 15 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 15, bar 98-104-121-142-215-226): 0 -8, 1 -17, 2 -21, 3 -39, 4 +18, 5 +11; ihlaller R-FRC-3 (1), R-FRC-3 (2), R-DIA-6 (2), R-DIA-2 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | 20 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday diagonal (ölçek 20, bar 50-121-142-180-197-215): 0 -56, 1 +0, 2 +0, 3 -1, 4 +0, 5 +0; ihlaller R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | oto → 18 | 0 | — | — | — | — | geçerli sayım ve aday yok |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | 10 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday wxy (ölçek 10, bar 15-32-50-61): 0 -35, W -29, X -27, Y -21; ihlaller R-FRC-3 (W), R-FRC-3 (X), R-WXY-2 (Y), R-WXY-3 (X) |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | 15 | 0 | — | — | — | — | geçerli sayım yok; en yakın reddedilen aday wxy (ölçek 15, bar 15-32-50-61): 0 -35, W -29, X -27, Y -21; ihlaller R-FRC-3 (W), R-WXY-2 (Y), R-WXY-3 (X) |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | 20 | 0 | — | — | — | — | geçerli sayım ve aday yok |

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
