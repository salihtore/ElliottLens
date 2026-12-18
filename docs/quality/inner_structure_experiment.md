# İç yapı doğrulaması deneyi (A / E1 / E2 / E3)

`scripts/experiments/inner_structure.py` üretir; elle düzenlenmez. Kural belgesi, `config/` ve `src/` değişmedi: deney anahtarları yalnızca betikte, süreç içi yama olarak (`RecursiveParser._leg_span`). Bütün koşullarda P31 kuralları açık, R-FRC-3 açık; aracın rakip sayımları da aynı koşulla üretilir. Kural önerisi yoktur.

## Koşullar

- **A**: mevcut kod (R-FRC-4 merdiveni: kendi ölçek, N/2, N/4; sonra R-FRC-5).
- **E1**: L mumluk bacak, N = max(2, ⌊L/4⌋) … max(2, ⌊L/12⌋) kabadan inceye taranır; 5'li ve 3'lü için ayrı ayrı, o türü veren ilk ölçek alınır. Etiket ZD'de bulunmayan tür için aynı tarama alt veride (L alt mum). R-PIV-6 her iki veride A gibi. Diyagonalin 1-3-5'i, A gibi, ilk doğrulayan ölçeğin türünü kullanır.
- **E2**: E1 + alt veride dış mum (bir alt ölçekte hem tepe hem dip olan mum ya da etiket ZD dış mumunun tepe ve dibini taşıyan tek alt mum) iki sırayla denenir; biri doğrulanırsa geçer (aralıkta en çok 4 dış mum = 2^4 sıra). Etiket ZD'de R-PIV-6 aynen.
- **E3**: E2 + diyagonalin 1-3-5'inde bacak hem 3'lü hem 5'li doğrulanabiliyorsa bütün bacakları aynı türde yapan atama aranır (R-DIA-3).

## Kısa özet

| Koşul | Altın (9) geçerli | Altın #1 | Yeni dosya (7) geçerli | Yeni #1 | Oto N aday, altın full / recent | Sahte pozitif | Süre (sn) |
|---|---|---|---|---|---|---|---|
| A | 0/9 | 0 | 0/7 | 0 | 4 (×1.00) / 27 (×1.00) | 0/11 | 97 |
| E1 | 0/9 | 0 | 1/7 | 0 | 4 (×1.00) / 62 (×2.30) | 1/11 | 45 |
| E2 | 0/9 | 0 | 1/7 | 0 | 4 (×1.00) / 62 (×2.30) | 1/11 | 49 |
| E3 | 0/9 | 0 | 1/7 | 0 | 6 (×1.50) / 74 (×2.74) | 1/11 | 49 |

#1: sayım oto N ya da N_label'da, full ya da recent'te birinci sırada (birebir ya da ±2 mum). Aday: oto N'de aracın etikete bakmadan bulduğu geçerli sayım sayısı, altın P31 dosyalarının toplamı; parantezde A'ya oran. Sahte pozitif: geçersiz beklenen fikstürlerden geçerli çıkan / toplam. Süre: denetim + oto N + N_label analizleri, bütün dosyalar.

## 1. Sayım başına

Sıra hücresi: `oto full / recent · N_label full / recent`; `#k` birebir, `≈#k` yalnızca ±2 mumla, `—` yok. İlk engel: denetimin ilk ihlali (parantez içi bacak).

### Altın sayımlar (P31)

