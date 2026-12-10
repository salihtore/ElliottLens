# P29 — Alt veride R-PIV-6 dış mum teşhisi

Üretim (yeniden üretilebilir, elle düzenlenmez):

```
.venv312/Scripts/python.exe scripts/piv6_lower_report.py --out docs/quality/P29_piv6_lower.md
```

Yalnızca ölçüm: motor, pivotlar ve kural belgesi değişmedi. Oto N, `data/labels`.

## P29.1 — Güncel veriyle P28 raporu

Veri: `data/labels`, genişletilmiş backfill'den sonra (2026-12-10 16:51); kopyası `data/labels_snapshots/P29`. P28'e göre yalnızca 5 alt CSV değişti: iki uca tam üst mumlar halinde mum eklendi (AVAX 5m 504 → 528, SOL 5m 105 → 117, SOL 1m 245 → 255, SOL 1s 9960 → 10080 ve 1980 → 2100). Eski alt mumların hiçbiri silinmedi ya da değişmedi.

`gold_report.py --phase P28 --out gold_tmp.md` bu veriyle çalıştırıldı: çıktı dondurulmuş `P28_gold_report.md` ile satır satır aynı, **fark yok**. Eklenen mumlar ilk pivottan önce ve son pivottan sonra; bacak uçları da P28.5'ten beri pay olmadan pivot sayılıyor. Bu veride pay hiçbir bacağın sonucunu değiştirmedi. Canlı veri testleri yeşil; tick uyarıları aynı 3 satır. Aşağıdaki dış mum ölçümü de P28 ve P29 verisiyle aynı sonucu verir.

## P29.2 — Dış mum sınıfları

Alt veride doğrulanmayan (d) bacak: 21. R-PIV-6'ya en az bir alt ölçekte takılan: 16 (15 farklı bar aralığı), her alt ölçekte takılan: 14. Takılan (bacak, ölçek): 30; 7 tanesinde dış mum bacağın ucunda, 23 tanesinde yalnızca içinde.

Dış mum: o alt ölçekte hem tepe hem dip pivotu olan alt mum. Her mum tek sınıfa girer, öncelik (iii), (ii), (i). Eşit fitil grubu, pivot motorunun `tie_group`'udur: fiyatı tam eşit, art arda gelen aynı tür pivotlar (aralarında karşı tür pivot olabilir). 'Geçiş' aynı mumu her bacak ve ölçekte ayrı sayar. 'İndirgemeden sonra da tepe+dip': ayrıştırıcının eşit fitil indirgemesi (`_sanitize_ties`: uç olan üye, yoksa ilki) uygulandığında mum yine iki pivotu birden taşıyor.

| Sınıf | Geçiş | Farklı (dosya, ölçek, mum) | İçeren (bacak, ölçek) | Tepe ve dibin ikisi de eşit fitilli | Eşit fitil indirgemesinden sonra da tepe+dip |
| --- | --- | --- | --- | --- | --- |
| (i) gerçek tek mum tepe+dip | 1 | 1 | 1 | 0 | 1 |
| (ii) eşit fitil grubu üyesi (R-PIV-2) | 251 | 162 | 29 | 210 | 136 |
| (iii) düz mum (high == low) | 0 | 0 | 0 | 0 | 0 |
| toplam | 252 | 163 | 30 | 210 | 137 |

### Örnekler

| Sınıf | Altın sayım | Bacak | Alt, ölçek | Mum (UTC) | High / Low | Eşit fitilli |
| --- | --- | --- | --- | --- | --- | --- |
| (i) gerçek tek mum tepe+dip | SOLUSDT_5m 20261205T1535Z#c1 | 3 | 1m, 2 | 2026-12-06 18:37:00 | 61.68 / 61.6 | yok |
| (ii) eşit fitil grubu üyesi (R-PIV-2) | SOLUSDT_1m 20261206T1545Z (1)#c1 | 1 | 1s, 8 | 2026-12-06 16:48:16 | 62.35 / 62.33 | H |
| (ii) eşit fitil grubu üyesi (R-PIV-2) | SOLUSDT_1m 20261206T1545Z (1)#c1 | 3 | 1s, 8 | 2026-12-06 17:14:33 | 62.17 / 62.15 | H, L |
| (ii) eşit fitil grubu üyesi (R-PIV-2) | SOLUSDT_1m 20261206T1545Z (1)#c1 | 4 | 1s, 8 | 2026-12-06 17:24:52 | 61.9 / 61.88 | L |
| (iii) düz mum (high == low) | yok |  |  |  |  |  |

