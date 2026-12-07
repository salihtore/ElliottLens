---
description: Faz bittiğinde doğrulama yapar ve insan onayı için kabul raporu hazırlar
---
# /phase-gate

Yalnızca `python scripts/next_task.py` çıktısı `GATE <Pn>` olduğunda çalıştır.

## Adımlar
1. `.venv312/Scripts/python.exe scripts/verify.py --full` çalıştır (zorunlu; `slow` işaretli testler dahil her şey, P22.4); kırmızıysa düzelt veya "Engeller"e yaz ve DUR. Varsayılan `scripts/verify.py` (slow hariç) süresini de ölç. Kapı raporuna iki komutun test sayısı ve süresi yazılır. Faz içinde `src/elliottlens` altında canlı, artımlı ya da analiz hattına dokunan (`scripts/verify.py` > `FULL_VERIFY_PATHS`) her görevin commit'inden önce `scripts/verify.py --full` çalıştırılmış olmalı (P23.3); kapı raporunda bu görevler ve `--full` sonuçları listelenir.
2. `ROADMAP.md`'de ilgili fazın "Kabul testi (insan)" komutlarını çalıştır ve çıktılarını kaydet.
3. `docs/gates/<Pn>.md` raporunu yaz: tamamlanan görevler, test sayısı, bilinen eksikler, insanın elle çalıştıracağı komutlar ve beklenen sonuçlar, açık `TODO(user)` kuralları.
4. `PROGRESS.md`'ye `GATE: <Pn> insan onayı bekliyor` satırını ekle.
5. DUR. Kullanıcıya şunu söyle: "Onaylamak için PROGRESS.md'ye `APPROVED: <Pn>` satırını ekleyin, sonra /autopilot çalıştırın."

## Yasaklar
- `APPROVED:` satırını kendin yazma.
- Bir sonraki fazın görevine başlama.
