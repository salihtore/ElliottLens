# P31.5 — Eski `wxy` / `wxyxz` etiketlerinin geçiş listesi

`scripts/label_migration.py` üretir; etiket dosyalarını değiştirmez. Tür, mumların W, Y ve Z bacakları için doğruladığı yapılardan çıkar (R-MZZ-1, R-CMB-1, R-CMB-2). Tek tür kalmıyorsa tahmin edilmez; türü etiketleyen kişi seçer.

| Dosya | Sayım | Eski ad | Yeni tür | Dayanak |
|---|---|---|---|---|
| SOLUSDT_1m_20261206T1830Z_20261206T1952Z.json | c1 | `wxy` | **insan seçer** (`double_zigzag` / `double_combo`) | W: doğrulanmadı; Y: doğrulanmadı; tür fiyattan çıkmıyor |
| SOLUSDT_5m_20261205T1535Z_20261206T2320Z.json | c3 | `wxyxz` | **insan seçer** (`triple_zigzag` / `triple_combo`) | W: corrective; Y: corrective; Z: doğrulanmadı; tür fiyattan çıkmıyor |

Toplam 2; türü çıkan 0, insana kalan 2.
