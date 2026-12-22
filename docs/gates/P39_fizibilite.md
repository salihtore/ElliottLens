# P39 — Sıralayıcı (ML) fizibilitesi

Yalnızca ölçüm. Ürün kodu, kural belgesi ve motorun sırası değişmedi.

| Dal | İçerik |
| --- | --- |
| `feat/p39-ranker` | Bu rapor; ROADMAP'e Faz 39; faz sırası testine P39 |
| `exp/p39-ranker` (`7471eb3`) | Betik `scripts/experiments/p39_ranker.py` ve testi `test_p39_ranker.py` (10 test, yeşil) |

## Kısa cevap

1. **Bugünkü etiketlerle öğrenilemiyor.** Hiçbir model motorun bugünkü sırasını geçmedi.
   - Etiket başına birini dışarıda bırakınca kullanıcının sayımı ilk 3 öneride: motor 5/12, lojistik regresyon 5/12, ikili karşılaştırma 5/12.
   - İlk 10 öneride: motor 9/12, lojistik 9/12, ikili 7/12.
2. **Asıl darboğaz sıralama değil, aday üretimi.** 13 benzersiz çizimin yalnızca 6'sı motorun aday havuzunda var. Havuzda olmayan bir sayımı hiçbir sıralayıcı öne çıkaramaz.
3. **Kaç etiket gerekir:** Bugün öğrenilebilir (havuzda olan) çizim yalnızca 6 tane. Öğrenme eğrisi neredeyse düz.
   - Kaba tahmin: 30 etiketle ilk 3 isabeti %41–47, 50 etiketle %43–52. Motor bugün %42.
   - Belirsizlik çok büyük. Eğri yalnızca 3 noktadan çıkıyor ve tekrarlar arasında ilk 3 isabeti %0 ile %100 arasında değişiyor. Modelin motoru geçeceği gösterilemiyor.
   - Anlamlı bir deneme için en az ~30 havuzda bulunan çizim gerekir. Bugünkü oranla (6/13) bu, kabaca 60–70 çizim demek.
4. **Okunabilir tek güçlü sinyal: bacak içi geri çekilme.**
   - Kullanıcının çizdiği sayımlarda bir bacağın içindeki en büyük geri çekilme bacağın en çok %78'i (medyan %50).
   - Diğer adaylarda medyan %108. Yani bacağın içinde bacaktan büyük bir ters hareket var.
   - Okuma: bacak içi geri çekilme bacağın ~%80'ini aşınca kullanıcı o bacağı tek dalga saymıyor, alt dalgalara bölüyor. Bu gözlem 6 çizime dayanıyor.
5. **Sahte pozitif:** Yasak yapı, fikstürün kendi pivotlarında hiçbir modelde ilk 1'e ya da ilk 3'e girmedi (0).
   - Aynı ilk ve son pivotta ama farklı ara pivotlarla yasak yapı ilk 3'te: motor 1, iki model de 6.

**Öneri:** Sıralayıcı şimdi ürüne girmesin. Önce havuz kapsamı (çizimlerin yarısı aday bile değil), sonra etiket toplanması gerekir (aşağıda "Öneri").

## Ne ölçüldü

| Adım | Nasıl |
| --- | --- |
| Etiket kümesi | P37 anlık görüntüsü ve P31_tam. SOL 15m c1 çıkarıldı (P37.0). Aralık modunun reddettiği 20 mumdan kısa sayımlar grup olmadı. |
| Grup | Bir çizim × alt mum koşulu: etiketin ilk ve son pivotu arası seçim (aralık yolu, 20 pay mumu), alt mumlu ve alt mumsuz. 41 grup vardı. Aynı pivotlu kopyalar (P31 ile güncel kümede aynı sayım) çıkınca 27 grup kaldı. |
| Benzersiz çizim | Sembol + ilk ve son pivot zamanı: 13. SOL 1m c2 ile SOL 5m c1 aynı çizimin iki zaman dilimindeki halidir. P31 ve güncel AVAX 1h c1 aynı uçlarda, ara pivotları farklı. Dışarıda bırakmada bunlar birlikte çıkarıldı (sızıntı yok). |
| Aday havuzu | Ana liste (bütün geçerli sayımlar, motorun sırası) ve ardından iç yapı denetimi kapalı adaylar. Kodda bunu yapan bir ayar yok. P37'nin `include_unverified` yolu kullanıldı: fiyat kurallarının hepsine uyan, tek engeli R-FRC-3 olan adaylar. Grup başına en çok 200 aday. Ana liste her zaman tutuldu, kalan yer puan sırasıyla dolduruldu. 6 grupta kesildi; kesme yüzünden havuzdan düşen etiket 0. |
| Eşleşme | Aynı yapı (etiketin anlamına gelebilecek yapılardan biri) ve her pivot ±2 mum (BAR_TOLERANCE). |
| Ağ | Kullanılmadı: bütün mumlar yereldeydi. Model ve veri dışarı gönderilmedi. |