### (Bacak, ölçek) bazında

| Altın sayım | Bacak | Barlar | Alt | Ölçek | (i) | (ii) | (iii) | Dış mum bacak ucunda |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 1 | 50→70 | 1s | 8 | 0 | 3 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 1 | 50→70 | 1s | 4 | 0 | 18 | 0 | evet |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 3 | 81→98 | 1s | 8 | 0 | 1 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 3 | 81→98 | 1s | 4 | 0 | 10 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 4 | 98→104 | 1s | 8 | 0 | 2 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 4 | 98→104 | 1s | 4 | 0 | 7 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 5 | 104→121 | 1s | 8 | 0 | 2 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 5 | 104→121 | 1s | 4 | 0 | 22 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c2 | 4 | 180→197 | 1s | 8 | 0 | 5 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c2 | 4 | 180→197 | 1s | 4 | 0 | 21 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c2 | 5 | 197→215 | 1s | 8 | 0 | 8 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c2 | 5 | 197→215 | 1s | 4 | 0 | 32 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c3 | 1 | 106→121 | 1s | 8 | 0 | 2 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c3 | 1 | 106→121 | 1s | 4 | 0 | 19 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c3 | 4 | 181→197 | 1s | 8 | 0 | 5 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c3 | 4 | 181→197 | 1s | 4 | 0 | 21 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c3 | 5 | 197→215 | 1s | 8 | 0 | 8 | 0 | hayır |
| SOLUSDT_1m 20261206T1545Z (1)#c3 | 5 | 197→215 | 1s | 4 | 0 | 32 | 0 | hayır |
| SOLUSDT_1m 20261206T1830Z#c1 | W | 50→61 | 1s | 9 | 0 | 3 | 0 | hayır |
| SOLUSDT_1m 20261206T1830Z#c1 | W | 50→61 | 1s | 4 | 0 | 19 | 0 | hayır |
| SOLUSDT_1m 20261206T1830Z#c1 | Y | 77→82 | 1s | 9 | 0 | 1 | 0 | hayır |
| SOLUSDT_1m 20261206T1830Z#c1 | Y | 77→82 | 1s | 4 | 0 | 3 | 0 | evet |
| SOLUSDT_5m 20261205T1535Z#c1 | 3 | 318→326 | 1m | 2 | 1 | 0 | 0 | hayır |
| SOLUSDT_5m 20261205T1535Z#c1 | 4 | 326→329 | 1m | 3 | 0 | 1 | 0 | hayır |
| SOLUSDT_5m 20261205T1535Z#c1 | 4 | 326→329 | 1m | 2 | 0 | 1 | 0 | hayır |
| SOLUSDT_5m 20261205T1535Z#c2 | 3 | 306→309 | 1m | 3 | 0 | 1 | 0 | evet |
| SOLUSDT_5m 20261205T1535Z#c2 | 3 | 306→309 | 1m | 2 | 0 | 1 | 0 | evet |
| SOLUSDT_5m 20261205T1535Z#c2 | 4 | 309→310 | 1m | 3 | 0 | 1 | 0 | evet |
| SOLUSDT_5m 20261205T1535Z#c2 | 4 | 309→310 | 1m | 2 | 0 | 1 | 0 | evet |
| SOLUSDT_5m 20261205T1535Z#c3 | XX | 341→346 | 1m | 2 | 0 | 1 | 0 | evet |

## Sayılmasaydı (yalnızca betikte)

