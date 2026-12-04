# Video → MP3 → Metin

Çevrim dışı çalışan masaüstü uygulaması (Python + Tkinter). İki sekme:
1. **Video → MP3**: her biçimdeki videoyu MP3'e çevirir (gömülü ffmpeg).
2. **MP3 → Metin**: konuşmayı yazıya döker (faster-whisper, yerel model).

## Yapı
- `core.py` / `gui.py` (ConverterTab)        – video → mp3
- `transcribe.py` / `gui_transcribe.py`      – mp3 → metin
- `gui.py` içindeki `App`                    – yalnızca sekmeleri barındıran ana pencere
- `download_models.py`                       – Whisper modelini bir kez indirir

## Otomatik kurulum (açılışta)
`python main.py` her açılışta şunları kontrol eder; eksik yoksa hiçbir şey yapmaz:
1. **Kütüphaneler** (`imageio-ffmpeg`, `faster-whisper`): gerçekten içe aktarılabiliyor mu? Değilse
   küçük bir "İlk kurulum" penceresiyle pip kurar (önce normal, olmazsa kullanıcı klasörüne `--target`).
2. **Whisper modeli**: hiç model yoksa `download_models.py` içindeki `download()` ile bir kez indirir
   (MP3 → Metin sekmesinde ilerleme görünür). Başarısız olursa **Yenile** ile tekrar denenir.
Paketlenmiş (.exe/.app) sürümde kütüphaneler gömülüdür; yalnızca (gömülü değilse) model indirilir.

## Geliştirme
    pip install -r requirements.txt
    python download_models.py small      # isteğe bağlı: modeli önceden indirir (yoksa açılışta iner)
    python main.py

## Paketleme (çapraz derleme yok: .exe Windows'ta, .dmg macOS'ta)
- Windows: `build_windows.bat` -> `dist\VideoToMP3\VideoToMP3.exe` (klasörün tamamı dağıtılır)
- macOS:   `./build_macos.sh`   -> `dist/VideoToMP3.dmg`
- İkisi birden: GitHub Actions > build > Run workflow
`models/` klasörü varsa pakete gömülür. Yoksa uygulama, .exe / .app'in yanındaki `models/` klasörüne de bakar.

## Notlar
- Türkçe için en az `small` modeli önerilir (~480 MB); `base` ve altı belirgin hata yapar.
- CPU'da `small` kabaca gerçek zamandan hızlı–eşit çalışır; uzun kayıtlar dakikalar sürebilir.
- macOS: imzasız uygulama ilk açılışta uyarı verir (sağ tık > Aç). Apple Silicon'da derlenen .app yalnızca arm64'te çalışır.
- ffmpeg ikilisi GPL derlemesidir; dağıtırken lisansı göz önünde bulundurun.

## Kurulum dosyaları (Setup.exe / .dmg)
Konsol (cmd) penceresi açılmaz: paketleme `--windowed` ile yapılır, ffmpeg ve pip alt süreçleri `CREATE_NO_WINDOW` ile başlar.

**En kolay yol – GitHub Actions (kendi bilgisayarınızda Windows/Mac gerekmez):**
1. Bu klasörü bir GitHub deposuna yükleyin.
2. Actions → *build* → **Run workflow**. (~20–40 dk; model indirilip pakete gömülür.)
3. Bitince sayfanın altındaki *Artifacts* bölümünden indirin:
   - `VideoToMP3-Windows-Setup` → **VideoToMP3-Setup.exe** (kurulum sihirbazı, Başlat menüsü kısayolu, kaldırıcı)
   - `VideoToMP3-macOS-apple-silicon` → M1/M2/M3/M4 Mac'ler için **.dmg**
   - `VideoToMP3-macOS-intel` → Intel Mac'ler için **.dmg**

**Yerelde:** Windows'ta `make_windows_installer.bat` (Python + Inno Setup 6 gerekir), Mac'te `./build_macos.sh`.
Her makine yalnızca kendi platformunun dosyasını üretebilir; Mac'te derlenen .dmg yalnızca derlendiği mimaride (Intel/Apple Silicon) çalışır.

**İlk açılış uyarıları (imzasız uygulama):** Windows SmartScreen → "Daha fazla bilgi" → "Yine de çalıştır".
macOS → Sistem Ayarları → Gizlilik ve Güvenlik → "Yine de Aç" (eski sürümlerde sağ tık → Aç).
