<p align="right">
  <a href="README.md">English</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a>
</p>

<p align="center">
  <img src="assets/hero.svg" alt="taptype — terminal yazma dojosu ve minimal hız testi" width="820" />
</p>

<p align="center">
  <strong>Sıfır gecikmeli terminal yazma dojosu &amp; minimal hız testi.</strong><br />
  <code>LEARN</code> ile sol/sağ el kas hafızanı geliştir veya <code>PRACTICE</code> ile saf WPM akışına dal — %100 offline, sıfır tarayıcı takılması, sıfır dış bağımlılık.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.2.1-323437?style=flat-square&labelColor=232528&color=e2b714" alt="Sürüm 1.2.1" />
  <img src="https://img.shields.io/badge/python-3.8%2B-323437?style=flat-square&labelColor=232528&color=7aa2f7" alt="Python 3.8+" />
  <img src="https://img.shields.io/badge/ba%C4%9F%C4%B1ml%C4%B1l%C4%B1k-s%C4%B1f%C4%B1r%20(stdlib)-323437?style=flat-square&labelColor=232528&color=87af87" alt="Sıfır Bağımlılık" />
  <img src="https://img.shields.io/badge/modlar-LEARN%20%C2%B7%20PRACTICE-323437?style=flat-square&labelColor=232528&color=e2b714" alt="Modlar: LEARN ve PRACTICE" />
  <img src="https://img.shields.io/badge/platform-macOS%20%C2%B7%20Linux%20%C2%B7%20Windows-323437?style=flat-square&labelColor=232528&color=45474b" alt="macOS, Linux, Windows" />
  <img src="https://img.shields.io/badge/lisans-MIT-323437?style=flat-square&labelColor=232528&color=45474b" alt="MIT Lisansı" />
</p>

<br />

<p align="center">
  <img src="assets/menu-dojo.svg" alt="taptype GTA tarzı açılış menüsü ve çerçevesiz LEARN Dojo ekranı" width="840" />
</p>
<p align="center">
  <sub>GTA tarzı açılış menüsü (<code>▶ LEARN ◀</code> / <code>PRACTICE</code>) &nbsp;·&nbsp; Kademeli tuş maskelemeli çerçevesiz split klavyeli <code>LEARN</code> dojosu</sub>
</p>

<p align="center">
  <img src="assets/heatmap.svg" alt="taptype Dojo sonuç ekranı, tuş gecikmesi, el dengesi ve klavye ısı haritası" width="840" />
</p>
<p align="center">
  <sub>Ders sonu Dojo telemetrisi: WPM, doğruluk, tuş ritmi (<code>ms ±sapma</code>), Sol/Sağ el dengesi ve tuş bazlı ısı haritası</sub>
</p>

<p align="center">
  <img src="assets/screenshots/typing.png" alt="taptype PRACTICE yazım ekranı" width="49%" />
  <img src="assets/screenshots/results.png" alt="taptype PRACTICE sonuç ve WPM grafiği" width="49%" />
</p>
<p align="center">
  <sub><code>PRACTICE</code> canlı hız testi &nbsp;·&nbsp; Sonuç özeti ve ölçekli WPM geçmiş grafiği</sub>
</p>

---

## Neden `taptype`?

