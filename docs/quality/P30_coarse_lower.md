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
