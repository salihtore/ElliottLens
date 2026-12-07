# P18 — Altın etiket kümesi raporu

Üretim (yeniden üretilebilir, elle düzenlenmez):

```
.venv312/Scripts/python.exe scripts/gold_report.py --phase P18 --out docs/quality/P18_gold_report.md
```

Altın küme: `data/labels` (biçim: `docs/contracts/label_format.md`, schema_version 1 ve 2; v1 içe aktarımda v2'ye dönüştürülür). Kural belgesi değiştirilmedi; tablolar yalnızca raporlar.

P18 ekleri (P17 biçimine): P18.3 içe aktarım tablosu (schema_version 1 ve 2, v1 → v2 uyarıları), P18.4 karşılaştırması (`full` esas, `recent` ikincil sütun, derece, alt sayımlar) ve P18.5 R-FRC-3 nedenleri. Diyagonal tek yapıdır (R-DIA-2), üçlü üç `wxyxz` W-X-Y-XX-Z'dir (R-WXY-5).

## Özet

- Etiket dosyası: 5 (5 geçerli); altın sayım: 9.
- P17.3 sonuç: geçersiz 5, geçersiz (pivot ölçekte yok) 4.
- R-FRC-3 nedenleri (doğrulanamayan bacak): (a) çözünürlük sınırı 27, (b) R-PIV-6 dış mum 2, (c) gerçek yapı uyumsuzluğu 0, diğer: uç pivotlar ortak ölçekte yok 4, diğer: alt ölçekte uç yok / bütçe 0.
- P17.3 ihlal edilen kurallar (sayım adedi): R-DIA-3 1, R-FRC-3 9.
- P17.4/P18.4 (full esas): 36 analiz (altın sayım × N); geçerli sayım bulunan 3; birebir eşleşme 0; ±2 bar eşleşme 0; analiz hatası 0.
- recent (ikincil): geçerli sayım bulunan 13; birebir eşleşme 0; ±2 bar eşleşme 0; analiz hatası 0.
- Alt sayımlar (P18.4, full): 4 analiz; araç ağacında aynı bacakta birebir 0, ±2 bar 0.

## Altın küme

| JSON | CSV | Durum | Sembol | Aralık | Mum | Sayım |
| --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z.json | AVAXUSDT_1h_20261202T2100Z_20261206T1700Z.csv | geçerli | AVAXUSDT | 1h | 93 | 1 |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z.json | SOLUSDT_15m_20261203T1330Z_20261207T0115Z.csv | geçerli | SOLUSDT | 15m | 336 | 1 |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1).json | SOLUSDT_1m_20261206T1545Z_20261206T1952Z.csv | geçerli | SOLUSDT | 1m | 248 | 3 |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z.json | SOLUSDT_1m_20261206T1830Z_20261206T1952Z.csv | geçerli | SOLUSDT | 1m | 83 | 1 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z.json | SOLUSDT_5m_20261205T1535Z_20261206T2320Z.csv | geçerli | SOLUSDT | 5m | 382 | 3 |

## P18.3 — İçe aktarım (schema_version 1 ve 2)

v1 dosyaları sözleşmenin 'v1 → v2 farkları' bölümüne göre v2'ye dönüştürülür: derece metni listedeki bir adla eşleşmezse null (LBL-V1-DEGREE), `leading_diagonal` / `ending_diagonal` → `diagonal` (LBL-V1-DIAGONAL). Uyarılar içe aktarımı engellemez.

| JSON | Sürüm | Sayım | Yapılar | Dereceler | Uyarılar (v1 → v2) |
| --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z.json | 1 | 1 | flat | — | c1: LBL-V1-DEGREE |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z.json | 2 | 1 | diagonal | minor | yok |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1).json | 1 | 3 | diagonal, diagonal, diagonal | —, —, — | c1: LBL-V1-DIAGONAL; c1: LBL-V1-DEGREE; c2: LBL-V1-DIAGONAL; c2: LBL-V1-DEGREE; c3: LBL-V1-DIAGONAL; c3: LBL-V1-DEGREE |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z.json | 1 | 1 | wxy | — | c1: LBL-V1-DEGREE |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z.json | 2 | 3 | diagonal, diagonal, wxyxz | micro, submicro, micro | yok |

## P17.3 — İnsan sayımlarının kural denetimi

Her altın sayım kendi mumlarında, aracın gördüğü ölçeklerde (R-PIV-5 oto N; sayım ölçekleri N, 2N, 4N ve R-FRC-4 doğrulama ölçekleri N/2, N/4) denetlenir. Sayım, tüm pivotlarını taşıyan en kaba ölçekte mevcut doğrulayıcılarla ve fraktal denetimle (her bacak için R-FRC-3, R-FRC-4 inişi; tüm bacaklar doğrulanırsa `check_wave_fractal`) değerlendirilir. Bir el pivotu hiçbir ölçekte pivot değilse düzeltilmez (R-DEC-3); sayım o zaman fiyat kurallarıyla ve bacak doğrulamasıyla raporlanır. 'Yalnız fiyat kuralları' sütunu yapı doğrulayıcısını el pivotlarının fiyatlarıyla, alt yapıdan bağımsız uygular.

### Özet tablo

