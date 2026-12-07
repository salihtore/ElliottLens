# P19.7 — Alt sayım teşhisi: SOL 5m c2

Soru: Altın alt sayım `SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2` aracın ağacında hiçbir derinlikte düğüm olarak neden yok? Şüpheliler: max_depth, ölçek, çözünürlük. Kural değiştirilmedi. Gerçekler `tests/test_p19_subcount_diagnosis.py` ile sabitlendi.

## Sayımlar

- **c1** (üst sayım): diagonal 0@300H 1@314L 2@318H 3@326L 4@329H 5@333L. Oto N = 7, N_label = 5.
- **c2**: c1'in 1. bacağı (300→314). Diagonal 0@300H 1@304L 2@306H 3@309L 4@310H 5@314L. N_label = 2. Bacak uzunlukları 5, 3, 4, 2, 5 mum.
- **Eşleşme ölçütü** (P18.4): aracın ağacında `1` etiketli, uçları 300→314'e ±2 bar içinde olan kök olmayan bir düğüm aranır. Yani c2 ancak aracın c1'e benzer bir sayımı varsa ve o sayımın 1. dalgası 300→314 ise bulunabilir.

## Sonuç

c2 bulunamıyor, çünkü hiçbir analizde 1. dalgası 300→314 olan geçerli bir sayım yok. Asıl neden **ölçek** ve **çözünürlük**; **max_depth** neden değil.

## 1. Ölçek (oto N = 7 ve N = 10, 15, 20)

- c1'in iç pivotları (314, 318, 326, 329) yalnızca R-FRC-4 doğrulama ölçeklerinde pivot:
  - N=7'de ölçek 2 ve 3,
  - N=10'da ölçek 2 ve 5,
  - N=15'te ölçek 3,
  - N=20'de ölçek 5.
- Sayım ölçeklerinde (N, 2N, 4N) bu pivotlar hiç yok. Doğrulama ölçekleri yalnızca bacak doğrular, sayım seviyesi olmaz (R-FRC-4).
- Bu yüzden hiçbir sayımda 314'te biten bir bacak olamaz. Ağaçlarda 300'den başlayan bacak, sayım ölçeğinde 333'e kadar uzanıyor: 300→333, `base_unverified`.
- c2'nin iç pivotları (304, 306, 309, 310) incelenen her N'de (2, 5, 7, 10) yalnızca ölçek 2'de var.

## 2. Çözünürlük (c1'in N_label'ı N = 5)

- N = 5'te c1'in tüm pivotları sayım ölçeği 5'te var.
- 1. bacak (300→314) ölçek 5'te atomik. R-FRC-4 inişiyle ölçek 2'de 5 alt bacak görülüyor. Orada ihlalsiz tek aday, tam c2'nin barlarıyla (300-304-306-309-310-314) bir diagonal. Bacak bu yapıyla doğrulanıyor.
- Yani c2'nin yapısını araç da görüyor, ama yalnızca üst bacağın doğrulaması olarak. c2'nin kendi alt bacakları en ince ölçekte (2) atomik olduğu için etiketsiz kalıyor (R-FRC-3, R-DEC-7).
- c1'in 2–5. bacakları (314→318, 318→326, 326→329, 329→333; 5, 9, 4, 5 mum) ölçek 2'ye kadar atomik. R-FRC-4'ün tabanı N=2 olduğundan daha aşağı inilemiyor. Neden: (a) çözünürlük sınırı.
- Bu yüzden c1 geçersiz (R-FRC-3: 2, 3, 4, 5) ve 1. dalgası 300→314 olan bir sayım oluşmuyor.
- N = 5 recent ağaçlarında 300→314 düğümü var, ama başka sayımların etiketsiz `base_unverified` bacağı olarak; `1` etiketli değil. N = 5 full modda hiç geçerli sayım yok.

## 3. max_depth (neden değil)

- c2, c1 kökünün 1 derinlikteki çocuğu olurdu; varsayılan bütçe (`max_depth` 2) buna yeter.
- N = 5 ve N = 7'de, full ve recent modda `max_depth` 3 ile de 300→314'ü kapsayan `1` etiketli düğüm yok.
- Derinlik artırmak sonucu değiştirmiyor.

## Özet

| Şüpheli | Neden mi? | Kanıt |
| --- | --- | --- |
| max_depth | hayır | derinlik 3'te de düğüm yok; c2 derinlik 1 olurdu |
| ölçek | evet (oto N, 10, 15, 20) | 314/318/326/329 yalnızca doğrulama ölçeklerinde pivot; sayım ölçeğinde bacak 314'te bitemiyor |
| çözünürlük | evet (N_label 5) | c1'in 2–5. bacakları ölçek 2'ye kadar atomik (R-FRC-4 tabanı); c1 geçersiz, 1. dalga düğümü oluşmuyor. 300→314 ise ölçek 2'de c2'nin barlarıyla diagonal olarak doğrulanıyor |

Kural değişikliği önerilmiyor. Alt sayımın görünmesi, üst sayımın kendisinin geçerli olmasına bağlı. Bu da bu veride 5 dakikalık mumların çözünürlüğüyle sınırlı.