- **İki tam deneyim, tek terminal** — `taptype`'ı GTA tarzı keskin açılış menüsüyle (`▶ LEARN ◀` / `PRACTICE`) aç veya CLI bayraklarıyla istediğin derse ya da hız testine anında atla.
- **Sıfır gecikmeli `LEARN` Yazma Dojosu** — İlk günden **tamamen kilitsiz** müfredat: **60 sn 4 fazlı `WARMUP`** el ısıtıcı + **12 odaklı antrenman** (`f j` → `d k` → `home row` → `sol/sağ el` → `çapraz ritim` → adaptif `full flow`).
- **Bilişsel yükü sıfırlayan sade TUI** — `PRACTICE` kalitesinde ferah tipografi (basılmamışlar soluk gri, doğrular **bembeyaz bold**, hatalar mercan kırmızısı) + **çerçevesiz ikiye bölünmüş klavye**, **kademeli tuş maskeleme** (`G`: `masked` / `full` / `blind`) ve tek satır net parmak etiketi (`left index`, `right middle`, `thumb · space`).
- **Derin motor telemetrisi & klavye ısı haritası** — Tuş başına tepki süresi (`ms`), ritim kararlılığı (`±ms`), Sol vs. Sağ el dengesi, 3 yıldızlı ustalık ve her ders sonunda renkli **klavye ısı haritası**.
- **2 seviyeli `PRACTICE` hız testi** — `english` (`standard` 200 kelime, `5k` 5.186 kelime) ve `code` (`all` 15 dil karması veya herhangi bir programlama dili) arasında anında geçiş.
- **NK Cream mekanik switch sesi** — RAM'de mikslenen gerçek MIT lisanslı kayıtlar (`assets/sounds/`) ile gecikmesiz akustik geri bildirim.
- **Sıfır dış bağımlılık** — macOS ve Linux'ta saf Python 3.8+ standart kütüphanesi (Windows'ta `windows-curses` otomatik kurulur); `50×16` kadar dar terminallerde bile taşmadan çalışır.

---

## `LEARN` — Yazma Dojosu

Hiçbir aşama kilitli değildir: uzun süre yazmadıysan `00 · warmup` ile 60 saniyede ellerini ısıt, sıfırdan öğreniyorsan `01` → `12` sırasıyla ilerle ya da zayıf hissettiğin ele/sıraya direkt atla.

### Müfredat (`00` Warmup + `01–12` Odaklı Antrenmanlar)

| Aşama | Kısayol | Odak | Açıklama | CLI Örneği |
|---|---|---|---|---|
| `00 · warmup` | `warmup` | 4 fazlı otomatik | 60 sn kademeli el ısıtıcı (`f j d k` → home row → uzanışlar → full flow) | `--learn warmup` |
| `01 · f j` | `fj` | İşaret çapası | Dokunsal çıkıntı yerleşimi ve işaret parmağı ritmi | `--learn 01` |
| `02 · d k` | `dk` | Orta parmaklar | Orta parmak çapaları ve ritim | `--learn 02` |
| `03 · s l` | `sl` | Yüzük parmaklar | Yüzük parmağı bağımsızlığı ve kontrolü | `--learn 03` |
| `04 · a ;` | `a;` | Serçe parmaklar | Serçe çapaları ve tam home row | `--learn 04` |
| `05 · g h` | `gh` | İç uzanış | İşaret parmağı iç sütun uzanışları | `--learn 05` |
| `06 · home row` | `home` | `asdfghjkl` | Sadece home row harfleriyle gerçek İngilizce kelimeler | `--learn home` |
| `07 · left hand` | `left` | Sol el | Sol el izolasyonu ve parmak güçlendirme | `--learn left` |
| `08 · right hand` | `right` | Sağ el | Sağ el izolasyonu ve parmak güçlendirme | `--learn right` |
| `09 · top row` | `top` | `qwertyuiop` | Üst sıra uzanışları ve home row bağlantıları | `--learn top` |
| `10 · bottom row` | `bottom` | `zxcvbnm` | Alt sıra uzanışları ve home row bağlantıları | `--learn bottom` |
| `11 · alternation` | `alt` | Sol ↔ Sağ | En yüksek ritim akışı için çapraz el kelimeleri | `--learn alt` |
| `12 · full flow` | `flow` | Adaptif `a–z` | Yavaş/hatalı tuşlara adaptif ağırlık veren tam klavye akışı | `--learn flow` |

### Dojo Özellikleri
- **3 Rehber Modu (`G`):** `masked` *(varsayılan — aktif olmayan tuşları soluk `·` yapar, görsel gürültüyü sıfırlar)* → `full` *(tüm harfler görünür)* → `blind` *(klavye gizli, saf kas hafızası)*.
- **3 Çalışma Modu (`T`):** `drill` *(sabit uzunluk)* → `timed` *(60 sn zamanlı)* → `endless` *(∞ kesintisiz akış; istediğin an `Enter` ile bitirip ısı haritasını gör)*.
- **Yerel İlerleme Kaydı:** En iyi doğruluk, WPM ve 3 yıldız skorları `~/.config/taptype/progress.json` dosyasında saklanır.

---

## `PRACTICE` — Hız Testi Modları

