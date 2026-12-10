# P30 — 1m etiketler için kaba alt veri (5s, 15s)

Üretim (yeniden üretilebilir, elle düzenlenmez):

```
.venv312/Scripts/python.exe scripts/coarse_lower_report.py --out docs/quality/P30_coarse_lower.md
```

Yalnızca ölçüm: motor, API eşlemesi (1m→1s) ve kural belgesi değişmedi.

## P30.1 — Üretilen mumlar

İki 1m etiketin 1s alt CSV'si saat ızgarasında toplandı: open ilk, close son saniyeden, high en yüksek, low en düşük fitil, hacim toplam. Girdi `data/labels_snapshots/P29` (2026-12-10'daki `data/labels` ile aynı), çıktı `data/labels_snapshots/P30` (git dışı; sha256: `tests/data/labels_snapshot_P30.json`). `data/labels`'a yazılmadı.

| 1s CSV | 1s mum | Aralık | Üretilen mum | Eksik saniye |
| --- | --- | --- | --- | --- |
| `SOLUSDT_1s_20261206T1635Z_20261206T1920Z.csv` | 10080 | 5s | 2016 | 0 |
| `SOLUSDT_1s_20261206T1635Z_20261206T1920Z.csv` | 10080 | 15s | 672 | 0 |
| `SOLUSDT_1s_20261206T1920Z_20261206T1952Z.csv` | 2100 | 5s | 420 | 0 |
| `SOLUSDT_1s_20261206T1920Z_20261206T1952Z.csv` | 2100 | 15s | 140 | 0 |

## P30.2 — R-FRC-5: 1s, 5s, 15s

