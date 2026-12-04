# ElliottLens – İlerleme Durumu

Bu dosya ajanın hafızasıdır. Ajan: "Güncel görev", "Günlük", "Engeller" ve "Kural soruları" bölümlerini günceller.
İnsan: `APPROVED: Pn` satırını ve açık maddelere cevapları yazar (açık madde `- [ ]`, kapalı madde `- [x]`).
Açık madde (`- [ ]`) varsa `scripts/next_task.py` BLOCKED döner ve ajan çalışmaz.

## Onaylı fazlar
(İnsan her onayda bu bölüme, satır başında 'APPROVED:' ve faz numarasıyla tek satır ekler.)

## Güncel görev
GATE: P0 insan onayı bekliyor (`docs/gates/P0.md`)

## Engeller
- (yok)

## Kural soruları
- (yok)

## Günlük
(tarih | görev | özet | commit)
- 2026-12-05 | P0.1 | `src/elliottlens` paketi, `pyproject.toml` dev bağımlılıkları ve paket testi eklendi; ruff + pytest yeşil | feat(P0.1)
- 2026-12-05 | P0.2 | `.github/workflows/ci.yml` eklendi (`make verify` + Python 3.12) ve test edildi | feat(P0.2)
- 2026-12-05 | P0.3 | `RuleId` (31 kural kimliği) ve `Violation` sözleşmesi eklendi, belge ile 1-1 eşleşme test edildi | feat(P0.3)