Engel, ölçekte sayılan hiçbir dış mum kalmazsa kalkar. Engelin kalkması doğrulama değildir; son sütun ve alttaki tablo bunu ayrıca ölçer. Ölçüm varsayımı (kural değil): sayılmayan dış mum o ölçekte sınır olmaz (iki pivotu da diziden çıkar, sayım ölçeğindeki bugünkü davranış gibi), R-PIV-3 yeniden uygulanır, bacak uçları pivot kalır (P28.5). 'Arama sınırı': teşhis 40'tan fazla pivotu aramaz; bu bacakların doğrulanıp doğrulanmayacağı ölçülmedi.

| Varsayım | Engeli kalkan (bacak, ölçek) | En az bir ölçekte engeli kalkan bacak | Bunlardan bugün her ölçekte engelli olan | Doğrulanan bacak |
| --- | --- | --- | --- | --- |
| (ii) sayılmasa | 29/30 | 15/16 | 14/14 | 2/16 |
| (iii) sayılmasa | 0/30 | 0/16 | 0/14 | 0/16 |
| (ii) ve (iii) sayılmasa | 29/30 | 15/16 | 14/14 | 2/16 |

### (ii) ve (iii) sayılmasa bacak bacak sonuç

| Altın sayım | Bacak | Doğrulanır mı | Alt ölçekler |
| --- | --- | --- | --- |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 1 | hayır | 8: arama sınırı (100 pivot); 4: arama sınırı (218 pivot) |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 3 | hayır | 8: arama sınırı (92 pivot); 4: arama sınırı (192 pivot) |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 4 | hayır | 8: arandı, doğrulanmadı (flat: R-FRC-3(C)); 4: arama sınırı (78 pivot) |
| SOLUSDT_1m 20261206T1545Z (1)#c1 | 5 | hayır | 8: arama sınırı (100 pivot); 4: arama sınırı (210 pivot) |
| SOLUSDT_1m 20261206T1545Z (1)#c2 | 4 | hayır | 8: arama sınırı (92 pivot); 4: arama sınırı (182 pivot) |
| SOLUSDT_1m 20261206T1545Z (1)#c2 | 5 | hayır | 8: arama sınırı (124 pivot); 4: arama sınırı (210 pivot) |
| SOLUSDT_1m 20261206T1545Z (1)#c3 | 1 | hayır | 8: arama sınırı (96 pivot); 4: arama sınırı (200 pivot) |
| SOLUSDT_1m 20261206T1545Z (1)#c3 | 4 | hayır | 8: arama sınırı (92 pivot); 4: arama sınırı (182 pivot) |
| SOLUSDT_1m 20261206T1545Z (1)#c3 | 5 | hayır | 8: arama sınırı (124 pivot); 4: arama sınırı (210 pivot) |
| SOLUSDT_1m 20261206T1830Z#c1 | W | hayır | 9: arama sınırı (68 pivot); 4: arama sınırı (130 pivot) |
| SOLUSDT_1m 20261206T1830Z#c1 | Y | hayır | 9: arandı, doğrulanmadı (zigzag: R-FRC-3(A)); 4: arama sınırı (66 pivot) |
| SOLUSDT_5m 20261205T1535Z#c1 | 3 | hayır | 3: arandı, doğrulanmadı (zigzag: R-FRC-3(A), R-ZZ-1(C)); 2: R-PIV-6 sürüyor |
| SOLUSDT_5m 20261205T1535Z#c1 | 4 | evet | 3: doğrulandı (corrective); 2: doğrulandı (corrective) |
| SOLUSDT_5m 20261205T1535Z#c2 | 3 | evet | 3: atomik; 2: doğrulandı (corrective) |
| SOLUSDT_5m 20261205T1535Z#c2 | 4 | hayır | 3: atomik; 2: atomik |
| SOLUSDT_5m 20261205T1535Z#c3 | XX | hayır | 3: arandı, doğrulanmadı (zigzag: R-FRC-3(A), R-FRC-3(B)); 2: arandı, doğrulanmadı (zigzag: R-FRC-3(A), R-FRC-3(B)) |

Karar soruları: `PROGRESS.md` > "Kural soruları" (P29.3).