### Havuz kapsamı (özet)

| | Toplam | Havuzda | Havuzda değil |
| --- | --- | --- | --- |
| Grup | 27 | 12 | 15 |
| Benzersiz çizim | 13 | 6 | 7 |

- **Havuzda olanlar:** AVAX 1h c1 (flat), ETH 5m c1 (diyagonal), ETH 5m c2 (flat), ETH 1m c4 (diyagonal), SOL 16:35–19:20 diyagonali (1m c2 = 5m c1), SOL 5m c7 (itki; yalnızca alt mumsuz).
- **Havuzda olmayanlar:** ETH 1m c1, SOL 1m c1, SOL 1m c3, SOL 1m 18:30 c1 (W-X-Y), SOL 5m c4, SOL 5m c5, XRP 1h c1 (üçgen).
- Bunların motorda neden bulunamadığı P36/P37 raporlarında yazıyor (pivot o ölçekte yok, bitiş son pivotlarda değil, başka bir kural ihlali). Grup başına tam tablo Ek A'da.

## Özellikler

Her aday için 49 sayı hesaplandı. Hepsi açıklanabilir; motorun puanı ve kuralları değişmedi.

| Özellik | Anlamı |
| --- | --- |
| `score_total`, `score_fib`, `score_alt`, `score_time` | Motorun bileşik puanı ve bileşenleri (Fibonacci oranı, değişim, süre oranı) |
| `truncated_c`, `diagonal_shape`, `flat_marks` | Kısa kalan C sayısı (R-ZZ-3), genişlemeyen diyagonal payı (G-DIA-2), flat uyarıları (G-FLT-2/3/4) |
| `is_<yapı>` (9 adet) | Yapı türü: impulse, diagonal, zigzag, flat, triangle, double/triple zigzag, double/triple combo |
| `legs` | Bacak sayısı (3 ya da 5) |
| `log_n`, `scale_rel` | Aralık ölçeği N (log) ve adayın pivot ölçeği / N |
| `log_span`, `span_frac` | Adayın kapsadığı mum sayısı (log) ve kapsam / seçim uzunluğu |
| `at_start`, `at_end` | İlk pivot seçimin başında, son pivot seçimin sonunda (±2 mum) |
| `r21`, `r31`, `r43`, `r51`, `r53` | 5 bacaklıda fiyat uzunluğu oranları (log): 2/1, 3/1, 4/3, 5/1, 5/3 |
| `rCA`, `rBA` | 3 bacaklıda fiyat oranları (log): C/A, B/A |
| `t21` … `tBA` | Aynı oranlar, süre (mum sayısı) için |
| `retr_max` | Bacak içindeki en büyük geri çekilme (fitille), bacağın payı olarak; bacakların en büyüğü |
| `retr_mean` | Aynı geri çekilmenin bacaklar üzerinden ortalaması |
| `retr_trend` | Yalnızca yön bacaklarında (1-3-5 ya da A-C) en büyük iç geri çekilme |
| `unverified_legs` | İç yapısı doğrulanamayan bacak sayısı |
| `why_<neden>` (4 adet) | Doğrulanamama nedenine göre bacak sayısı: LEG_TOO_SHORT, NO_INNER_PIVOT, OUTSIDE_BAR, INNER_COUNT_NOT_VERIFIED |
| `verified` | Ana listede (iç yapı doğrulandı) |
| `invalidated` | `invalidated_by_price` |
| `log_tf`, `has_lower` | Zaman dilimi (dakika, log); istekte alt zaman dilimi mumu var |

