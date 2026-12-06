# ElliottLens

Kural tabanlı Elliott dalga sayım aracı. Ajan talimatları: `AGENTS.md`. Plan: `ROADMAP.md`. Durum: `PROGRESS.md`.

## Geliştirme ortamı (tek yorumlayıcı: Python 3.12, `.venv312`)
Projenin tek yorumlayıcısı depo kökündeki `.venv312` sanal ortamıdır (Python 3.12). `.venv` (Python 3.14) gibi başka ortamlar kullanılmaz; `PATH`'teki `python` farklı bir sürüme çıkabileceği için komutları her zaman `.venv312` yorumlayıcısıyla çalıştır.

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -e ".[dev]"
```

Doğrulama (`make verify` yerine; `make` gerekmez):

```powershell
.\.venv312\Scripts\python.exe scripts/verify.py
```

`scripts/verify.py` sırasıyla `ruff check .` ve `pytest -q` çalıştırır, ilk hatada durur ve Python 3.12 dışındaki bir yorumlayıcıyla çağrılırsa hata verir. Linux/macOS'ta yorumlayıcı yolu `.venv312/bin/python` olur.

## Antigravity ile otonom çalışma
1. `docs/elliott_rules.md` içindeki `TODO(user)` maddelerini onayla/düzelt (ajan bu dosyayı değiştirmez).
2. Repoyu Antigravity'de aç. Agent panelinde `/autopilot` yaz.
3. Ajan görevleri sırayla yapar; faz sonunda `/phase-gate` ile durur.
4. Kabul testini çalıştır, uygunsa `PROGRESS.md` > "Onaylı fazlar" altına `APPROVED: P0` (ilgili faz) satırını ekle, `/autopilot` ile devam et.
5. Ajan kural sorusu veya engel yazdıysa maddeyi cevapla, `[x]` yap, `/unblock` çalıştır.

## Web uçtan uca testi

API'yi `python -m uvicorn elliottlens.api.app:app --reload` ile, arayüzü ikinci terminalde `cd web` ve `npm run dev` komutlarıyla başlat. Ardından `web` dizininde `npm run test:e2e` çalıştır. Testler sayım etiketlerinin grafikte render edildiğini ve sayım bulunmadığında teşhis panelinin açıldığını denetler. Yerel CSV dosyasını da denemek için `ELLIOTTLENS_E2E_CSV` ortam değişkenini dosya yoluna ayarla; CSV repoya eklenmez.
