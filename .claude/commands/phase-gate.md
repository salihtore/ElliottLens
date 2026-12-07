---
description: Faz bittiğinde doğrulama yapar ve insan onayı için kabul raporu hazırlar
---
# /phase-gate

Yalnızca `python scripts/next_task.py` çıktısı `GATE <Pn>` olduğunda çalıştır.

## Adımlar
1. `.venv312/Scripts/python.exe scripts/verify.py` çalıştır; kırmızıysa düzelt veya "Engeller"e yaz ve DUR.
2. `ROADMAP.md`'de ilgili fazın "Kabul testi (insan)" komutlarını çalıştır ve çıktılarını kaydet.
3. `docs/gates/<Pn>.md` raporunu yaz: tamamlanan görevler, test sayısı, bilinen eksikler, insanın elle çalıştıracağı komutlar ve beklenen sonuçlar, açık `TODO(user)` kuralları.
4. `PROGRESS.md`'ye `GATE: <Pn> insan onayı bekliyor` satırını ekle.
5. DUR. Kullanıcıya şunu söyle: "Onaylamak için PROGRESS.md'ye `APPROVED: <Pn>` satırını ekleyin, sonra /autopilot çalıştırın."

## Yasaklar
- `APPROVED:` satırını kendin yazma.
- Bir sonraki fazın görevine başlama.