## Modeller

| Model | Ne yapar |
| --- | --- |
| Taban çizgisi | Motorun bugünkü sırası: önce ana liste, sonra unverified adaylar, her biri kendi sırasıyla |
| Lojistik regresyon | Etiket = 1, aynı gruptaki diğer adaylar = 0. Her grup eşit ağırlıkta. |
| İkili karşılaştırma | "Etiket şu adaydan iyi mi?" çiftleri; grup başına eşit ağırlık |
| Gradient boosting | **Yapılmadı.** scikit-learn ve numpy `.venv312`'de yok, ağ kuralı PyPI'dan kurulumu yasaklıyor. 6 öğrenilebilir çizimle bir ağaç modeli bu çizimleri ezberler; bugün hiçbir şey katmaz. |

- İki model de saf Python'da: L2 cezalı lojistik regresyon, Newton adımlarıyla.
- Cezanın gücü λ = 1, sonuçlara bakmadan sabitlendi. Duyarlılığı aşağıda.
- Yeni bağımlılık eklenmedi.
- **Aşırı öğrenme riski çok yüksek:** 49 özellik var ve öğrenilebilir çizim 6.

## Değerlendirme

"İlk 3" kullanıcının sayımı motorun ya da modelin ilk 3 önerisinde demek. "Havuzdaki grup" yalnızca etiketin havuzda olduğu gruplar. Havuzda olmayan grup her modelde ıska sayılır.

### Birini dışarıda bırak (çizim başına)

`table loo`

| Model | Grup | İlk 1 | İlk 3 | İlk 10 | Medyan sıra | Havuzdaki grup | İlk 1 | İlk 3 | İlk 10 | Medyan sıra |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Motorun bugünkü sırası | 27 | 4 | 5 | 9 | 5 | 12 | 4 | 5 | 9 | 5 |
| Lojistik regresyon | 27 | 3 | 5 | 9 | 8 | 12 | 3 | 5 | 9 | 8 |
| İkili karşılaştırma | 27 | 4 | 5 | 7 | 8 | 12 | 4 | 5 | 7 | 8 |
| İkili, seçim-kapsam özellikleri yok | 27 | 2 | 4 | 5 | 18 | 12 | 2 | 4 | 5 | 18 |

- **Modeller sırayı karıştırıyor ama iyileştirmiyor.**
  - Motorun geç bulduğu iki çizimi öne alıyorlar: SOL 1m c2 69. sıradan 1–2'ye, ETH 1m c4 60'tan 6–8'e.
  - Motorun bulduklarını ise geriye itiyorlar: ETH 5m c1 1. sıradan 13–21'e.
- **Seçim-kapsam özellikleri** (`span_frac`, `at_start`, `at_end`) olmadan model belirgin biçimde kötüleşiyor.
  - Bu ölçümde seçim etiketin kendi aralığı. Model büyük ölçüde "seçimi baştan sona kaplayan aday" demeyi öğreniyor.
  - Bu bilgi yalnızca aralık modunda var; tüm grafik analizinde yok.

### Sembol başına dışarıda bırak

`table symbol`. Gruplar: SOL 16, ETH 7, AVAX 2, XRP 2.

| Model | İlk 1 | İlk 3 | İlk 10 | Medyan sıra (havuzdaki 12 grup) |
| --- | --- | --- | --- | --- |
| Motorun bugünkü sırası | 4 | 5 | 9 | 5 |
| Lojistik regresyon | 5 | 6 | 8 | 5 |
| İkili karşılaştırma | 5 | 5 | 6 | 13 |
| İkili, seçim-kapsam özellikleri yok | 4 | 5 | 6 | 20 |

- Lojistik ilk 3'te +1 grup, ilk 10'da −1 grup. Kazanç ve kayıp farklı çizimlerden geliyor: SOL 1m c2 öne geçiyor, ETH 5m c1 geriye düşüyor. 12 grupta 1 grupluk fark anlamlı değil.