| Sayım | Yapı | A | E1 | E2 | E3 |
|---|---|---|---|---|---|
| AVAX 1h 2100Z c1 | flat | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: C@91H)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: C@91H)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: C@91H)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: C@91H)<br>oto — / — · N_label N_label yok |
| SOL 15m 1330Z c1 | diagonal | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: 5@334L)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: 5@334L)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: 5@334L)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: 5@334L)<br>oto — / — · N_label N_label yok |
| SOL 1m 1545Z c1 | diagonal | geçersiz; ilk engel R-FRC-3 (1)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (4)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (4)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (4)<br>oto — / — · N_label — / — |
| SOL 1m 1545Z c2 | diagonal | geçersiz; ilk engel R-FRC-3 (4)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-DIA-3<br>oto — / — · N_label — / — | geçersiz; ilk engel R-DIA-3<br>oto — / — · N_label — / — | geçersiz; ilk engel R-DIA-3<br>oto — / — · N_label — / — |
| SOL 1m 1545Z c3 | diagonal | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: 0@106H)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: 0@106H)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: 0@106H)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: 0@106H)<br>oto — / — · N_label N_label yok |
| SOL 1m 1830Z c1 | wxy | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: Y@82H)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: Y@82H)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: Y@82H)<br>oto — / — · N_label N_label yok | geçersiz; ilk engel NOT_ON_SCALE (ölçekte yok: Y@82H)<br>oto — / — · N_label N_label yok |
| SOL 5m 1535Z c1 | diagonal | geçersiz; ilk engel R-FRC-3 (3)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (4)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-DIA-3<br>oto — / — · N_label — / — | geçersiz; ilk engel R-DIA-3<br>oto — / — · N_label — / — |
| SOL 5m 1535Z c2 | diagonal | geçersiz; ilk engel R-FRC-3 (3)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (2)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-DIA-3<br>oto — / — · N_label — / — | geçersiz; ilk engel R-DIA-3<br>oto — / — · N_label — / — |
| SOL 5m 1535Z c3 | wxyxz | geçersiz; ilk engel R-FRC-3 (XX)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (Y)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (Y)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (Y)<br>oto — / — · N_label — / — |

Bacak başına doğrulanan tür (5 = itkisel/diyagonal, 3 = düzeltici, — = doğrulanmadı) ve tüm ihlaller:

| Sayım | A | E1 | E2 | E3 |
|---|---|---|---|---|
| AVAX 1h 2100Z c1 | A:— B:— C:—<br>NOT_ON_SCALE, R-FRC-3 (A), R-FRC-3 (B), R-FRC-3 (C) | A:3 B:3 C:3<br>NOT_ON_SCALE | A:3 B:3 C:3<br>NOT_ON_SCALE | A:3 B:3 C:3<br>NOT_ON_SCALE |
| SOL 15m 1330Z c1 | 1:5 2:3 3:5 4:— 5:3<br>NOT_ON_SCALE, R-FRC-3 (4) | 1:5/3 2:— 3:5/3 4:— 5:3<br>NOT_ON_SCALE, R-FRC-3 (2), R-FRC-3 (4) | 1:5/3 2:— 3:5/3 4:— 5:3<br>NOT_ON_SCALE, R-FRC-3 (2), R-FRC-3 (4) | 1:5/3 2:— 3:5/3 4:— 5:3<br>NOT_ON_SCALE, R-FRC-3 (2), R-FRC-3 (4) |
| SOL 1m 1545Z c1 | 1:— 2:3 3:— 4:— 5:—<br>R-FRC-3 (1), R-FRC-3 (3), R-FRC-3 (4), R-FRC-3 (5) | 1:5 2:3 3:3 4:— 5:3<br>R-FRC-3 (4), R-DIA-3 | 1:5 2:3 3:3 4:— 5:3<br>R-FRC-3 (4), R-DIA-3 | 1:5 2:3 3:3 4:— 5:3<br>R-FRC-3 (4), R-DIA-3 |
| SOL 1m 1545Z c2 | 1:5 2:3 3:3 4:— 5:—<br>R-FRC-3 (4), R-FRC-3 (5), R-DIA-3 | 1:5 2:3 3:3 4:3 5:3<br>R-DIA-3 | 1:5 2:3 3:3 4:3 5:3<br>R-DIA-3 | 1:5 2:3 3:3 4:3 5:3<br>R-DIA-3 |
| SOL 1m 1545Z c3 | 1:— 2:3 3:3 4:— 5:—<br>NOT_ON_SCALE, R-FRC-3 (1), R-FRC-3 (4), R-FRC-3 (5) | 1:3 2:3 3:3 4:3 5:3<br>NOT_ON_SCALE | 1:3 2:3 3:3 4:3 5:3<br>NOT_ON_SCALE | 1:3 2:3 3:3 4:3 5:3<br>NOT_ON_SCALE |
| SOL 1m 1830Z c1 | W:— X:3 Y:—<br>NOT_ON_SCALE, R-FRC-3 (W), R-FRC-3 (Y) | W:3 X:3 Y:—<br>NOT_ON_SCALE, R-FRC-3 (Y) | W:3 X:3 Y:—<br>NOT_ON_SCALE, R-FRC-3 (Y) | W:3 X:3 Y:—<br>NOT_ON_SCALE, R-FRC-3 (Y) |
| SOL 5m 1535Z c1 | 1:5 2:3 3:— 4:— 5:3<br>R-FRC-3 (3), R-FRC-3 (4), R-DIA-3 | 1:5 2:3 3:3 4:— 5:3<br>R-FRC-3 (4), R-DIA-3 | 1:5 2:3 3:3 4:3 5:3<br>R-DIA-3 | 1:5 2:3 3:3 4:3 5:3<br>R-DIA-3 |
| SOL 5m 1535Z c2 | 1:5 2:3 3:— 4:— 5:3<br>R-FRC-3 (3), R-FRC-3 (4), R-DIA-3 | 1:5 2:— 3:— 4:— 5:3<br>R-FRC-3 (2), R-FRC-3 (3), R-FRC-3 (4), R-DIA-3 | 1:5 2:3 3:3 4:3 5:3<br>R-DIA-3 | 1:5 2:3 3:3 4:3 5:3<br>R-DIA-3 |
| SOL 5m 1535Z c3 | W:3 X:3 Y:3 XX:— Z:—<br>R-FRC-3 (XX), R-FRC-3 (Z), R-WXY-2 (W), R-WXY-2 (Y) | W:3 X:3 Y:— XX:— Z:—<br>R-FRC-3 (Y), R-FRC-3 (XX), R-FRC-3 (Z), R-WXY-2 (W) | W:3 X:3 Y:— XX:— Z:—<br>R-FRC-3 (Y), R-FRC-3 (XX), R-FRC-3 (Z), R-WXY-2 (W) | W:3 X:3 Y:— XX:— Z:—<br>R-FRC-3 (Y), R-FRC-3 (XX), R-FRC-3 (Z), R-WXY-2 (W) |

### Yeni dosya (SOL 5m 1535Z–0515Z)

| Sayım | Yapı | A | E1 | E2 | E3 |
|---|---|---|---|---|---|
| SOL 5m 1535Z c1 (yeni) | diagonal | geçersiz; ilk engel R-FRC-3 (3)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (4)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-DIA-3<br>oto — / — · N_label — / — | geçersiz; ilk engel R-DIA-3<br>oto — / — · N_label — / — |
| SOL 5m 1535Z c2 (yeni) | diagonal | geçersiz; ilk engel R-FRC-3 (3)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (2)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-DIA-3<br>oto — / — · N_label — / — | geçersiz; ilk engel R-DIA-3<br>oto — / — · N_label — / — |
| SOL 5m 1535Z c3 (yeni) | wxyxz | geçersiz; ilk engel R-FRC-3 (XX)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (Y)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (Y)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (Y)<br>oto — / — · N_label — / — |
| SOL 5m 1535Z c4 (yeni) | zigzag | geçersiz; ilk engel R-ZZ-1 (B)<br>oto — / — · N_label — / — | geçerli<br>oto — / — · N_label — / — | geçerli<br>oto — / — · N_label — / — | geçerli<br>oto — / — · N_label — / — |
| SOL 5m 1535Z c5 (yeni) | wxy | geçersiz; ilk engel R-FRC-3 (W)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-WXY-2 (W)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-WXY-2 (W)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-WXY-2 (W)<br>oto — / — · N_label — / — |
| SOL 5m 1535Z c6 (yeni) | zigzag | geçersiz; ilk engel R-FRC-3 (A)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (A)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (A)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (A)<br>oto — / — · N_label — / — |
| SOL 5m 1535Z c7 (yeni) | impulse | geçersiz; ilk engel R-FRC-3 (2)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (2)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (2)<br>oto — / — · N_label — / — | geçersiz; ilk engel R-FRC-3 (2)<br>oto — / — · N_label — / — |

