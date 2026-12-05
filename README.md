# ElliottLens

Kural tabanlı Elliott dalga sayım aracı. Ajan talimatları: `AGENTS.md`. Plan: `ROADMAP.md`. Durum: `PROGRESS.md`.

## Antigravity ile otonom çalışma
1. `docs/elliott_rules.md` içindeki `TODO(user)` maddelerini onayla/düzelt (ajan bu dosyayı değiştirmez).
2. Repoyu Antigravity'de aç. Agent panelinde `/autopilot` yaz.
3. Ajan görevleri sırayla yapar; faz sonunda `/phase-gate` ile durur.
4. Kabul testini çalıştır, uygunsa `PROGRESS.md` > "Onaylı fazlar" altına `APPROVED: P0` (ilgili faz) satırını ekle, `/autopilot` ile devam et.
5. Ajan kural sorusu veya engel yazdıysa maddeyi cevapla, `[x]` yap, `/unblock` çalıştır.

## Web uçtan uca testi

API'yi `python -m uvicorn elliottlens.api.app:app --reload` ile, arayüzü ikinci terminalde `cd web` ve `npm run dev` komutlarıyla başlat. Ardından `web` dizininde `npm run test:e2e` çalıştır. Testler sayım etiketlerinin grafikte render edildiğini ve sayım bulunmadığında teşhis panelinin açıldığını denetler. Yerel CSV dosyasını da denemek için `ELLIOTTLENS_E2E_CSV` ortam değişkenini dosya yoluna ayarla; CSV repoya eklenmez.