### Öğrenme eğrisi

`table curve`. Her boyutta 30 rastgele eğitim kümesi (tohum 39). Test, eğitimde olmayan ve havuzda bulunan çizimlerin grupları. "Tümü" = birini dışarıda bırak.

| Eğitim çizimi | Model | Test grubu (ort.) | İlk 1 % | İlk 3 % | İlk 10 % | İlk 3 % aralığı (10.–90. yüzdelik) |
| --- | --- | --- | --- | --- | --- | --- |
| 5 | motor | 7,5 | 37 | 45 | 76 | 12–75 |
| 5 | lojistik | 7,5 | 18 | 35 | 55 | 0–75 |
| 5 | ikili | 7,5 | 17 | 31 | 53 | 0–75 |
| 10 | motor | 3,8 | 32 | 47 | 74 | 0–100 |
| 10 | lojistik | 3,8 | 21 | 31 | 67 | 0–67 |
| 10 | ikili | 3,8 | 23 | 32 | 53 | 0–67 |
| tümü (12) | motor | 12 | 33 | 42 | 75 | – |
| tümü (12) | lojistik | 12 | 25 | 42 | 75 | – |
| tümü (12) | ikili | 12 | 33 | 42 | 58 | – |
| 15 | – | – | – | – | – | ölçülemedi: yalnızca 13 benzersiz çizim var |

**Kaba tahmin.** İlk 3 isabetine `a + b·ln(etiket)` eğrisi uyduruldu:

| Model | Eğim (puan / ln etiket) | 30 etiket | 50 etiket |
| --- | --- | --- | --- |
| Lojistik | 4,2 | ≈ %41 | ≈ %43 |
| İkili | 9,7 | ≈ %47 | ≈ %52 |
| Motor (bugün) | – | %42 | %42 |

- **Belirsizlik:**
  - Eğri yalnızca 3 noktadan çıkıyor. 5 ve 10 çizimde modeller motorun altında.
  - 10 çizimde test yalnızca ~4 grup; tek bir grup isabeti 25 puan oynatıyor.
  - 30 ve 50 için doğru okuma şu: modelin motoru geçeceği ya da geçemeyeceği gösterilemiyor.
- **Eğrideki "etiket" çizilen her sayım,** havuzda olmayanlar da dahil. Öğrenmeye yalnızca havuzdakiler katkı veriyor.

### Sahte pozitif: 13 fikstür

`table fixtures`. Modeller bütün etiketlerle eğitildi. 16 vakanın 13'ü yasak yapı taşıyor, 3'ü kontrol.

| Ölçüt (13 fikstür toplamı) | Motor | Lojistik | İkili |
| --- | --- | --- | --- |
| İlk 1'de, fikstürün kendi pivotlarında yasak yapı | 0 | 0 | 0 |
| İlk 3'te, fikstürün kendi pivotlarında yasak yapı | 0 | 0 | 0 |
| İlk 1'de, aynı ilk ve son pivotta yasak yapı | 1 | 2 | 2 |
| İlk 3'te, aynı ilk ve son pivotta yasak yapı | 1 | 6 | 6 |

