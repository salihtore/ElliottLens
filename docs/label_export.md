# Etiket dışa aktarım şeması

Etiket kayıtları SQLite veritabanında tutulur. CSV veya Parquet çıktısı üretmek için:

```powershell
python scripts/export_labels.py --database data/labels.sqlite3 --output exports/labels.csv
python scripts/export_labels.py --database data/labels.sqlite3 --output exports/labels.parquet
```

`--database` varsayılan olarak `data/labels.sqlite3` yolunu kullanır. Dışa aktarım her karar kaydı için bir satır üretir; aynı sayım hakkındaki birden çok karar ayrı satırlarda yer alır. Kayıtlar karar zamanına, eşitlik durumunda karar kimliğine göre sıralanır. CSV UTF-8 kodlamalıdır. Dosya biçimi çıktı uzantısından belirlenir.

| Alan | Tür | Açıklama |
| --- | --- | --- |
| `decision_id` | tamsayı | SQLite karar kaydının kimliği. |
| `count_id` | metin | Analiz sayımının kimliği. |
| `decision` | metin | `approve`, `reject` veya `correct`. |
| `reason` | metin veya boş | Reddetme etiketi kodu ya da onay/düzeltme için girilen not. |
| `decided_at` | ISO 8601 metin | Kararın UTC zaman damgası. |
| `count_created_at` | ISO 8601 metin | Sayımın kaydedildiği UTC zaman damgası. |
| `count_json` | JSON metni | Karar verilen analiz yanıtının tam anlık görüntüsü. |

Reddetme etiketi kodları `fractal_violation`, `wrong_pivot`, `structure_mismatch`, `incomplete_data` ve `other` değerleridir. Parquet dosyasındaki sütunlar aynı sırayı ve anlamı korur; `decision_id` `int64`, diğer sütunlar UTF-8 metin türündedir.
