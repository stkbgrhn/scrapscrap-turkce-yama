# SCRAPSCRAP Türkçe Yama

SCRAPSCRAP için 568 metni kapsayan bir topluluk çevirisi. Türkçe, oyun içindeki dil listesinde ayrı bir seçenek olarak görünür. Windows'ta Türkçe karakterler kontrol edildi ve oyun bu yamayla baştan sona tamamlandı.

## Windows'ta kurulum

1. Sürüm sayfasından `SCRAPSCRAP-Turkce-Yama-v1.0.0.zip` dosyasını indir ve bir klasöre çıkar.
2. Steam kütüphanesinde **SCRAPSCRAP → Yönet → Yerel dosyalara göz at** yolunu izle. Açılan oyun klasörünün adresini kopyala ve oyunu kapat.
3. Yama klasöründe PowerShell aç. Aşağıdaki ilk satıra kendi oyun klasörünün adresini yaz. Windows'ta Python 3 ve `py` komutu gerekli. UnityPy 1.25.4 zaten kuruluysa ikinci satırı atlayabilirsin.

```powershell
$oyun = 'D:\SteamLibrary\steamapps\common\SCRAPSCRAP'
py -3 -m pip install UnityPy==1.25.4
py -3 .\scrapscrap_tr.py install --game-dir "$oyun"
```

Oyun açılınca **Options → Language → Türkçe** seç. Kurulum sonucunda orijinal dosya, oyun klasöründe `scrapscrap_Data\.scrapscrap-tr` altına yedeklenir.

## Kaldırma

Oyunu kapat. Aynı PowerShell penceresinde çalıştır. Yeni bir pencere açtıysan önce oyun klasörünün adresini yukarıdaki ilk satırla tekrar tanımla.

```powershell
py -3 .\scrapscrap_tr.py uninstall --game-dir "$oyun"
```

## Sürüm uyumu ve sorun bildirimi

Bu sürüm, test edildiği oyun kopyasının çeviri tablosuyla eşleşen kurulumları destekler. Steam güncellemesinden sonra aşağıdaki komutla uyumu değiştirme yapmadan kontrol edebilirsin.

```powershell
py -3 .\scrapscrap_tr.py check --game-dir "$oyun"
```

Oyun güncellemesi çeviri tablosunu değiştirdiyse araç kurulumu durdurur. Daha önceki yedek de değişmiş bir dosyanın üzerine yazılmaz. Güncelleme sonrasında Steam'den oyun dosyalarının bütünlüğünü doğrulayıp `check` çalıştırabilirsin. Kontrol geçer ve yalnızca eski yedek kaydı kurulumu engellerse `.scrapscrap-tr` klasörünü arşivle ve kurulumu tekrar çalıştır.

`tr` seçeneği görünmezse yamayı kaldırıp kurulum komutuna `--mode replace-fr` ekleyerek Fransızca yuvasını deneyebilirsin. Oyun menüsünde Türkçe ya da Français etiketini ara.

Çeviri hatası, eksik karakter veya taşan yazı görürsen hangi ekranda olduğunu ve mümkünse ekran görüntüsünü paylaş.