- Modellerin fazlası `w2_exceeds_w1_start_forbids_motive` (3) ve `wave_1_is_three` (3) fikstürlerinden geliyor. İkisinde de ilk 3'e aynı uçlarda ama başka ara pivotlarla bir itki ya da diyagonal adayı çıkıyor.
- Motorun tek vakası `leg_1_is_three`.
- Bu adaylar unverified adaylar; sayım değiller (P38'de olduğu gibi "uyarılı" gösterilirler). Yine de sıralayıcı, motorun geride tuttuğu yasak adlı adayları öne alıyor. Ürüne girerse bu ölçü kapıda tutulmalı.

### En etkili 10 özellik

`table features`. İkili karşılaştırma modeli bütün etiketlerle eğitildi (12 havuzlu grup). Ağırlık standartlaştırılmış özellik başına; + etiketi yukarı taşır.

| # | Özellik | Ağırlık | Etiket medyanı | Diğerleri medyanı | Okuma |
| --- | --- | --- | --- | --- | --- |
| 1 | `at_start` | +0,36 | 1,00 | 0,00 | Kullanıcının sayımı seçimin başından başlıyor (seçim etiketten yapıldığı için beklenen) |
| 2 | `is_flat` | +0,35 | 0 | 0 | Flat etiketi var (2 çizim); yapı önyargısı |
| 3 | `is_diagonal` | +0,35 | 1 | 0 | Etiketlerin çoğu diyagonal; yapı önyargısı |
| 4 | `retr_max` | −0,33 | 0,50 | 1,08 | Bacak içinde bacaktan büyük geri çekilme olan aday çizilmiyor |
| 5 | `scale_rel` | +0,29 | 1,00 | 1,00 | Etiketler aralığın kendi ölçeğinde (N); daha kaba ölçek aleyhte |
| 6 | `span_frac` | +0,24 | 1,00 | 0,82 | Seçimin tamamını kaplayan aday |
| 7 | `retr_mean` | −0,21 | 0,39 | 0,65 | 4 ile aynı yönde |
| 8 | `score_fib` | +0,20 | 0,50 | 0,50 | Fibonacci puanı biraz yardımcı |
| 9 | `diagonal_shape` | −0,20 | 1,00 | 1,00 | Etkisi küçük; medyanlar aynı |
| 10 | `is_triple_zigzag` | −0,19 | 0 | 0 | Üçlü zigzag çizilmemiş |

| Özellik | Etiket (en az / medyan / en çok) | Diğerleri (en az / medyan / en çok) |
| --- | --- | --- |
| `retr_max` | 0,44 / 0,50 / 0,78 | 0,29 / 1,08 / 2,00 |
| `retr_trend` | 0,23 / 0,50 / 0,78 | 0,00 / 0,71 / 2,00 |
| `unverified_legs` | 0 / 3 / 5 | 0 / 3 / 5 |
| `score_total` | 0,49 / 0,65 / 0,79 | 0,26 / 0,65 / 0,87 |

**Okunabilir yorum:**
- **Bacak içi geri çekilme.** Kullanıcının bacakları içinde, bacağın %78'inden büyük geri çekilme yok. Geri çekilme bundan büyükse kullanıcı o bacağı tek dalga saymıyor, alt dalgalara bölüyor. Motorun adaylarının yarısından çoğu bu sınırın üstünde.
- **Motorun puanı ayırt etmiyor.** `score_total`'ın medyanı etikette ve diğerlerinde aynı (0,65).
- **Doğrulanamayan bacak sayısı da ayırt etmiyor.** `unverified_legs`'in medyanı ikisinde de 3.
- **Yapı türü ağırlıkları bir kural değil, etiket önyargısı.** 13 çizimin 5'i diyagonal. Daha çok etiketle değişir.

### Duyarlılık (λ)

`table lambda`. Birini dışarıda bırak, havuzdaki 12 grup. Seçim için kullanılmadı.

| λ | Model | İlk 1 | İlk 3 | İlk 10 |
| --- | --- | --- | --- | --- |
| 0,1 | lojistik | 5 | 7 | 12 |
| 0,1 | ikili | 4 | 6 | 8 |
| 1 | lojistik | 3 | 5 | 9 |
| 1 | ikili | 4 | 5 | 7 |
| 10 | lojistik | 5 | 5 | 7 |
| 10 | ikili | 5 | 5 | 6 |

- λ = 0,1 lojistik daha iyi görünüyor (7/12, 12/12). Ancak bu sayı aynı 12 grupta seçilmiş olurdu. 12 grupta 2 grupluk fark gürültü düzeyinde; sonuç sayılmamalı.
- λ'ya bu kadar duyarlı olmak, verinin az olduğunun ayrı bir işareti.

## Öneri

**Sıralayıcı ürüne nasıl girer (girerse):**
- **Ayrı alan olarak.** Motorun sırası ve geçerlilik değişmez. Önerilen ad: `suggested_rank` (unverified adaylarda da).
  - Kural tabanlı sıra tek doğruluk kaynağı kalır. Model hiçbir adayı geçerli ya da geçersiz yapmaz.
  - Model yalnızca motorun ürettiği adaylar arasında sıralar.
- **Açılış koşulu (kapı):** En az 30 havuzda bulunan çizim. Birini ve sembolü dışarıda bırakmada ilk 3 isabeti motoru açıkça geçmeli (öneri: en az +10 puan). Fikstürlerin kendi pivotlarında yasak yapı 0 kalmalı. Aynı uçta yasak yapı motordan fazla olmamalı.
- **Seçim-kapsam özellikleri** yalnızca aralık modunda kullanılmalı. Tüm grafik analizi için ayrı değerlendirme gerekir.
- **Model kaydı ve sürümleme** P8.4'teki gibi. Rastgelelik yok; aynı girdi aynı sırayı verir.

**Hangi etiketler gerekiyor:**

| Boyut | Bugün (13 çizim) | Gereken |
| --- | --- | --- |
| Havuzda olan çizim | 6 | ≥ 30 |
| Zaman dilimi | 1m 6, 5m 5, 1h 2; 15m yok | Her TF'den ≥ 5 (1m, 5m, 15m, 1h) |
| Yapı | diyagonal 5, flat 2, zigzag 2, itki 1, üçgen 1, W-X-Y / double zigzag 2 | Her yapıdan ≥ 3; özellikle itki, zigzag ve üçgen |
| Sembol | SOL 7, ETH 4, AVAX 1, XRP 1 | ≥ 4 sembol, hiçbiri %40'tan fazla değil |
| Olumsuz örnek | Yok | Etiketleme akışındaki "Reddet" kararları. Her ret ikili karşılaştırma için doğrudan bir çifttir ve ucuzdur. |

**Daha önemli iş:** Çizimlerin yarısı (13'ün 7'si) havuzda yok. Bunlar için sıralayıcı hiçbir şey yapamaz. Kapsamı artıran iş (pivot ölçeği, bitişin son pivotlarda olması) sıralayıcıdan önce gelir.

## İnsanın vereceği kararlar

1. **Sıralayıcı şimdi ne olsun?**
   - a) P8 ertelenmiş kalsın. 30 havuzlu çizime ulaşınca bu ölçüm aynı komutla tekrarlansın. *(önerilen)*
   - b) Deneysel ayrı alan olarak hemen eklensin (kapı koşulu olmadan).
   - c) Tamamen bırakılsın; kural tabanlı sıra kalsın.