Bacak başına doğrulanan tür (5 = itkisel/diyagonal, 3 = düzeltici, — = doğrulanmadı) ve tüm ihlaller:

| Sayım | A | E1 | E2 | E3 |
|---|---|---|---|---|
| SOL 5m 1535Z c1 (yeni) | 1:5 2:3 3:— 4:— 5:3<br>R-FRC-3 (3), R-FRC-3 (4), R-DIA-3 | 1:5 2:3 3:3 4:— 5:3<br>R-FRC-3 (4), R-DIA-3 | 1:5 2:3 3:3 4:3 5:3<br>R-DIA-3 | 1:5 2:3 3:3 4:3 5:3<br>R-DIA-3 |
| SOL 5m 1535Z c2 (yeni) | 1:5 2:3 3:— 4:— 5:3<br>R-FRC-3 (3), R-FRC-3 (4), R-DIA-3 | 1:5 2:— 3:— 4:— 5:3<br>R-FRC-3 (2), R-FRC-3 (3), R-FRC-3 (4), R-DIA-3 | 1:5 2:3 3:3 4:3 5:3<br>R-DIA-3 | 1:5 2:3 3:3 4:3 5:3<br>R-DIA-3 |
| SOL 5m 1535Z c3 (yeni) | W:3 X:3 Y:3 XX:— Z:—<br>R-FRC-3 (XX), R-FRC-3 (Z), R-WXY-2 (W), R-WXY-2 (Y) | W:3 X:3 Y:— XX:— Z:—<br>R-FRC-3 (Y), R-FRC-3 (XX), R-FRC-3 (Z), R-WXY-2 (W) | W:3 X:3 Y:— XX:— Z:—<br>R-FRC-3 (Y), R-FRC-3 (XX), R-FRC-3 (Z), R-WXY-2 (W) | W:3 X:3 Y:— XX:— Z:—<br>R-FRC-3 (Y), R-FRC-3 (XX), R-FRC-3 (Z), R-WXY-2 (W) |
| SOL 5m 1535Z c4 (yeni) | A:5 B:5 C:3<br>R-ZZ-1 (B), R-ZZ-1 (C) | A:5/3 B:5/3 C:5/3<br>ihlal yok | A:5/3 B:5/3 C:5/3<br>ihlal yok | A:5/3 B:5/3 C:5/3<br>ihlal yok |
| SOL 5m 1535Z c5 (yeni) | W:— X:— Y:3<br>R-FRC-3 (W), R-FRC-3 (X), R-WXY-2 (Y) | W:3 X:3 Y:3<br>R-WXY-2 (W), R-WXY-2 (Y) | W:3 X:3 Y:3<br>R-WXY-2 (W), R-WXY-2 (Y) | W:3 X:3 Y:3<br>R-WXY-2 (W), R-WXY-2 (Y) |
| SOL 5m 1535Z c6 (yeni) | A:— B:3 C:3<br>R-FRC-3 (A), R-ZZ-1 (C) | A:— B:3 C:—<br>R-FRC-3 (A), R-FRC-3 (C) | A:— B:3 C:—<br>R-FRC-3 (A), R-FRC-3 (C) | A:— B:3 C:—<br>R-FRC-3 (A), R-FRC-3 (C) |
| SOL 5m 1535Z c7 (yeni) | 1:5 2:— 3:3 4:— 5:—<br>R-FRC-3 (2), R-FRC-3 (4), R-FRC-3 (5), R-IMP-4 (3) | 1:3 2:— 3:3 4:— 5:3<br>R-FRC-3 (2), R-FRC-3 (4), R-IMP-4 (1), R-IMP-4 (3), R-IMP-4 (5) | 1:3 2:— 3:3 4:3 5:3<br>R-FRC-3 (2), R-IMP-4 (1), R-IMP-4 (3), R-IMP-4 (5) | 1:3 2:— 3:3 4:3 5:3<br>R-FRC-3 (2), R-IMP-4 (1), R-IMP-4 (3), R-IMP-4 (5) |

