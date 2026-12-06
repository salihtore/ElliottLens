---
description: İnsan kural sorularını veya engelleri cevapladıktan sonra çalışmaya devam ettirir
---
# /unblock

## Adımlar
1. `PROGRESS.md`'de `[x]` ile kapatılmış "Kural soruları" ve "Engeller" maddelerini ve insanın yazdığı cevapları oku.
2. `git diff -- docs/elliott_rules.md` ile kural değişikliklerini oku.
3. Etkilenen kodu ve testleri bu değişikliklere göre uyarla (kod kurala uyar; kural koda uymaz). Etkilenen görevleri `PROGRESS.md` günlüğüne yaz.
4. `.venv312/Scripts/python.exe scripts/verify.py` çalıştır.
5. Hâlâ `[ ]` açık madde varsa DUR ve listele; yoksa `/autopilot` iş akışına geç.