2. **Önce hangisi?**
   - a) Havuz kapsamı (havuzda olmayan 7 çizimin nedenlerine göre motor işi). *(önerilen)*
   - b) Etiket toplama.
   - c) İkisi paralel.
3. **Etiket hedefi:**
   - a) 30 havuzlu çizim, yukarıdaki dağılımla. *(önerilen)*
   - b) 50 havuzlu çizim.
   - c) Sayı değil, süre hedefi (ör. 4 hafta etiketleme).
4. **"Reddet" kararları eğitim verisi sayılsın mı?**
   - a) Evet, ikili karşılaştırma çifti olarak. *(önerilen)*
   - b) Hayır, yalnızca çizilen sayımlar.
5. **Ürüne girerse yeri:**
   - a) Ayrı alan (`suggested_rank`); motorun sırası değişmez. *(önerilen)*
   - b) Yalnızca unverified listesinin sırasını değiştirir.
   - c) Ana listenin sırasını değiştirir.
6. **Seçim-kapsam özellikleri:**
   - a) Yalnızca aralık modunda. *(önerilen)*
   - b) Hiç kullanılmasın.
   - c) Her yerde.
7. **Bağımlılık:** Model ürüne girerse,
   - a) Saf Python kalsın (bugünkü gibi; küçük doğrusal model için yeterli). *(önerilen)*
   - b) scikit-learn eklensin (yeni bağımlılık, ağdan kurulum gerekir).

## Yeniden üretim

Komutlar Git Bash'te, `exp/p39-ranker` dalının çalışma kopyasında koşulur. `DIR` boş bir klasördür.

