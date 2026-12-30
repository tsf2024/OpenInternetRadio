# Internet Radio

Lekka, nowoczesna aplikacja desktopowa do słuchania radia internetowego na Windows, napisana w **Pythonie** i **PyQt6**. Stworzona po to, aby słuchać ulubionych stacji bez konieczności otwierania przeglądarki i obciążania pamięci RAM.

> **Pełna instrukcja użytkownika:** [wersja HTML](docs/instrukcja.html) · [wersja PDF](docs/instrukcja.pdf)

<p align="center">
  <img src="docs/images/full_dark.png" alt="Internet Radio — motyw ciemny" width="320" />
  &nbsp;&nbsp;
  <img src="docs/images/full_light.png" alt="Internet Radio — motyw jasny" width="320" />
</p>
<p align="center">
  <img src="docs/images/search_dark.png" alt="Wyszukiwarka stacji" width="360" />
  &nbsp;&nbsp;
  <img src="docs/images/compact_dark.png" alt="Tryb kompaktowy" width="280" />
</p>

## Najważniejsze funkcje

- **Niezawodne odtwarzanie bez zewnętrznych kodeków** — oparte o wbudowany w PyQt6 silnik `QtMultimedia` (FFmpeg), bez potrzeby instalowania VLC.
- **Płynny dźwięk i metadane na żywo** — jednopołączeniowy, lokalny bufor strumienia wycinający ramki ICY (`StreamTitle`) w locie: brak przycinek, brak cyklicznego odpytywania serwera i natychmiastowe wyświetlanie tytułu granego utworu (z obsługą polskich znaków oraz kopiowaniem tytułu po kliknięciu).
- **Wbudowana wyszukiwarka stacji** — przeszukiwanie otwartego katalogu [Radio Browser](https://www.radio-browser.info/) po nazwie, kraju i gatunku wraz z możliwością **odsłuchu na żywo przed dodaniem** na listę.
- **Własne stacje w JSON** — dodawanie, edycja, usuwanie, zmiana kolejności metodą *drag & drop*, wsparcie dla playlist `.pls` / `.m3u` oraz strumieni HLS (`.m3u8`), a także wbudowany tester adresu strumienia.
- **Minimalizacja do zasobnika (System Tray)** — zamknięcie okna (`X`) lub minimalizacja chowa aplikację przy zegarze bez przerywania muzyki. Menu prawego przycisku pozwala szybko przełączać stacje, wyciszać dźwięk i sterować odtwarzaniem.
- **Tryb kompaktowy (mini-odtwarzacz)** — z opcją przypięcia **Zawsze na wierzchu**.
- **Motyw Ciemny i Jasny** — z automatyczną synchronizacją paska tytułu w Windows 10/11 i ostrymi ikonami wektorowymi HiDPI.
- **Pojedyncza instancja** — ponowne uruchomienie aplikacji przywraca istniejące okno z zasobnika zamiast uruchamiać drugą kopię.

## Pobieranie (gotowy instalator Windows)

Nie musisz instalować Pythona — przejdź do zakładki **Releases** w repozytorium GitHub i pobierz:
- **`InternetRadio-Setup-x.y.z.exe`** — klasyczny instalator Windows (menu Start, opcjonalny skrót na Pulpicie i autostart),
- **`InternetRadio-Portable-x.y.z.zip`** — wersja przenośna (rozpakuj i uruchom `InternetRadio.exe`).

## Wymagania (uruchamianie ze źródeł)

- **Python 3.10+**
- **PyQt6** (`PyQt6>=6.6.0`)

## Instalacja i uruchomienie

```powershell
# 1. Sklonuj repozytorium
git clone <adres-repozytorium>
cd Internet_Radio

# 2. Utwórz środowisko wirtualne i zainstaluj zależności
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# 3. Uruchom aplikację
.\.venv\Scripts\python.exe main.py
```

Na Windows możesz też uruchamiać aplikację bezpośrednio bez okna konsoli dwuklikiem na `run.bat` (lub `InternetRadio.pyw`).

## Skróty klawiszowe

| Skrót | Akcja |
| :--- | :--- |
| `Spacja` | Odtwarzaj / Zatrzymaj |
| `M` | Wycisz / Odcisz |
| `Ctrl + ↑` / `Ctrl + ↓` | Głośność +5% / -5% *(działa też rolka myszy nad suwakiem)* |
| `Ctrl + ←` / `Ctrl + →` | Poprzednia / Następna stacja |
| `Ctrl + F` | Wyszukiwarka stacji online |
| `Ctrl + N` | Dodaj własną stację (URL) |
| `Ctrl + M` | Przełącz tryb kompaktowy / pełny |
| `Ctrl + T` | Przełącz motyw (Ciemny / Jasny) |
| `Ctrl + Q` | Zamknij aplikację całkowicie |

## Konfiguracja

Ustawienia i lista stacji zapisywane są automatycznie w pliku `config.json`:
- przy uruchamianiu ze źródeł lub w wersji **Portable** — obok aplikacji,
- w wersji **zainstalowanej** (`Setup.exe`) — w `%APPDATA%\InternetRadio\config.json` (zachowywane przy aktualizacjach).

Wzorcowy plik konfiguracji znajduje się w `config.example.json`.

## Automatyczne budowanie wydań (GitHub Releases)

Repozytorium zawiera workflow [.github/workflows/release.yml](.github/workflows/release.yml), który na serwerze Windows (GitHub Actions) automatycznie pakuje aplikację przez **PyInstaller**, kompiluje instalator **Inno Setup**, tworzy paczkę **Portable ZIP** oraz publikuje wydanie w zakładce **Releases** wraz z instrukcją PDF i sumami SHA-256.

Aby utworzyć nowe wydanie:
```powershell
git tag v2.0.0
git push origin v2.0.0
```
Możesz też uruchomić budowanie ręcznie w GitHub: **Actions → Build & Release Windows Installer → Run workflow**.

## Struktura projektu

```text
Internet_Radio/
├── main.py                # Punkt startowy i ochrona pojedynczej instancji
├── InternetRadio.pyw      # Launcher bez okna konsoli (Windows)
├── run.bat                # Szybki skrypt uruchomieniowy
├── config.example.json    # Przykładowa konfiguracja
├── requirements.txt       # Zależności (PyQt6)
├── docs/
│   ├── instrukcja.html    # Interaktywna instrukcja użytkownika (HTML)
│   ├── instrukcja.pdf     # Instrukcja użytkownika do druku/pobrania (PDF)
│   └── images/            # Zrzuty ekranu aplikacji
├── assets/
│   └── app.ico            # Wielorozdzielcza ikona Windows
├── packaging/
│   ├── InternetRadio.spec # Konfiguracja PyInstaller
│   ├── installer.iss      # Skrypt instalatora Inno Setup 6
│   └── make_icon.py       # Generator assets/app.ico
├── .github/workflows/
│   └── release.yml        # Automatyczne budowanie i publikacja Releases
└── radio/
    ├── config.py          # Odczyt/zapis konfiguracji JSON (atomowy)
    ├── directory.py       # Klient Radio Browser API
    ├── metadata.py        # Parser metadanych ICY i playlist (.pls/.m3u)
    ├── player.py          # Silnik odtwarzania i auto-reconnect
    ├── stream_relay.py    # Jednopołączeniowy lokalny bufor strumienia ICY
    └── ui/
        ├── main_window.py     # Okno główne i tryb kompaktowy
        ├── search_dialog.py   # Okno wyszukiwarki stacji z odsłuchem
        ├── station_dialog.py  # Dialog dodawania/edycji stacji z testem URL
        ├── tray.py            # Ikona i menu zasobnika systemowego
        ├── widgets.py         # Equalizer, przewijany tytuł, suwak, wiersz stacji
        ├── icons.py           # Wektorowe ikony QPainter (HiDPI)
        ├── styles.py          # Motywy QSS (Ciemny / Jasny)
        └── win32_style.py     # Integracja paska tytułu Windows 10/11
```

## Licencja

Projekt udostępniany jest na licencji **GNU General Public License v3.0 (GPL-3.0)** — szczegóły w pliku [LICENSE](LICENSE).