İki 1m etiketin 4 sayımındaki 18 bacağın hepsi, her alt aralıkta ayrı ayrı bugünkü R-FRC-5 ile denendi (1m'de R-FRC-4 ile doğrulananlar da). Oto N; alt ölçekler N/2 ve N/4, alt mum biriminde (N=17: 8 ve 4; N=18: 9 ve 4). Sonuç ayrıştırıcının kararıdır. '(d)': doğrulanmadı, yanında düşen kural (en az ihlalli aday; aranan ölçek yoksa R-PIV-6). 'Arama sınırı': ayrıştırıcı doğrulamadı, ama teşhis 40'tan fazla pivotu aramadığı için düşen kural bilinmiyor. Aynı bar aralığı birden çok sayımda bulunabilir.

| Alt aralık | Doğrulandı | (d) | Arama sınırı | (d) içinde R-PIV-6 | Doğrulananlardan 1m'de (R-FRC-4) doğrulanmamış olan |
| --- | --- | --- | --- | --- | --- |
| 1s | 0 | 18 | 0 | 18 | 0 |
| 5s | 1 | 17 | 0 | 6 | 1 |
| 15s | 6 | 12 | 0 | 5 | 5 |

### Bacak bacak karşılaştırma

| Altın sayım | Bacak | Barlar | 1m (R-FRC-4) | 1s | 5s | 15s |
| --- | --- | --- | --- | --- | --- | --- |
| 1m 20261206T1545Z (1)#c1 | 1 | 50→70 | hayır | (d) R-PIV-6 | (d) R-PIV-6 | doğrulandı (impulse/diagonal, ölçek 8) |
| 1m 20261206T1545Z (1)#c1 | 2 | 70→81 | ölçek 4 | (d) R-PIV-6 | (d) zigzag: R-FRC-3(A), R-FRC-3(C) | doğrulandı (corrective, ölçek 8) |
| 1m 20261206T1545Z (1)#c1 | 3 | 81→98 | hayır | (d) R-PIV-6 | (d) R-PIV-6 | (d) R-PIV-6 |
| 1m 20261206T1545Z (1)#c1 | 4 | 98→104 | hayır | (d) R-PIV-6 | (d) R-PIV-6 | (d) R-PIV-6 |
| 1m 20261206T1545Z (1)#c1 | 5 | 104→121 | hayır | (d) R-PIV-6 | (d) zigzag: R-FRC-3(C) | (d) zigzag: R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c2 | 1 | 50→121 | ölçek 8 | (d) R-PIV-6 | (d) R-PIV-6 | (d) R-PIV-6 |
| 1m 20261206T1545Z (1)#c2 | 2 | 121→142 | ölçek 8 | (d) R-PIV-6 | (d) diagonal: R-FRC-3(3), R-DIA-5 | (d) impulse: R-IMP-2(3), R-IMP-3(4) |
| 1m 20261206T1545Z (1)#c2 | 3 | 142→180 | ölçek 8 | (d) R-PIV-6 | (d) impulse: R-FRC-3(3) | (d) R-PIV-6 |
| 1m 20261206T1545Z (1)#c2 | 4 | 180→197 | hayır | (d) R-PIV-6 | (d) flat: R-FRC-3(C) | doğrulandı (corrective, ölçek 8) |
| 1m 20261206T1545Z (1)#c2 | 5 | 197→215 | hayır | (d) R-PIV-6 | (d) R-PIV-6 | (d) zigzag: R-FRC-3(A), R-ZZ-1(C) |
| 1m 20261206T1545Z (1)#c3 | 1 | 106→121 | hayır | (d) R-PIV-6 | (d) diagonal: R-FRC-3(5) | (d) zigzag: R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c3 | 2 | 121→142 | ölçek 8 | (d) R-PIV-6 | (d) diagonal: R-FRC-3(3), R-DIA-5 | (d) impulse: R-IMP-2(3), R-IMP-3(4) |
| 1m 20261206T1545Z (1)#c3 | 3 | 142→181 | ölçek 8 | (d) R-PIV-6 | (d) impulse: R-FRC-3(3) | (d) R-PIV-6 |
| 1m 20261206T1545Z (1)#c3 | 4 | 181→197 | hayır | (d) R-PIV-6 | (d) flat: R-FRC-3(C) | doğrulandı (corrective, ölçek 8) |
| 1m 20261206T1545Z (1)#c3 | 5 | 197→215 | hayır | (d) R-PIV-6 | (d) R-PIV-6 | (d) zigzag: R-FRC-3(A), R-ZZ-1(C) |
| 1m 20261206T1830Z#c1 | W | 50→61 | hayır | (d) R-PIV-6 | (d) flat: R-FRC-3(C) | doğrulandı (corrective, ölçek 9) |
| 1m 20261206T1830Z#c1 | X | 61→77 | ölçek 4 | (d) R-PIV-6 | (d) zigzag: R-FRC-3(C) | (d) zigzag: R-FRC-3(C) |
| 1m 20261206T1830Z#c1 | Y | 77→82 | hayır | (d) R-PIV-6 | doğrulandı (corrective, ölçek 9) | doğrulandı (corrective, ölçek 4) |

### Alt ölçekler

| Altın sayım | Bacak | 1s | 5s | 15s |
| --- | --- | --- | --- | --- |
| 1m 20261206T1545Z (1)#c1 | 1 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: doğrulandı (impulse); 4: zigzag: R-FRC-3(A), R-FRC-3(B) |
| 1m 20261206T1545Z (1)#c1 | 2 | 8: R-PIV-6; 4: R-PIV-6 | 8: zigzag: R-FRC-3(A), R-FRC-3(C); 4: diagonal: R-DIA-3, R-DIA-5 | 8: doğrulandı (corrective); 4: zigzag: R-FRC-3(A), R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c1 | 3 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c1 | 4 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c1 | 5 | 8: R-PIV-6; 4: R-PIV-6 | 8: zigzag: R-FRC-3(C); 4: zigzag: R-FRC-3(C) | 8: zigzag: R-FRC-3(A), R-ZZ-1(C); 4: zigzag: R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c2 | 1 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c2 | 2 | 8: R-PIV-6; 4: R-PIV-6 | 8: diagonal: R-FRC-3(3), R-DIA-5; 4: arama sınırı (46 pivot) | 8: impulse: R-IMP-2(3), R-IMP-3(4); 4: zigzag: R-FRC-3(A), R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c2 | 3 | 8: R-PIV-6; 4: R-PIV-6 | 8: impulse: R-FRC-3(3); 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c2 | 4 | 8: R-PIV-6; 4: R-PIV-6 | 8: flat: R-FRC-3(C); 4: R-PIV-6 | 8: doğrulandı (corrective); 4: doğrulandı (flat) |
| 1m 20261206T1545Z (1)#c2 | 5 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: zigzag: R-FRC-3(A), R-ZZ-1(C); 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c3 | 1 | 8: R-PIV-6; 4: R-PIV-6 | 8: diagonal: R-FRC-3(5); 4: diagonal: R-FRC-3(5) | 8: zigzag: R-FRC-3(A), R-ZZ-1(C); 4: zigzag: R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c3 | 2 | 8: R-PIV-6; 4: R-PIV-6 | 8: diagonal: R-FRC-3(3), R-DIA-5; 4: arama sınırı (46 pivot) | 8: impulse: R-IMP-2(3), R-IMP-3(4); 4: zigzag: R-FRC-3(A), R-FRC-3(C) |
| 1m 20261206T1545Z (1)#c3 | 3 | 8: R-PIV-6; 4: R-PIV-6 | 8: impulse: R-FRC-3(3); 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 |
| 1m 20261206T1545Z (1)#c3 | 4 | 8: R-PIV-6; 4: R-PIV-6 | 8: flat: R-FRC-3(C); 4: R-PIV-6 | 8: doğrulandı (corrective); 4: doğrulandı (flat) |
| 1m 20261206T1545Z (1)#c3 | 5 | 8: R-PIV-6; 4: R-PIV-6 | 8: R-PIV-6; 4: R-PIV-6 | 8: zigzag: R-FRC-3(A), R-ZZ-1(C); 4: R-PIV-6 |
| 1m 20261206T1830Z#c1 | W | 9: R-PIV-6; 4: R-PIV-6 | 9: flat: R-FRC-3(C); 4: R-PIV-6 | 9: doğrulandı (corrective); 4: impulse: R-IMP-2(3), R-IMP-3(4) |
| 1m 20261206T1830Z#c1 | X | 9: R-PIV-6; 4: R-PIV-6 | 9: zigzag: R-FRC-3(C); 4: impulse: R-FRC-3(3) | 9: impulse: R-IMP-2(3), R-IMP-3(4); 4: zigzag: R-FRC-3(C) |
| 1m 20261206T1830Z#c1 | Y | 9: R-PIV-6; 4: R-PIV-6 | 9: doğrulandı (corrective); 4: zigzag: R-FRC-3(A), R-FRC-3(B) | 9: atomik; 4: doğrulandı (corrective) |