| Ana Mod | Alt Mod | Dar Etiket | Havuz | Açıklama | CLI Bayrağı |
|---|---|---|---:|---|---|
| `english` | `standard` | `eng·std` | 200 | En sık kullanılan İngilizce kelimeler (varsayılan) | `--mode english:standard` |
| `english` | `5k` | `eng·5k` | 5.186 | Genişletilmiş İngilizce kelime havuzu | `--mode english:5k` |
| `code` | `all` | `code·all` | 581 | 15 programlama dilinden çekirdek tokenlar | `--mode code` |
| `code` | `<dil>` | `code·<id>` | 99–140 | Dile özel çekirdek + genişletilmiş havuz | `--mode code:<dil>` |

<details>
<summary><strong>15 programlama dili alt modu</strong> (küçük harf ASCII <code>a–z</code>, her biri 99–140 token)</summary>

`python`, `javascript`, `typescript`, `cpp` (`c++`), `c`, `csharp` (`c#`), `java`, `swift`, `kotlin`, `react_native` (`react-native`), `html`, `css`, `go`, `rust`, `sql`.

</details>

---

## Hızlı Kurulum & Kullanım

**Python 3.8+** ve 256 renk destekli terminal (`xterm-256color`, iTerm2, Kitty, Alacritty, Ghostty veya Windows Terminal) gerektirir.

### Paket Yöneticileri (`uv`, `pipx`, `pip`)

```bash
# uv tool (önerilen)
uv tool install taptype

# pipx
pipx install taptype

# pip
pip install taptype

# herhangi bir yerden çalıştır
taptype
```

### Homebrew (macOS)

```bash
brew install rhymezip/tap/taptype
taptype
```

### Kaynaktan Kurulum (`git clone`)

```bash
git clone https://github.com/rhymezip/TapType.git
cd TapType

python3 -m venv venv
source venv/bin/activate
pip install .
python main.py
```

### CLI Örnekleri

```bash
python main.py                     # GTA tarzı açılış menüsü (LEARN / PRACTICE)
python main.py --learn             # Doğrudan LEARN (00 · warmup) başlat
python main.py --learn 01          # Belirli bir aşamaya atla (01..12)
python main.py --learn home        # Takma adla atla (warmup, fj, home, left, alt, flow)
python main.py --mode english:5k   # Menüyü atla → 5.186 kelimelik İngilizce testi
python main.py --mode code:python  # Menüyü atla → Python kod hız testi
python main.py --help              # Tüm seçenekleri ve kısayolları göster
```

---

## Güncelleme, Kaldırma & Temizlik

### Güncelleme veya Kaldırma

| Yöntem | Güncelleme | Kaldırma |
|---|---|---|
| `uv tool` | `uv tool upgrade taptype` | `uv tool uninstall taptype` |
| `pipx` | `pipx upgrade taptype` | `pipx uninstall taptype` |
| `pip` | `pip install --upgrade taptype` | `pip uninstall taptype` |
| Homebrew | `brew upgrade taptype` | `brew uninstall taptype && brew untap rhymezip/tap` |
| Kaynaktan | `git pull && make venv` | `make uninstall` *(venv + önbellek)* veya `make purge` *(+ `~/.config/taptype`)* |

### Önbellek ve Kullanıcı Verilerini Temizleme (`taptype clean`)

Kaldırmadan **önce** önbelleği veya kullanıcı verilerini temizlemek için `taptype clean` komutunu kullanabilirsin:

```bash
taptype clean              # Çalışma zamanı ses önbelleğini ve geçici WAV dosyalarını (~/.cache/taptype) siler; ilerleme ve özel paketlere dokunmaz
taptype clean --progress   # Dojo ilerleme kaydını da sıfırlar (~/.config/taptype/progress.json)
taptype clean --all        # Önbelleği ve tüm ~/.config/taptype klasörünü (ilerleme + özel paketler) siler
taptype clean --dry-run    # Hiçbir şey silmeden kaldırılacak dosyaları önizler
```

`taptype` zaten kaldırıldıysa kalan verileri tek satırda temizleyebilirsin:

```bash
rm -rf ~/.config/taptype ~/.cache/taptype
```

---

## Kontroller

