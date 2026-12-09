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
.\.venv312\Scripts\python.exe scripts/verify.py          # slow işaretli testler hariç
.\.venv312\Scripts\python.exe scripts/verify.py --full   # her şey; faz kapısında zorunlu
```

`scripts/verify.py` sırasıyla `ruff check .` ve `pytest -q -n auto --dist loadfile -m "not slow"` çalıştırır (pytest-xdist ile paralel; bir test dosyası tek işçide kalır, böylece gerçek XRP serisi ve rapor sıralamaları oturum içinde önbellekten paylaşılır). `slow` işaretli testler (her-adım ve gerçek veri tekrar oynatmaları; örneklenmiş karşılıkları varsayılanda kalır) yalnızca `--full` ile çalışır; CI (`make verify`) de her şeyi çalıştırır. İlk hatada durur ve Python 3.12 dışındaki bir yorumlayıcıyla çağrılırsa hata verir. Linux/macOS'ta yorumlayıcı yolu `.venv312/bin/python` olur. Tek test dosyası: `.\.venv312\Scripts\python.exe -m pytest -q tests/<dosya>.py`.

`--full` kuralı (P23.3): `src/elliottlens` altında canlı, artımlı ya da analiz hattına dokunan bir görevde commit'ten önce `scripts/verify.py --full` zorunludur. Yolların tek listesi `scripts/verify.py` içindeki `FULL_VERIFY_PATHS`'tir (analiz servisi, artımlı analiz ve canlı oturumların içe aktardığı her şey; P25.3'ten beri `POST /labels/check` nedeniyle altın etiket araçları `labels/` de dahil). `--full` olmadan çalışan `scripts/verify.py`, `main`'e göre değişen (commit'li, commit'lenmemiş ya da izlenmeyen) dosyalar bu yollardaysa uyarı basar ve `--full` önerir; çıkış kodu değişmez.

## Claude Code ile otonom çalışma
Proje kuralları `CLAUDE.md` üzerinden `AGENTS.md` ve `.agents/rules/` dosyalarından yüklenir. Komutlar `.claude/commands/` altındadır.

1. Repoyu Claude Code'da (CLI, VS Code eklentisi veya masaüstü uygulaması) aç ve `/autopilot` yaz. Ajan `scripts/next_task.py` ile `ROADMAP.md`'deki sıradaki görevi bulur; her görevde önce başarısız test yazar, uygular, `scripts/verify.py` yeşil olunca görev başına tek commit atar.
2. Ajan şu durumlarda durur: faz sonu, kural sorusu, engel, aynı hatada 3 başarısız deneme veya tek oturumda 8 görev. Faz sonunda `/phase-gate` kabul raporunu `docs/gates/Pn.md` olarak yazar.
3. Raporu ve kabul testini incele; uygunsa `PROGRESS.md` > "Onaylı fazlar" altına `APPROVED: Pn` satırını kendin ekle (ajan bu satırı asla yazmaz) ve `/autopilot` ile devam et.
4. Ajan "Kural soruları" veya "Engeller" altına `- [ ]` madde yazdıysa cevabı yaz, maddeyi `[x]` yap ve `/unblock` çalıştır.

Korumalar (`.claude/settings.json`, `.claude/hooks/`):
- `docs/elliott_rules.md` düzenlemesi reddedilir; kural belgesini yalnızca insan değiştirir. İnsan belirli bir metin için geçici izin verirse ajan korumayı ayrı bir commit ile kaldırır, metni ve bağlayan testleri ekler, korumayı geri koyar ve `.claude/settings.json` ile `.claude/hooks/guard_edits.py` dosyalarının sha256 değerlerinin öncekiyle aynı olduğunu doğrular.
- `PROGRESS.md`'ye yeni `APPROVED:` satırı ekleyen düzenleme reddedilir.
- Her `git commit` öncesinde `scripts/verify.py` çalışır; başarısızsa commit engellenir.

## Web uçtan uca testi

API'yi `python -m uvicorn elliottlens.api.app:app --reload` ile başlat (E2E testleri API'yi taklit eder; yalnızca uygulamayı elle denemek için gerekir). `web` dizininde `npm ci`, ardından `npm test` (birim) ve `npm run test:e2e` çalıştır; Playwright Vite geliştirme sunucusunu kendisi başlatır (çalışan bir sunucu varsa onu kullanır). Testler sayım etiketlerinin grafikte render edildiğini, sayım bulunmadığında teşhis panelini, boş/yükleniyor/hata/teşhis durumlarının ekran görüntülerini (`web/e2e/analysis.spec.ts-snapshots/`), geçici bitişteki "?" etiketini ve "Oto N" seçeneğini denetler. Yerel CSV dosyasını da denemek için `ELLIOTTLENS_E2E_CSV` ortam değişkenini dosya yoluna ayarla; CSV repoya eklenmez.

Ekran görüntüsü taban çizgileri platforma özeldir: Windows için `*-win32.png`, CI için `*-linux.png`. CI'daki `e2e` işi `mcr.microsoft.com/playwright:v1.65.2-noble` imajında çalışır; Linux taban çizgilerini aynı imajla yerelde üretmek için `web` klasörünün `node_modules` olmadan bir kopyasında:

```bash
docker run --rm -e CI=true -v "<kopya>:/work" -w /work mcr.microsoft.com/playwright:v1.65.2-noble \
  bash -lc "npm ci && npm run build && npx playwright test --workers=1 --update-snapshots=missing"
```

Üretilen `*-linux.png` dosyalarını incelemeden repoya ekleme. CI taban çizgilerini asla yeniden yazmaz; yalnızca karşılaştırır ve sonuçları `playwright-screenshots` çıktısı olarak yükler.