## 2. Gevşeme: oto N'de geçerli aday sayısı ve yapı türleri

Etikete bakılmadan, dosyanın oto N analizinde aracın bulduğu bütün geçerli sayımlar.

| Dosya | Koşul | N | full toplam | full türler | recent toplam | recent türler |
|---|---|---|---|---|---|---|
| AVAX_1h_20261202T2100Z_20261206T | A | 7 | 0 | — | 0 | — |
| AVAX_1h_20261202T2100Z_20261206T | E1 | 7 | 0 | — | 0 | — |
| AVAX_1h_20261202T2100Z_20261206T | E2 | 7 | 0 | — | 0 | — |
| AVAX_1h_20261202T2100Z_20261206T | E3 | 7 | 0 | — | 0 | — |
| SOL_15m_20261203T1330Z_20261207T | A | 9 | 0 | — | 2 | flat 1, zigzag 1 |
| SOL_15m_20261203T1330Z_20261207T | E1 | 9 | 0 | — | 7 | flat 3, zigzag 4 |
| SOL_15m_20261203T1330Z_20261207T | E2 | 9 | 0 | — | 7 | flat 3, zigzag 4 |
| SOL_15m_20261203T1330Z_20261207T | E3 | 9 | 0 | — | 7 | flat 3, zigzag 4 |
| SOL_1m_20261206T1545Z_20261206T1 | A | 17 | 0 | — | 0 | — |
| SOL_1m_20261206T1545Z_20261206T1 | E1 | 17 | 0 | — | 0 | — |
| SOL_1m_20261206T1545Z_20261206T1 | E2 | 17 | 0 | — | 0 | — |
| SOL_1m_20261206T1545Z_20261206T1 | E3 | 17 | 0 | — | 0 | — |
| SOL_1m_20261206T1830Z_20261206T1 | A | 18 | 0 | — | 0 | — |
| SOL_1m_20261206T1830Z_20261206T1 | E1 | 18 | 0 | — | 0 | — |
| SOL_1m_20261206T1830Z_20261206T1 | E2 | 18 | 0 | — | 0 | — |
| SOL_1m_20261206T1830Z_20261206T1 | E3 | 18 | 0 | — | 0 | — |
| SOL_5m_20261205T1535Z_20261206T2 | A | 7 | 4 | flat 2, zigzag 2 | 25 | flat 11, impulse 4, zigzag 10 |
| SOL_5m_20261205T1535Z_20261206T2 | E1 | 7 | 4 | flat 1, impulse 2, zigzag 1 | 55 | double_zigzag 2, flat 22, impulse 10, zigzag 21 |
| SOL_5m_20261205T1535Z_20261206T2 | E2 | 7 | 4 | flat 1, impulse 2, zigzag 1 | 55 | double_zigzag 2, flat 22, impulse 10, zigzag 21 |
| SOL_5m_20261205T1535Z_20261206T2 | E3 | 7 | 6 | flat 1, impulse 2, zigzag 3 | 67 | diagonal(535) 4, double_zigzag 2, flat 24, impulse 10, zigzag 27 |
| SOL_5m_20261205T1535Z_20261207T0 | A | 7 | 0 | — | 26 | diagonal(333) 8, double_combo 6, flat 4, zigzag 8 |
| SOL_5m_20261205T1535Z_20261207T0 | E1 | 7 | 1 | flat 1 | 157 | diagonal(333) 52, double_combo 34, double_zigzag 2, flat 35, impulse 7, zigzag 27 |
| SOL_5m_20261205T1535Z_20261207T0 | E2 | 7 | 1 | flat 1 | 157 | diagonal(333) 52, double_combo 34, double_zigzag 2, flat 35, impulse 7, zigzag 27 |
| SOL_5m_20261205T1535Z_20261207T0 | E3 | 7 | 1 | flat 1 | 167 | diagonal(333) 52, diagonal(535) 4, double_combo 34, double_zigzag 2, flat 35, impulse 7, zigzag 33 |