```
P39_WORK=DIR .venv312/Scripts/python.exe scripts/experiments/p39_ranker.py collect
P39_WORK=DIR .venv312/Scripts/python.exe scripts/experiments/p39_ranker.py table coverage   # Ek A ve kapsam özeti
P39_WORK=DIR .venv312/Scripts/python.exe scripts/experiments/p39_ranker.py table loo        # birini dışarıda bırak + Ek B
P39_WORK=DIR .venv312/Scripts/python.exe scripts/experiments/p39_ranker.py table symbol
P39_WORK=DIR .venv312/Scripts/python.exe scripts/experiments/p39_ranker.py table curve
P39_WORK=DIR .venv312/Scripts/python.exe scripts/experiments/p39_ranker.py table fixtures
P39_WORK=DIR .venv312/Scripts/python.exe scripts/experiments/p39_ranker.py table features
P39_WORK=DIR .venv312/Scripts/python.exe scripts/experiments/p39_ranker.py table lambda
P39_WORK=DIR .venv312/Scripts/python.exe scripts/experiments/p39_ranker.py table all
.venv312/Scripts/python.exe -m pytest -q scripts/experiments/test_p39_ranker.py
```

- `table` komutu `DIR/pools.json` yoksa önce `collect`'i kendisi koşar. Bu yüzden her tablo tek komutla çıkar.
- Süreler: `collect` ~20 sn (4 süreç), `table all` ~2,5 dk.
- Sonuç deterministiktir: sabit tohum, rastgele başlangıç yok.
- Fikstür düzeneği `exp/label-range` dalındaki `label_range.py`'den okunur (`git show`).

## Ek A — Grup başına havuz

`table coverage`. "Havuz (kesilmeden)": 200 sınırından sonra ve önce aday sayısı. Sıralar her listenin kendi sırasıdır. Havuzda ana liste önce gelir.

