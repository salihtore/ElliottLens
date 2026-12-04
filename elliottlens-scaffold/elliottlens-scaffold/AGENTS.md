# ElliottLens – Ajan Talimatları (her zaman geçerli)

Proje: Elliott dalga sayımını kural tabanlı yapan bir araç. Yol haritası: `ROADMAP.md`. Durum: `PROGRESS.md`.
Kural kaynağı: `docs/elliott_rules.md` (@docs/elliott_rules.md). Bu dosya tek doğruluk kaynağıdır.

## Değişmez ilkeler
1. **Kuralı koda uydur, kodu kurala uydurma.** `docs/elliott_rules.md` dosyasını ASLA düzenleme. Kural belirsiz, eksik veya çelişkiliyse tahmin etme: `PROGRESS.md` > "Kural soruları" bölümüne `- [ ]` ile yaz ve DUR.
2. **Pivotu sayıma uydurma.** Pivot çıkarımı sayımdan bağımsız, deterministik ve saf fonksiyondur. Sayım katmanı pivotları değiştiremez.
3. **Fraktal tutarlılık zorunlu.** Bir bacağı 5'li (itkisel) etiketlemeden önce iç yapısının 5 alt dalga olduğu doğrulanmalı. Geometrik olarak 3'lü görünen veya iç yapısı doğrulanamayan bacak düzelticidir (R-FRC kuralları). Doğrulanamayan şeyi etiketleme, "belirsiz" döndür.
4. **Ölçüm:** sadece fitil (high/low), tolerans yok (R-MEAS-1).
5. **Önce test.** Her görevde önce başarısız test yaz, sonra uygula. `make verify` yeşil olmadan görev bitmiş sayılmaz.
6. **Kapsam:** yalnızca `ROADMAP.md`'deki sıradaki görev. Başka faza taşma, ek özellik ekleme.
7. **Doğrulayıcılar neden-sonuç döner.** Her ihlal bir kural kimliği (`R-...`) ve insan okunur mesaj taşır.
8. **Zorla sayım yok.** Hiçbir geçerli sayım yoksa sonuç "düzeltici/belirsiz"dir; itkiye sığdırma.

## Otonom çalışma
- Başlatma: `/autopilot`. Faz sonu: `/phase-gate`. Kural cevapları sonrası: `/unblock`.
- Faz onayını (`APPROVED: Pn`) yalnızca İNSAN yazar. Ajan asla yazmaz.
- Dur koşulları: engel, kural sorusu, faz kapısı, aynı hatada 3 başarısız deneme, tek oturumda 8 görev.
- Her görev = tek commit. Biçim: `feat(P2.1): kısa açıklama` (İngilizce, conventional commits).

## Teknik
Python 3.12, src düzeni (`src/elliottlens`), pytest, ruff, tür ipuçları zorunlu. Kod ve tanımlayıcılar İngilizce; dokümanlar Türkçe.
Sır/anahtar commit'leme. Ham veri `data/` altında ve git dışı.
