---
description: ROADMAP.md'deki sıradaki görevleri dur koşuluna kadar otonom uygular
---
# /autopilot

Amaç: insan müdahalesi olmadan, yol haritasındaki görevleri tek tek bitirmek. Durum her zaman dosyalardadır (`ROADMAP.md`, `PROGRESS.md`); sohbet hafızasına güvenme.

## Adımlar
1. `python scripts/next_task.py` çalıştır ve çıktısının ilk kelimesine göre dallan:
   - `BLOCKED` → açık maddeleri (Engeller / Kural soruları) özetle ve DUR.
   - `GATE <Pn>` → `/phase-gate` iş akışını çalıştır ve DUR (onayı insan verir).
   - `DONE` → "tüm fazlar onaylandı" de ve DUR.
   - `TASK <id> <başlık>` → devam et.
2. Görev bağlamını yükle: `ROADMAP.md`'deki görev satırı ve faz açıklaması, `docs/elliott_rules.md`'deki ilgili kural kimlikleri, ilgili mevcut kod/testler.
3. Planı en fazla 5 satırda `PROGRESS.md` > "Güncel görev" bölümüne yaz.
4. Önce test: `tests/` altında görevin kabul ölçütünü sınayan testleri yaz. `.venv312/Scripts/python.exe -m pytest -q` ile testlerin KIRMIZI olduğunu doğrula.
5. Uygula (yalnızca bu görevin kapsamı).
6. `.venv312/Scripts/python.exe scripts/verify.py` çalıştır; yeşil olana kadar düzelt. Aynı hatada 3 başarısız denemeden sonra "Engeller" bölümüne `- [ ] <görev>: <hata ve denemeler>` yaz ve DUR.
   - `--full` kuralı (P23.3): görev `src/elliottlens` altında canlı, artımlı ya da analiz hattına dokunuyorsa (yol listesi tek yerde: `scripts/verify.py` > `FULL_VERIFY_PATHS`) commit'ten önce `.venv312/Scripts/python.exe scripts/verify.py --full` de yeşil olmalı. `verify.py` main'e göre değişen dosyalar bu yollardaysa uyarı basar; uyarı görülürse `--full` çalıştırılmadan commit atılmaz. PROGRESS günlüğüne iki komutun sonucu yazılır.
7. Kural belirsizliği çıkarsa tahmin etme: "Kural soruları" bölümüne `- [ ] <kural kimliği>: <soru>` yaz ve DUR.
8. Kayıt: `ROADMAP.md`'de görevi `[x]` yap; `PROGRESS.md` günlüğüne bir satır ekle (tarih | görev | özet | commit); "Güncel görev" bölümünü temizle.
9. Commit: `git add -A && git commit -m "feat(<id>): <özet>"`.
10. Bu oturumda 8 görev tamamlandıysa PROGRESS.md'yi güncelle, kısa rapor ver ve DUR (bağlam kirlenmesini önlemek için). Aksi halde 1. adıma dön.

## Yasaklar
- `docs/elliott_rules.md` dosyasını düzenleme.
- `APPROVED:` satırı yazma.
- Testi gevşeterek yeşil üretme.
- Sıradaki görevin dışına çıkma.