Altın P31 dosyalarının toplamı (oto N), yapı türüne göre:

| Koşul | full | recent |
|---|---|---|
| A | flat 2, zigzag 2 | flat 12, impulse 4, zigzag 11 |
| E1 | flat 1, impulse 2, zigzag 1 | double_zigzag 2, flat 25, impulse 10, zigzag 25 |
| E2 | flat 1, impulse 2, zigzag 1 | double_zigzag 2, flat 25, impulse 10, zigzag 25 |
| E3 | flat 1, impulse 2, zigzag 3 | diagonal(535) 4, double_zigzag 2, flat 27, impulse 10, zigzag 31 |

## 3. Sahte pozitif: geçersiz beklenen fikstürler

Betikten, pytest değil. `verified_wave_counts.json` senaryoları pivot dizisidir; her pivot 5 mum arayla `label_helpers.series_from_vertices` mumlarına konur (E koşulları ölçek taraması için mum ister); A aynı mumlarla koşar. `tests/fixtures/labels/invalid` biçimce geçersiz etiket dosyasıdır (içe aktarma reddeder), sayım denetimine girmez.

| Fikstür | Beklenen | A | E1 | E2 | E3 |
|---|---|---|---|---|---|
| fixtures/labels SYNUSDT c1 impulse (N=4) | geçersiz | ✓ geçersiz (R-FRC-3) | ✓ geçersiz (R-FRC-3) | ✓ geçersiz (R-FRC-3) | ✓ geçersiz (R-FRC-3) |
| fixtures/labels SYNUSDT c1 impulse (N=oto) | geçersiz | ✓ geçersiz (R-FRC-3) | ✓ geçersiz (R-FRC-3) | ✓ geçersiz (R-FRC-3) | ✓ geçersiz (R-FRC-3) |
| test_label_audit: R-IMP-3 sentetik itki (N=2) | geçersiz | ✓ geçersiz (R-FRC-3, R-IMP-3) | ✓ geçersiz (R-FRC-3, R-IMP-3) | ✓ geçersiz (R-FRC-3, R-IMP-3) | ✓ geçersiz (R-FRC-3, R-IMP-3) |
| verified_wave_counts: bullish_impulse_basic | counted; yasak: — | ✓ counted; impulse | ✓ counted; impulse | ✓ counted; impulse | ✓ counted; impulse |
| verified_wave_counts: bearish_impulse_basic | counted; yasak: — | ✓ counted; impulse | ✓ counted; impulse | ✓ counted; impulse | ✓ counted; impulse |
| verified_wave_counts: overlapping_w4_diagonal_not_impulse | counted; yasak: impulse | ✓ counted; diagonal | ✓ counted; diagonal | ✓ counted; diagonal | ✓ counted; diagonal |
| verified_wave_counts: w2_exceeds_w1_start_forbids_motive | corrective_or_uncertain; yasak: diagonal, impulse | ✓ corrective_or_uncertain; sayım yok | ✓ corrective_or_uncertain; sayım yok | ✓ corrective_or_uncertain; sayım yok | ✓ corrective_or_uncertain; sayım yok |
| verified_wave_counts: w3_shortest_forbids_motive | corrective_or_uncertain; yasak: diagonal, impulse | ✓ corrective_or_uncertain; sayım yok | ✗ SAHTE POZİTİF counted; zigzag (zigzag 99.5-130.5-127.5-158.5) | ✗ SAHTE POZİTİF counted; zigzag (zigzag 99.5-130.5-127.5-158.5) | ✗ SAHTE POZİTİF counted; zigzag (zigzag 99.5-130.5-127.5-158.5) |
| verified_wave_counts: bearish_expanded_flat_forbids_zigzag | counted; yasak: impulse, zigzag | ✓ counted; flat | ✓ counted; flat | ✓ counted; flat | ✓ counted; flat |
| verified_wave_counts: converging_triangle_wave4 | counted; yasak: impulse | ✓ counted; triangle | ✓ counted; triangle | ✓ counted; triangle | ✓ counted; triangle |
| verified_wave_counts: too_few_pivots_uncertain_fallback | corrective_or_uncertain; yasak: flat, impulse, zigzag | ✓ corrective_or_uncertain; sayım yok | ✓ corrective_or_uncertain; sayım yok | ✓ corrective_or_uncertain; sayım yok | ✓ corrective_or_uncertain; sayım yok |