| Altın sayım | Yapı | N | Sayım ölçeği | Sonuç | İhlaller (kural (bacak)) | Yalnız fiyat kuralları | Bacak: doğrulama ölçeği |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | flat | 7 (oto) | — | geçersiz (pivot ölçekte yok) | R-FRC-3 (A, B, C) | yok | A: —, B: —, C: — |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | diagonal | 9 (oto) | — | geçersiz (pivot ölçekte yok) | R-FRC-3 (1, 2, 3, 4, 5) | yok | 1: —, 2: —, 3: —, 4: —, 5: — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1 | diagonal | 17 (oto) | 8 | geçersiz | R-FRC-3 (1, 3, 4, 5) | yok | 1: —, 2: 4, 3: —, 4: —, 5: — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2 | diagonal | 17 (oto) | 17 | geçersiz | R-FRC-3 (4, 5); R-DIA-3 | yok | 1: 8, 2: 8, 3: 8, 4: —, 5: — |
| SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3 | diagonal | 17 (oto) | — | geçersiz (pivot ölçekte yok) | R-FRC-3 (1, 4, 5) | yok | 1: —, 2: 8, 3: 8, 4: —, 5: — |
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1 | wxy | 18 (oto) | — | geçersiz (pivot ölçekte yok) | R-FRC-3 (W, Y) | yok | W: —, X: 4, Y: — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | diagonal | 7 (oto) | 3 | geçersiz | R-FRC-3 (2, 3, 4, 5) | yok | 1: 2, 2: —, 3: —, 4: —, 5: — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | diagonal | 7 (oto) | 2 | geçersiz | R-FRC-3 (1, 2, 3, 4, 5) | yok | 1: —, 2: —, 3: —, 4: —, 5: — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | wxyxz | 7 (oto) | 3 | geçersiz | R-FRC-3 (W, X, Y, XX, Z) | yok | W: —, X: —, Y: —, XX: —, Z: — |

### Bacaklar (R-FRC-3/4)

| Altın sayım | Bacak | Barlar | Uç ölçeği | Doğrulama ölçeği | Doğrulanan yapı | R-FRC-3 nedeni | Neden |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | A | 50→59 | 7 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | B | 59→64 | 7 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1 | C | 64→91 | — | — | — | diğer: uç pivotlar ortak ölçekte yok | uç pivotlar hiçbir ölçekte birlikte yok |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 1 | 300→311 | 9 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 2 | 311→316 | 9 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 3 | 316→325 | 4 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 4 | 325→331 | 4 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1 | 5 | 331→334 | — | — | — | diğer: uç pivotlar ortak ölçekte yok | uç pivotlar hiçbir ölçekte birlikte yok |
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
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 1 | 300→314 | 3 | 2 | diagonal | — | — |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 2 | 314→318 | 3 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 3 | 318→326 | 3 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 4 | 326→329 | 3 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 5 | 329→333 | 3 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 1 | 300→304 | 2 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 2 | 304→306 | 2 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 3 | 306→309 | 2 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 4 | 309→310 | 2 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 5 | 310→314 | 2 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | W | 333→335 | 3 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | X | 335→338 | 3 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | Y | 338→341 | 3 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | XX | 341→346 | 3 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | Z | 346→348 | 3 | — | — | (a) çözünürlük sınırı | atomik (ölçek 2 dahil hiçbir ölçekte iç pivot yok) |

### R-FRC-3 nedenleri (P18.5)

Doğrulanamayan her bacak tek bir nedene ayrılır (yalnızca raporlama; kural değişmedi). Öncelik: alt sayım arandıysa (c); aranmadıysa ve R-PIV-6 engeli varsa (b); en ince ölçeğe kadar atomikse (a); kalanlar 'diğer'.

| Neden | Bacak sayısı | Anlamı |
| --- | --- | --- |
| (a) çözünürlük sınırı | 27 | bacak en ince R-FRC-4 ölçeğine kadar her ölçekte atomik (iç pivot yok) |
| (b) R-PIV-6 dış mum | 2 | iç yapı hiçbir ölçekte aranamadı; en az bir ölçekte bacak R-PIV-6 dış mumuna dokunuyor (başladığı, bittiği ya da içerdiği mum) |
| (c) gerçek yapı uyumsuzluğu | 0 | en az bir ölçekte iç pivot var ve alt sayım arandı, ama 3'lü/5'li olarak doğrulanmadı |
| diğer: uç pivotlar ortak ölçekte yok | 4 | bacağın iki ucu aynı ölçekte (aynı türde) pivot değil |
| diğer: alt ölçekte uç yok / bütçe | 0 | iniş, ince ölçekte eksik uç, derinlik bütçesi ya da arama sınırıyla durdu |
| toplam doğrulanamayan bacak | 33 | |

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
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | oto → 7 | micro | 6 | — | — | — | — | 39 | — | — | #4 diagonal: 0 -251, 1 -236, 2 -229, 3 -182, 4 -142, 5 +15 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 10 | micro | 0 | — | — | — | — | 20 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 15 | micro | 0 | — | — | — | — | 4 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1 | 20 | micro | 0 | — | — | — | — | 0 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | oto → 7 | submicro | 6 | — | — | — | — | 39 | — | — | #4 diagonal: 0 -251, 1 -226, 2 -217, 3 -165, 4 -123, 5 +34 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 10 | submicro | 0 | — | — | — | — | 20 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 15 | submicro | 0 | — | — | — | — | 4 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2 | 20 | submicro | 0 | — | — | — | — | 0 | — | — | geçerli sayım ve aday yok |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | oto → 7 | micro | 6 | — | — | — | — | 39 | — | — | #4 diagonal (yapı diagonal): 0 -284, W -257, X -249, Y -197, XX -159, Z +0 |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3 | 10 | micro | 0 | — | — | — | — | 20 | — | — | geçerli sayım ve aday yok |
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
