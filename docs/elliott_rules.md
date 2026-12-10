# ElliottLens – Elliott Kural Belgesi (tek doğruluk kaynağı)

Sürüm: v1 (taslak). Düzenleyen: YALNIZCA insan. Ajan bu dosyayı değiştirmez; eksik veya belirsiz bulursa `PROGRESS.md` > "Kural soruları"na yazar.
`TODO(user)` = varsayılan değer önerilmiştir, onayın veya düzeltmen gerekir.
Fiyat yönü: "yukarı" = fiyat artışı. Tüm karşılaştırmalar fiyat üzerinden yapılır (piksel y'si değil).

## 1. Ölçüm ve pivot
- **R-MEAS-1** Karşılaştırmalarda yalnızca fitil (high/low) kullanılır, tolerans yoktur. Tam eşitlik ihlal sayılmaz; yalnızca aşma ihlaldir.
- **R-PIV-1** Bir mum, çevresindeki N muma (her iki yan) göre en uç high ise tepe, en uç low ise dip pivotudur. Birden çok N ile çok ölçekli pivot çıkarılır.
- **R-PIV-2** Fitilleri tam eşit ikili tepe/dip: pivot motoru ikisini de aday olarak işaretler (`tie_group`). Seçim sayım katmanında, iç sayıma veya önceki yapının parçası olup olmamasına göre yapılır.
- **R-PIV-3** Pivotlar sırayla tepe/dip olarak değişir. Ardışık aynı tip pivotta uç olan korunur.
- **R-PIV-4** Anlamlılık: pivotlar arası salınım 2 × ATR(14)'ten küçükse üst derece pivotu sayılmaz, alt dereceye ait kalır. Çok ölçek (N) mantığı korunur. ATR(14), salınımın bitiş pivotunun barında ölçülür. Küçük salınımda her iki uç pivot birden düşer (tepe/dip sırası bozulmaz, R-PIV-3). Filtre yalnızca üst ölçeklere (2N, 4N) uygulanır; temel N filtresiz kalır. ATR(14) tanımsız olan ilk 13 barda salınım filtrelenmez, korunur.
- **R-PIV-5** Otomatik ölçek seçimi: kullanıcı N vermediyse N adayları 5–30 arasından seçilir; temel ölçekte 1000 mum başına 20–60 pivot veren en küçük N kullanılır. Kullanıcı N verirse otomatik seçim yapılmaz. Hiçbir N adayı 20–60/1000 aralığına girmezse, aralığa en yakın yoğunluğu veren N seçilir (eşitlikte küçük N). Adaylar 5–30 arasındaki tüm tam sayılardır.
- **R-PIV-6** Aynı mumda hem tepe hem dip pivotu oluşuyorsa mum içi sıra bilinmez. O ölçekte bu mumdan başlayan veya biten bacaklar doğrulanmaz (başka bir ölçekte doğrulanabilir). Engel, dış mumu uç olarak taşıyan ya da içinden geçen bacağa uygulanır. Pivotlar değiştirilmez.

## 2. İtki (5 dalga, iç yapı 5-3-5-3-5)
- **R-IMP-1** 2. dalga 1. dalganın başlangıcını geçemez.
- **R-IMP-2** 3. dalga 1., 3. ve 5. dalgalar arasında en kısa olamaz.
- **R-IMP-3** 4. dalga 1. dalga fiyat bölgesine giremez (örtüşme yok).
- **R-IMP-4** 1, 3, 5 itkisel (5 alt dalga); 2 ve 4 düzeltici (3 alt dalga veya karmaşık).

## 3. Diyagonal
- **R-DIA-1** 4. dalga 1. dalga bölgesine girebilir (örtüşme serbest). 3. dalga en kısa olamaz.
- **R-DIA-2** Diyagonal tek yapıdır (`diagonal`); öncü ve bitiş diyagonali ayrı yapı değildir. Eski adlar (`leading_diagonal`, `ending_diagonal`) API'de ve içe aktarımda `diagonal` için takma ad olarak kabul edilir. Yakınsayan (daralan) kama; genişleyen diyagonal de kabul edilir.
- **R-DIA-3** İç yapı 5-3-5-3-5 ya da 3-3-3-3-3 olabilir; karışık olamaz (1., 3. ve 5. dalgaların hepsi 5'li ya da hepsi 3'lü). Hangisi olduğu bilgi olarak tutulur: `diagonal_535` / `diagonal_333`.
- **R-DIA-4** Diyagonalde 2. ve 4. dalgalar flat OLAMAZ (zigzag veya zigzag türevi olmalı).
- **R-DIA-5** Konum: diyagonal 1., 5., A ve C dalgası olabilir; 3. dalga olamaz.
- **R-DIA-6** 2. dalga 1. dalganın başlangıcını geçemez.

## 4. Düzeltmeler
- **R-ZZ-1** Zigzag 5-3-5 (a ve c itkisel veya diyagonal, b üçlü).
- **R-ZZ-2** b dalgası a'nın başlangıcını geçemez.
- **R-ZZ-3** c dalgası a'nın sonunu geçer. Kısalmış c (truncated) izin verilir, yalnızca c'nin 5 alt dalgası doğrulanmışsa; puanı düşürülür.
- **R-FLT-1** Flat 3-3-5.
- **R-FLT-2** Düzenli flat: b, a'nın en az %80'i kadar geri alır.
- **R-FLT-3** Genişleyen flat: b, a'nın başlangıcını aşar (en fazla a'nın %138'i); c, a'nın sonunu aşar. Koşan flat: c, a'nın sonuna ulaşmaz.
- **R-TRI-1** Üçgen 3-3-3-3-3 (a-b-c-d-e); yakınsayan trend çizgileri. e dalgası c'nin ötesine geçemez.
- **R-TRI-2** Üçgen yalnızca 4. dalga, B, X konumunda veya W-X-Y(-X-Z) kombinasyonunun SON bileşeni (Y/Z) olarak aranır. W üçgen olamaz. Konumu bilinmeyen kökte üçgene izin verilmez.
- **R-WXY-1** Çift/üçlü düzeltme: W-X-Y(-X-Z); X bağlantı dalgası üçlüdür.
- **R-WXY-2** W, Y, Z basit düzeltmelerdir (zigzag, flat); üçgen yalnızca son bileşen (Y/Z) olarak olabilir.
- **R-WXY-3** X dalgası W'nin başlangıcını geçemez (X, W'yi %100'den az geri alır). W ve Y aynı yöndedir. (Tam eşitlik ihlal sayılmaz, R-MEAS-1.)
- **R-WXY-4** W-X-Y sayımının geçersizleşme seviyesi W'nin başlangıcıdır.
- **R-WXY-5** Üçlü üç (`wxyxz`, etiketler W-X-Y-XX-Z): R-WXY-1–4 aynı mantıkla genişletilir. X ve XX bağlantı dalgaları üçlüdür (R-WXY-1). W, Y ve Z basit düzeltmelerdir (zigzag, flat); üçgen yalnızca son bileşen (Z) olabilir (R-WXY-2, R-TRI-2). X ve XX, W'nin başlangıcını geçemez; W, Y ve Z aynı yöndedir (R-WXY-3; tam eşitlik ihlal sayılmaz, R-MEAS-1). Geçersizleşme seviyesi W'nin başlangıcıdır (R-WXY-4).

## 5. Fraktal tutarlılık
- **R-FRC-1** İtkisel bacak 5, düzeltici bacak 3 alt dalgaya bölünür.
- **R-FRC-2** İç yapı net seçilemiyorsa ve geometrik olarak bariz 3'lü görünüyorsa, bacak düzeltici sayılır (herhangi bir düzeltici yapı).
- **R-FRC-3** İç yapısı doğrulanmamış bir bacak "5'li" etiketlenemez; sonuç "belirsiz" olur.
- **R-FRC-4** Bir bacak, bir alt ölçeğin pivotlarıyla doğrulanır. Alt ölçekte 3 bacak görünüyorsa düzeltici sayılır; 5 görünüyorsa 5'li olarak doğrulanır. En alt ölçekte iç pivot yoksa bacak "taban derece, doğrulanmamış" diye işaretlenir. Üst derecedeki hiçbir bacak, doğrulanmadan itkisel (5'li) etiketlenemez. Doğrulama için kullanılan alt ölçekler temel N'in altına da inebilir (N/2, N/4, en az N=2). N/2 ve N/4 tam sayı bölmesiyle hesaplanır (aşağı yuvarlama; N=15 → 7 ve 3), en az 2. Bu ince ölçekler yalnızca bacak doğrulaması içindir; sayım ağacındaki üst derece yapısını değiştirmez. Alt ölçeğe iniş: bacak, atomik olmadığı ilk ölçekte doğrulanamazsa ya da o ölçekte R-PIV-6 engeli varsa, R-FRC-4 kümesindeki (N/2, N/4, aşağı yuvarlama, en az 2) bir sonraki ince ölçekte denenir. Küme dışına inilmez, sayım derecesi değişmez. Bacak doğrulandığı ölçeği `verified_scale` olarak taşır.
- **R-FRC-5** (alt zaman dilimiyle doğrulama): Bir bacak R-FRC-4'ün ölçeklerinin hiçbirinde doğrulanamazsa ya da R-PIV-6 engeli varsa ve girdide alt zaman dilimi mumları bulunuyorsa, bacak bu mumlarla doğrulanır.
  - Alt zaman dilimi, analiz edilen zaman diliminin tam böleni olmalıdır. Yalnızca bir alt zaman dilimi kullanılır.
  - Bacağın uçları, ilgili mumun içinde alt verideki uç fiyatın (H için en yüksek high, L için en düşük low) bulunduğu mumdur. Aynı uç fiyat birden çok alt mumda varsa en erken olanı seçilir.
  - İç yapı bu iki uç arasında doğrulanır: 5'li bacağın içi 5, 3'lü bacağın içi 3. Ölçekler alt mum birimindedir ve R-FRC-4 dizisiyle aynı sayılardır (N/2, N/4, aşağı yuvarlama, en az 2; N sayım ölçeği).
  - Doğrulanan bacak verified_timeframe ve verified_scale taşır. Sayım derecesi ve etiketler değişmez.
  - R-PIV-6 engeli yalnızca o mumdaki tepe ve dibe bağlı bacaklar için, alt veri tepe ile dibin sırasını gösteriyorsa kalkar. Sıra sayımın gerektirdiğinin tersiyse bacak doğrulanmaz. Tepe ve dip alt veride de aynı mumdaysa engel sürer.
  - Alt veri yoksa ya da bacak alt veride de doğrulanamazsa R-FRC-3 geçerlidir.