| Etiket | Yapı | TF | Alt mum | N | Havuz (kesilmeden) | Ana liste | Unverified | Kesildi | Ana listede sıra | Unverified'da sıra | Havuzda |
|---|---|---|---|---|---|---|---|---|---|---|---|
| AVAX 1h c1 (dosya 1h 02.12 21:00) | flat | 1h | yok | 2 | 28 (28) | 0 | 28 | hayır | – | 1 | evet |
| AVAX 1h c1 (dosya 1h 02.12 21:00) | flat | 1h | var | 2 | 28 (28) | 0 | 28 | hayır | – | 1 | evet |
| ETH 1m c1 (dosya 1m 19.12 12:04) | zigzag | 1m | yok | 2 | 10 (10) | 0 | 10 | hayır | – | – | **hayır** |
| ETH 1m c1 (dosya 1m 19.12 12:04) | zigzag | 1m | var | 2 | 10 (10) | 0 | 10 | hayır | – | – | **hayır** |
| ETH 5m c1 (dosya 5m 17.12 01:40) | diagonal | 5m | yok | 4 | 200 (292) | 2 | 290 | evet | 1 | – | evet |
| ETH 5m c1 (dosya 5m 17.12 01:40) | diagonal | 5m | var | 4 | 200 (237) | 4 | 233 | evet | 2 | – | evet |
| ETH 5m c2 (dosya 5m 17.12 01:40) | flat | 5m | yok | 2 | 200 (211) | 0 | 211 | evet | – | 9 | evet |
| ETH 5m c2 (dosya 5m 17.12 01:40) | flat | 5m | var | 2 | 61 (61) | 2 | 59 | hayır | – | 5 | evet |
| ETH 1m c4 (dosya 5m 17.12 01:40) | diagonal | 1m | yok | 4 | 200 (688) | 0 | 688 | evet | – | 60 | evet |
| SOL 1m c1 (dosya 1m 06.12 15:45 (1)) | diagonal | 1m | yok | 2 | 136 (136) | 0 | 136 | hayır | – | – | **hayır** |
| SOL 1m c1 (dosya 1m 06.12 15:45 (1)) | diagonal | 1m | var | 2 | 136 (136) | 0 | 136 | hayır | – | – | **hayır** |
| SOL 1m c2 (dosya 1m 06.12 15:45 (1)) | diagonal | 1m | yok | 5 | 200 (480) | 8 | 472 | evet | – | 61 | evet |
| SOL 1m c2 (dosya 1m 06.12 15:45 (1)) | diagonal | 1m | var | 5 | 200 (480) | 8 | 472 | evet | – | 61 | evet |
| SOL 1m c3 (dosya 1m 06.12 15:45 (1)) | diagonal | 1m | yok | 4 | 90 (90) | 0 | 90 | hayır | – | – | **hayır** |
| SOL 1m c3 (dosya 1m 06.12 15:45 (1)) | diagonal | 1m | var | 4 | 90 (90) | 0 | 90 | hayır | – | – | **hayır** |
| SOL 1m c1 (dosya 1m 06.12 18:30) | double_zigzag | 1m | yok | 2 | 17 (17) | 0 | 17 | hayır | – | – | **hayır** |
| SOL 1m c1 (dosya 1m 06.12 18:30) | double_zigzag | 1m | var | 2 | 17 (17) | 0 | 17 | hayır | – | – | **hayır** |
| SOL 5m c1 (dosya 5m 05.12 15:35) | diagonal | 5m | yok | 2 | 61 (61) | 0 | 61 | hayır | – | 5 | evet |
| SOL 5m c1 (dosya 5m 05.12 15:35) | diagonal | 5m | var | 2 | 41 (41) | 1 | 40 | hayır | – | 4 | evet |
| SOL 5m c4 (dosya 5m 05.12 15:35) | zigzag | 5m | yok | 3 | 135 (135) | 0 | 135 | hayır | – | – | **hayır** |
| SOL 5m c4 (dosya 5m 05.12 15:35) | zigzag | 5m | var | 3 | 124 (124) | 0 | 124 | hayır | – | – | **hayır** |
| SOL 5m c5 (dosya 5m 05.12 15:35) | wxy | 5m | yok | 3 | 189 (189) | 0 | 189 | hayır | – | – | **hayır** |
| SOL 5m c5 (dosya 5m 05.12 15:35) | wxy | 5m | var | 3 | 74 (74) | 0 | 74 | hayır | – | – | **hayır** |
| SOL 5m c7 (dosya 5m 05.12 15:35) | impulse | 5m | yok | 2 | 7 (7) | 0 | 7 | hayır | – | 1 | evet |
| SOL 5m c7 (dosya 5m 05.12 15:35) | impulse | 5m | var | 2 | 1 (1) | 0 | 1 | hayır | – | – | **hayır** |
| XRP 1h c1 (dosya 1h 08.12 18:00) | triangle | 1h | yok | 5 | 200 (2260) | 13 | 2247 | evet | – | – | **hayır** |
| XRP 1h c1 (dosya 1h 08.12 18:00) | triangle | 1h | var | 5 | 200 (2208) | 17 | 2191 | evet | – | – | **hayır** |

## Ek B — Havuzdaki grupların sırası (birini dışarıda bırak)

`table loo`. Sıra havuz içindedir: ana liste önce, sonra unverified adaylar.

| Grup | Motor | Lojistik | İkili | İkili, kapsam özelliği yok |
| --- | --- | --- | --- | --- |
| AVAX 1h c1 | 1 | 1 | 1 | 1 |
| AVAX 1h c1, alt mum | 1 | 1 | 1 | 1 |
| ETH 5m c1 | 1 | 13 | 21 | 42 |
| ETH 5m c1, alt mum | 2 | 8 | 16 | 38 |
| ETH 5m c2 | 9 | 13 | 15 | 37 |
| ETH 5m c2, alt mum | 7 | 16 | 16 | 26 |
| ETH 1m c4 | 60 | 8 | 6 | 12 |
| SOL 1m c2 | 69 | 2 | 1 | 2 |
| SOL 1m c2, alt mum | 69 | 2 | 1 | 2 |
| SOL 5m c1 | 5 | 4 | 8 | 18 |
| SOL 5m c1, alt mum | 5 | 9 | 17 | 26 |
| SOL 5m c7 | 1 | 1 | 3 | 5 |
