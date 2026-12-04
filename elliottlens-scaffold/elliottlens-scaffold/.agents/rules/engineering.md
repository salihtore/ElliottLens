# Mühendislik kuralları
- Her modülün genel API'si tür ipuçlu ve docstring'li olmalı.
- Saf fonksiyonları tercih et; G/Ç sadece `data/` ve `api/` katmanında.
- Rastgelelik yok: aynı girdi her zaman aynı sayımı ve aynı sıralamayı vermeli (deterministik).
- Sihirli sayı yasak: eşikler `docs/elliott_rules.md` kimlikleriyle eşlenen adlandırılmış sabitlerdir.
- Hata mesajları kural kimliği içermeli (örn. `R-IMP-2: 3. dalga en kısa olamaz`).
- Bir testi geçirmek için testi gevşetme. Test yanlışsa nedenini PROGRESS.md'ye yaz ve dur.