## 6. Karar prosedürü
- **R-DEC-1** Birden çok geçerli sayım varsa hepsi döndürülür; kuralları en az zorlayan ve alternasyona uyan önde.
- **R-DEC-2** Hiçbir sayım kurallara uymuyorsa yapı düzeltici/belirsizdir; itkiye sığdırılmaz.
- **R-DEC-3** Pivot sayıma uydurulmaz; sayım pivotlara uydurulur.
- **R-DEC-4** Veri kesikse (başlangıç görünmüyorsa) ilgili kısım "olası" işaretlenir. Yalnızca BAŞLANGIÇ kesikliği için geçerlidir.
- **R-DEC-5** Devam eden son dalga: veri son mumda bitiyorsa son bacak tamamlanmamış olabilir. Kurallar tamamlanmış kısımda uygulanır, son dalga `in_progress` işaretlenir ve geçersizleşme seviyesi son fiyatla karşılaştırılır (aşılmışsa sayım geçersiz uyarısı). Geçersizleşme seviyesinin 'aşılması': sayım bittikten sonraki herhangi bir mumun fitilinin seviyeyi geçmesidir (eşitlik hariç, R-MEAS-1). Recent bitişi: recent modunda sayım son pivotta ya da bir önceki pivotta bitebilir; koşul, bitiş pivotunun türünün sayımın son hareket yönüyle uyumlu olmasıdır (aşağı → L, yukarı → H). Bitişten sonraki salınım `in_progress` kuyruğudur: etiketlenmez, doğrulanmaz, sayım düğümü değildir. Fiyat geçersizleşmesi yine son muma kadar tüm mumlarla kontrol edilir. Geçici bitiş: bitiş pivotundan sonra fiyat, sayım yönünde bitiş pivotunu aşmışsa (aşağı sayımda daha düşük low, yukarı sayımda daha yüksek high) son dalga açık sayılır. Sayım geçerli kalır ve bu durum geçersizleşme sayılmaz; sayım `end_provisional: true` taşır. Arayüzde son etiket soru işaretiyle gösterilir (ör. "5?", "C?").
- **R-DEC-6** Geçerli sayımlar önce kapsama (kapsadığı pivot/zaman aralığı, geniş olan önde), sonra puana göre sıralanır. Kısa alt aralıklar alternatif olarak kalır. Kapsam = sayım başlangıcı → sayım bitişi (`in_progress` kuyruğu kapsama girmez, R-DEC-5). Kapsam ve puan eşitse son pivotta biten önce gelir. `end_provisional` sıralamayı etkilemez (R-DEC-5).
- **R-DEC-7** Sayım bir ağaçtır. Her bacak için doğrulanmış alt derece sayımı varsa o da çizilir. Doğrulanamayan alt yapı etiketsiz bırakılır (R-FRC-3, R-FRC-4).

## 7. Yönergeler (puanlama; ihlal değildir)
- **G-ALT-1** Alternasyon: 2. dalga sert ise 4. dalga yatay (veya tersi).
- **G-FIB-1** 2. dalga genelde 0.5–0.618; 4. dalga genelde 0.236–0.382 geri alım.
- **G-FIB-2** 3. dalga genelde 1.618 × 1. dalga; uzamış 3. dalgada 2.618 × 1. dalga da yönergedir. 5. dalga ≈ 1. dalga veya 0.618 × (1–3 mesafesi).
- **G-TIME-1** Süre oranları puanlamaya girer, ihlal sayılmaz.
- **G-DIA-1** Diyagonalde (öncü ve bitiş) 4. dalga 1. dalganın fiyat alanına girmiyorsa diyagonalin yönerge puanı düşer. Ağaçtaki her diyagonal düğüme, diğer yönergeler nasıl toplanıyorsa öyle uygulanır. Amaç: aynı pivotlarda örtüşmesiz yapı varsa impulse diyagonalin önüne geçer. Kama şartı yoktur. Kural değil yönergedir; ihlal sayılmaz.

## 8. Kullanıcı eklemeleri
(Buraya yaz; kimlik ver: R-USR-1, R-USR-2 ...)