## 4. Süre

Dosya başına, saniye: denetim + oto N (full, recent) + N_label (full, recent). Aynı makine, tek süreç, sırayla. E koşullarında bacak doğrulaması dosya içinde bütün N ve kipler arasında paylaşılır (bacak doğrulaması sayım N'inden bağımsız).

| Dosya | A | E1 | E2 | E3 | E3 / A |
|---|---|---|---|---|---|
| AVAX_1h_20261202T2100Z_20261206T1700Z | 0.6 | 0.7 | 0.7 | 0.7 | ×1.1 |
| SOL_15m_20261203T1330Z_20261207T0115Z | 0.2 | 0.3 | 0.3 | 0.3 | ×1.5 |
| SOL_1m_20261206T1545Z_20261206T1952Z (1) | 2.2 | 24.7 | 24.8 | 24.6 | ×11.2 |
| SOL_1m_20261206T1830Z_20261206T1952Z | 0.1 | 0.7 | 0.7 | 0.7 | ×14.2 |
| SOL_5m_20261205T1535Z_20261206T2320Z | 26.5 | 6.3 | 8.2 | 7.9 | ×0.3 |
| SOL_5m_20261205T1535Z_20261207T0515Z | 67.2 | 12.7 | 14.3 | 14.7 | ×0.2 |

E koşullarının iç sayaçları (bütün dosyalar):

| Koşul | ZD ölçeği | alt ölçek | E2 dış mumlu aralık | E2 sıra | E2 atlanan (>4) | E2 tek-mum engeli kalkan | E1/E2 diyagonal süzülen |
|---|---|---|---|---|---|---|---|
| E1 | 297 | 2509 | 0 | 0 | 0 | 0 | 52 |
| E2 | 297 | 2509 | 34015 | 62617 | 0 | 0 | 52 |
| E3 | 297 | 2509 | 34015 | 62617 | 0 | 0 | 0 |

## Ölçüm notları

- Doğrulanan bacak üst ağaca alt ağacı olmadan, yapı + ölçek + alt dalga sayısıyla geçer (A'nın R-FRC-5 bacağı gibi). Alt ağaç kurulurken fraktal denetimden geçti. Puanlamanın alt ağaca bakan kısımları bu yüzden E'de A'dan farklı görebilir; geçerlilik etkilenmez.
- E'de bacak, uçları o ölçeğin pivotu (aynı tür) değilse o ölçekte denenmez (A'daki gibi). Alt veride üst bacağın iki ucu P28 gereği her ölçekte pivottur; alt bacakların uçları ise o alt ölçeğin pivotu olmalıdır.
- Etiket ZD dış mumu için R-PIV-6 kapsamı A'daki gibi analizin ölçekleridir (`outside_bars_of`).
- Boş analizlerde yakın-ret (near-miss) araması kapatıldı (yalnızca `nearest_rejected`'i besler; burada raporlanmıyor).
- Derinlik bütçesi 2 (analiz varsayılanı), her koşulda aynı.

