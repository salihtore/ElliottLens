# ElliottLens – Claude Code

## Yorumlayıcı ve doğrulama
- Tek yorumlayıcı: `.venv312` (Python 3.12). `.venv` (3.14) ve `PATH`'teki `python` kullanılmaz.
  - Windows: `.venv312/Scripts/python.exe` · Linux/macOS: `.venv312/bin/python`
- `make` bu makinede yok. `make verify` / `make test` geçen her yerde şunu çalıştır:
  `.venv312/Scripts/python.exe scripts/verify.py` (ruff + pytest; ilk hatada durur).
- Tek test dosyası: `.venv312/Scripts/python.exe -m pytest -q tests/<dosya>.py`
