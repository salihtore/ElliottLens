# P28.1 — Alt veride ardışık aynı tür pivot (HH/LL)

Veri: `data/labels` (2026-12-10, P27 sonrası 1s backfill dahil). Kural belgesi değiştirilmedi.
Test: `tests/test_lower_pivot_alternation.py`.

## Sonuç: hata değil (R-PIV-2 eşit fitil)

Alt verideki pivot dizisinde görülen her ardışık aynı tür çift, fitilleri tam eşit iki mumdur. Pivot motoru bunları R-PIV-2 gereği tek bir `tie_group` içinde, ikisi de aday olarak tutar; R-PIV-3 eşit fitile uygulanmaz. Örnek: SOLUSDT_5m#c1 bacak 3, ölçek 3:

| Alt mum | Saat | Tür | Fiyat | tie_group |
| --- | --- | --- | --- | --- |
| 101 | 18:16 | H | 61.94 | 4 |
| 102 | 18:17 | H | 61.94 | 4 |
| 130 | 18:45 | L | 61.45 | 6 |
| 131 | 18:46 | L | 61.45 | 6 |

Parser ayrıştırmadan önce her eşit fitil dizisini tek pivota indirir (`_sanitize_ties`: bacak ucu olan üye, yoksa ilki; pivotlar değişmez, R-DEC-3). Ayrıştırılan dizi her ölçekte dönüşümlüdür (R-PIV-3).

Gerçek kümede bulunan ardışık aynı tür çiftler (ölçek: çift sayısı):

| Etiket | Alt | Eşit fitil çiftleri | Başka neden |
| --- | --- | --- | --- |
| AVAXUSDT_1h | 5m | 3: 5, 2: 6 | 0 |
| SOLUSDT_15m | 5m | 4: 1, 2: 1 | 0 |
| SOLUSDT_1m (1) | 1s | 8: 1854, 4: 2789 | 0 |
| SOLUSDT_1m 1830Z | 1s | 9: 464, 4: 738 | 0 |
| SOLUSDT_5m | 1m | 3: 9, 2: 16 | 0 |

Üç olası nedenden hiçbiri değil: uç ile ölçek pivotlarının birleşmesi değil (diziye uç eklenmiyor, aşağıya bkz.), pencere kesimi değil, veri hatası değil. 1s verisinde eşit fitil çok sık görülüyor (tick 0.01).

## Ayrı bulgu: bacak ucu alt ölçekte pivot olmalı (karar gerekiyor)

Motor, R-FRC-5 uç mumunu (uç çubuktaki uç fiyatlı en erken alt mum) yalnızca o mum alt ölçekte de bir pivotsa kullanabiliyor (`RecursiveParser._verify_on_finer`: `_finer_pos.get(start.index)`). Değilse bacak o ölçekte "iç pivot yok" (R-FRC-4) ile düşüyor. Kural metni ("Bacağın uçları … alt mumdur. İç yapı bu iki uç arasında doğrulanır") ucun ayrıca alt ölçek pivotu olmasını şart koşmuyor.

R-FRC-4 ile doğrulanmayan ve alt veriyle denenen 33 bacaktan 7'sinde bir uç, en az bir alt ölçekte pivot değil:

| Altın sayım | Bacak | Barlar | Alt uçlar | Ölçek: başlangıç/bitiş |
| --- | --- | --- | --- | --- |
| AVAXUSDT_1h#c1 | A | 50→59 | 1→117 | 3: kenar/ok, 2: kenar/ok |
| SOLUSDT_15m#c1 | 1 | 300→311 | 1→34 | 4: kenar/ok, 2: kenar/ok |
| SOLUSDT_15m#c1 | 5 | 331→334 | 94→103 | 4: ok/kenar, 2: ok/kenar |
| SOLUSDT_5m#c2 | 1 | 300→304 | 0→20 | 3: kenar/ok, 2: kenar/ok |
| SOLUSDT_1m (1)#c1 | 1 | 50→70 | 23→1222 | 8: ok/ok, 4: yok/ok |
| SOLUSDT_1m (1)#c3 | 1 | 106→121 | 3360→4266 | 8: yok/ok, 4: yok/ok |
| SOLUSDT_1m 1830Z#c1 | Y | 77→82 | 1672→1970 | 9: ok/ok, 4: ok/yok |

"kenar": uç, alt verinin ilk ya da son `ölçek` mumunda; R-PIV-1 için iki yanda yeterli mum yok, o ölçekte hiçbir zaman pivot olamaz. "yok": uç, ölçeğin N mumluk ucu değil. 7 bacak, 12 ölçek-bacak; 4 bacakta uç pencere kenarında. SOLUSDT_1m (1)#c1 bacak 1 ve SOLUSDT_1m 1830Z#c1 bacak Y'de diğer ölçeğin uçları uygun.

Kenar durumunun kaynağı ihtiyaç listesinin aralığı: `start` = ilk pivot mumunun açılışı, `end` = son pivot mumunun kapanışı (P25 kapısı madde 7: "R-FRC-5 yalnızca bacak çubuklarını okuduğu için yeterli"). Alt pivot çıkarımı (R-PIV-1) ucun iki yanında ölçek kadar mum ister; bu varsayım alt ölçek pivotları için yetmiyor. Kullanıcının örneği SOLUSDT_15m#c1 bacak 1 bu gruptadır. SOLUSDT_5m#c1 bacak 3'ün uçları her iki ölçekte pivot; o bacak alt veride gerçekten doğrulanmıyor (nedenleri P28.2).

Karar soruları `PROGRESS.md` > "Kural soruları" ve "Engeller" altında.
