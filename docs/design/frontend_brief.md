# ElliottLens – Arayüz Şartnamesi (tek kaynak)

Hedef: profesyonel bir "trading terminal" görünümü (TradingView/Bloomberg hissi), sakin ve yoğun bilgi taşıyan. Eğitim metni ve dolgu yok. Mevcut teknoloji (React + Lightweight Charts) korunur.

## 1. Yerleşim (≥1280 px)
```
┌─ Üst bar ───────────────────────────────────────────────────────────────┐
│ ElliottLens │ Sembol  Zaman dilimi │ CSV yükle │ Mod ▾  Pivot N ▾ │ Analiz Et │ ? │
├──────────────────────────────────────────────┬──────────────────────────┤
│                                              │ Sağ panel (360 px)       │
│          ANA GRAFİK (tüm yükseklik)          │  1) Sayımlar (liste)     │
│          derece aç/kapa araç çubuğu üstte    │  2) Seçili sayım ağacı   │
│                                              │  3) Kural uyumu          │
│                                              │  4) Geçersizleşme        │
│                                              ├──────────────────────────┤
│                                              │ Eylem çubuğu (yapışkan)  │
├──────────────────────────────────────────────┴──────────────────────────┤
│ Durum çubuğu: sayım sayısı · pivot sayısı · mod · N · tanı · kısayollar │
└─────────────────────────────────────────────────────────────────────────┘
```
- Grafik ekranın en az %70 yüksekliğini ve genişliğinin geri kalanını kaplar. Sayfada dikey kaydırma olmaz; sağ panel kendi içinde kayar.
- <1280 px: sağ panel alta çekmece olur.

## 2. Görsel dil
- Koyu tema, tek ton ailesi. Değişkenler (CSS custom properties):
  - `--bg #0B0E14`, `--surface #111622`, `--surface-2 #161C2A`, `--border #1E2636`
  - `--text #E6EAF2`, `--text-dim #8A94A8`, `--accent #4C9AFF`
  - mum: yükselen `#26A69A`, düşen `#EF5350`
  - derece renkleri: D0 `#FFD54A` (sarı), D1 `#22D3EE` (camgöbeği), D2 `#86EFAC` (yeşil), D3 `#C4B5FD`, D4 `#F9A8D4`
- Yazı tipi: arayüz Inter, sayılar JetBrains Mono (tabular-nums). Boyutlar: 12/13/14/16 px. Başlıklar büyük harf değil.
- Boşluk ölçeği 4 px tabanlı (4/8/12/16/24). Köşe yarıçapı 6 px, gölge yok, 1 px kenarlık.
- Düğmeler: Onayla yeşil, Reddet kırmızı, Düzelt turuncu ama dolgusuz/ince çerçeveli; ikon (lucide) + metin.
- Animasyon yalnızca 120–160 ms opaklık/renk geçişi.

## 3. Grafik üstü etiketler
- Etiket = küçük dolgulu rozet (yuvarlak köşeli), derece renginde kenar, metin derece renginde, siyah/koyu arka plan.
  Format: D0 `(1)` `(A)` · D1 `1` `a` · D2 `i` `ii` · alt derece `a'`.
- Tepe etiketi tepenin üstünde, dip etiketi dibin altında; çakışırsa dikey olarak kaydır (çakışma çözümü zorunlu).
- Dalga çizgisi kalınlığı: D0 2.5 px, D1 2 px, D2 1.5 px, D3+ 1 px; hafif saydam.
- Devam eden son dalga (`in_progress`) kesikli çizgi ve "?" rozeti.
- Doğrulanmamış/etiketsiz bacak çizilmez veya gri, ince ve etiketsiz çizilir.
- Üst araç çubuğunda derece aç/kapa (D0–D4 onay kutusu, renk önizlemeli) ve "etiketleri gizle".
- Geçersizleşme seviyesi: ince kırmızı kesikli çizgi, eksende rozet; üzerine gelince açıklama.
- Fare üzerine gelince pivotta tooltip: dalga adı, derece, fiyat, bir önceki dalgaya oran (geri alım/uzama).

## 4. Sağ panel
1. **Sayımlar:** satır = sıra no, yapı rozeti (itki/zigzag/flat/…), kapsam (örn. "412 mum"), güven puanı çubuğu. Seçili satır vurgulu. İlk satır "önerilen".
2. **Ağaç:** seçili sayımın bacakları katlanabilir ağaç (derece renkli nokta + etiket + aralık). Satıra tıklayınca grafik o dalgaya odaklanır.
3. **Kural uyumu:** geçen kuralların kimlikleriyle listesi (✓ R-IMP-1, …) ve uyarılar (⚠ marjinal, belirsiz). Kimliğe tıklayınca kural metni açılır.
4. **Geçersizleşme:** fiyat ve "bu seviye aşılırsa sayım geçersiz" cümlesi.
- Eylem çubuğu (yapışkan, panelin altı): Onayla · Reddet · Düzelt + not alanı (tek satır, genişleyebilir). Reddet seçilince neden çipleri açılır (fraktal ihlal, yanlış pivot, vb.).
- Klavye: `A` onayla, `R` reddet, `E` düzelt, `←/→` alternatif sayım, `1–5` derece aç/kapa, `?` yardım.

## 5. Durumlar
- Boş (veri yok): ortada tek satır yönlendirme + "CSV yükle" düğmesi. Eğitim metni yok; ayrıntı `?` penceresinde.
- Yükleniyor: grafik üstünde ince ilerleme çubuğu ve iskelet (skeleton) panel.
- Sayım bulunamadı: tanı paneli (ölçek başına pivot sayısı, ret nedenleri kural kimliğiyle, öneri: modu/N'i değiştir).
- Hata: kırmızı satır içi uyarı, yeniden dene.
- Etiketleme kaydedildi: kısa bildirim (toast), geri al seçeneği.

## 6. Teknik
- Lightweight Charts: etiketler için `ISeriesPrimitive`/özel çizim veya marker'lar; çakışma çözümü kendi katmanımızda.
- Durum yönetimi tek yerde (örn. zustand); bileşenler küçük ve test edilebilir.
- Erişilebilirlik: klavye ile tüm eylemler, odak halkası, kontrast ≥ 4.5:1, renkten bağımsız ipuçları (şekil/metin).
- Performans: 10k mum akıcı; etiketler yalnızca görünür aralıkta çizilir.

## 7. Kabul kontrol listesi (insan işaretler)
- [ ] 1440×900 ekran görüntüsünde sayfa kaydırması yok, grafik baskın.
- [ ] Eğitim paragrafı ana ekranda yok; `?` ile açılıyor.
- [ ] Etiketler çakışmıyor, tepe/dip yönü doğru, derece renkleri tutarlı.
- [ ] Derece aç/kapa çalışıyor.
- [ ] Sağ panel: liste, ağaç, kural uyumu, geçersizleşme dolu.
- [ ] Klavye kısayolları karar kaydediyor.
- [ ] Boş/yükleniyor/hata/sayım-yok durumları ayrı ayrı tasarlanmış.
- [ ] Konsol hatası yok; Playwright ekran görüntüsü testleri CI'da geçiyor.