### Ana Menü
| Tuş | İşlev |
|---|---|
| <kbd>←</kbd> / <kbd>→</kbd> / <kbd>↑</kbd> / <kbd>↓</kbd> / <kbd>Tab</kbd> | `LEARN` ve `PRACTICE` arasında geç |
| <kbd>Enter</kbd> / <kbd>Space</kbd> | Seçili modu başlat |
| <kbd>M</kbd> | NK Cream sesini aç / kapat |
| <kbd>Q</kbd> / <kbd>Esc</kbd> / <kbd>Ctrl</kbd>+<kbd>C</kbd> | Çık |

### `LEARN` (Dojo)
| Tuş | İşlev |
|---|---|
| `a`–`z`, `;`, <kbd>Space</kbd> | İlk vuruşta başla ve yaz |
| <kbd>←</kbd> / <kbd>→</kbd> | `00 · warmup` ve `01–12` aşamaları arasında gez |
| <kbd>G</kbd> | Klavye rehberini değiştir (`masked` → `full` → `blind`) |
| <kbd>T</kbd> | Çalışma modunu değiştir (`drill` → `timed` → `endless`) |
| <kbd>Tab</kbd> | Mevcut dersi yeniden başlat (<kbd>Enter</kbd> / <kbd>R</kbd> sonuç ekranında tekrarlar) |
| <kbd>Enter</kbd> | Dersi başlat / `endless` oturumunu bitirip ısı haritasını gör |
| <kbd>M</kbd> | Sesi aç / kapat |
| <kbd>Esc</kbd> | Ana menüye dön |
| <kbd>Q</kbd> / <kbd>Ctrl</kbd>+<kbd>C</kbd> | Çık |

### `PRACTICE` (Hız Testi)
| Tuş | İşlev |
|---|---|
| `a`–`z` | İlk tuşta zamanlayıcıyı başlat ve yaz |
| <kbd>Space</kbd> | Kelimeyi onayla ve geç |
| <kbd>Backspace</kbd> / <kbd>Ctrl</kbd>+<kbd>W</kbd> | Karakter sil / aktif kelimeyi temizle |
| <kbd>1</kbd> / <kbd>2</kbd> | Süre seç (`30s` / `50s`) |
| <kbd>C</kbd> / <kbd>Shift</kbd>+<kbd>Tab</kbd> | Ana mod değiştir (`english` ↔ `code`) |
| <kbd>←</kbd> / <kbd>→</kbd> / <kbd>S</kbd> | Alt mod değiştir |
| <kbd>Tab</kbd> / <kbd>Esc</kbd> / <kbd>M</kbd> / <kbd>Q</kbd> | Yeniden başlat / Ana menü / Ses / Çık |

---

## Özel Paketler ve Paket Oluşturucu

`PRACTICE` kelime/kod havuzları, sıralı metin pasajları ve `LEARN` (Dojo) müfredatları JSON paketleri halinde tutulur. `~/.config/taptype/packs/` klasörüne (`TAPTYPE_PACKS_DIR` ile değiştirilebilir) eklenen kullanıcı paketleri otomatik olarak keşfedilir ve mevcut paketleri genişletebilir veya ezebilir.

```bash
# Bir .txt dosyasından sıralı Türkçe/Unicode metin paketi oluştur
python main.py pack create metin.txt --id benim_metnim --mode custom --flow sequential --charset unicode_alpha

# Oluşturulan özel paketi doğrudan başlat
python main.py --mode custom:benim_metnim

# Başlangıç şablonu üret (practice veya dojo), doğrula ve paketleri listele
python main.py pack init --kind dojo --id benim_dojom
python main.py pack validate ~/.config/taptype/packs/dojo/benim_dojom.json
python main.py pack list

# Özel Dojo müfredat paketini başlat
python main.py --learn-pack benim_dojom
```

---

## Geliştirme & Lisans

```bash
make dev        # pytest, ruff, mypy ile geliştirme kurulumu
make check      # derleme kontrolü + tüm testler
make lint       # ruff
make typecheck  # mypy
```

- **Kod** — [MIT Lisansı](LICENSE)
- **Sesler** — [`assets/sounds/`](assets/sounds/LICENSE) (NK Cream, MIT Lisansı)
