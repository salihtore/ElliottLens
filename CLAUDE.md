# ElliottLens – Claude Code

Proje kuralları tek kaynaktan içe aktarılır:

@AGENTS.md
@.agents/rules/domain.md
@.agents/rules/engineering.md

## Komutlar
Otonom akış komutları `.claude/commands/` altındadır (tek kaynak): `/autopilot`, `/phase-gate`, `/unblock`.

## Yorumlayıcı ve doğrulama
- Tek yorumlayıcı: `.venv312` (Python 3.12). `.venv` (3.14) ve `PATH`'teki `python` kullanılmaz.
  - Windows: `.venv312/Scripts/python.exe` · Linux/macOS: `.venv312/bin/python`
- `make` bu makinede yok. `make verify` / `make test` geçen her yerde şunu çalıştır:
  `.venv312/Scripts/python.exe scripts/verify.py` (ruff + pytest; ilk hatada durur).
- Tek test dosyası: `.venv312/Scripts/python.exe -m pytest -q tests/<dosya>.py`

## Hook'lar (`.claude/settings.json`, `.claude/hooks/`)
- `docs/elliott_rules.md` düzenlemesi reddedilir.
- `PROGRESS.md`'ye yeni `APPROVED:` satırı ekleyen düzenleme reddedilir.
- `git commit` öncesi `scripts/verify.py` çalışır; başarısızsa commit engellenir.
- Bu hook'lar yalnızca Edit/Write/MultiEdit araçlarını görür; Bash ile dosya yazmak da AGENTS.md'ye göre yasaktır.
