# Audio2Video

Tworzy MP4 z nagrania i statycznej okładki. Złote słupki przesuwają się w lewo.
Środkowy słupek pokazuje bieżącą głośność, po lewej widać wcześniejsze fragmenty,
a po prawej nadchodzące. Podczas ciszy słupki wygasają do kropek.

## Instalacja

Potrzebujesz Pythona 3.9 lub nowszego i FFmpeg z programem ffprobe oraz
enkoderami libx264 i AAC. Do napisów i miniatur potrzebny jest również Pillow.

Na Ubuntu lub Debianie wykonaj w terminalu

```bash
sudo apt update
sudo apt install python3 python3-pil ffmpeg
```

Na Windowsie zainstaluj Python 3 i FFmpeg, np. w PowerShellu przez WinGet

```powershell
winget install --id Python.Python.3.12 -e
winget install --id Gyan.FFmpeg -e
py -3 -m pip install -r requirements.txt
```

Otwórz nowy terminal i sprawdź polecenia `ffmpeg -version` i `ffprobe -version`.
Na Windowsie w poniższych przykładach zamień `python3` na `py -3`.

## Pierwszy film

W katalogu projektu uruchom najpierw podgląd, potem pełny eksport

```bash
python3 main.py --preview 15
python3 main.py
```

Program automatycznie wybiera jedno nagranie i jedną grafikę z katalogu
`sample/`. Zapisuje wynik w `output/` pod nazwą nagrania z rozszerzeniem
`.mp4`. Podgląd otrzymuje dopisek `_preview`. Ponowny zapis pod tę samą
nazwę wymaga `--overwrite`. Do zatrzymania renderowania służy Ctrl+C.

Dla własnych plików podaj ścieżki, np.

```bash
python3 main.py --audio "odcinek 2.mp3" --image "okładka.png" -o "output/odcinek 2.mp4"
python3 main.py --preview 10 --resolution 1280x720 --fps 25 --color "#FCE6BE" --bars 61 --gain-db 3
```

Możesz używać m.in. M4A, MP3, WAV, FLAC, OGG i statycznych JPG, PNG lub WebP.
Inne formaty obsługiwane przez lokalny FFmpeg podaj jawnie. Pierwsza ścieżka
audio trafia do filmu jako AAC 192 kb/s (docelowo), 48 kHz. Wideo korzysta
z H.264 i formatu pikseli yuv420p. Okładka zachowuje proporcje, a wolne
miejsce wypełnia kolor tła. Renderowanie używa CPU i działa lokalnie.

## Tytuł odcinka i miniatura

Jeśli używasz środowiska wirtualnego, zainstaluj Pillow przez
`python3 -m pip install -r requirements.txt`. Bez napisów Pillow jest opcjonalny.
Umieść jedną parę plików w lokalnym katalogu `sample/` albo podaj
`--audio` i `--image`. Pliki przykładowe nie są częścią repozytorium.

```bash
python3 main.py --episode 1 --title "Jak przejąć kontrolę nad życiowym autopilotem?" --preview 15 -o output/odcinek_01_preview.mp4
python3 main.py --episode 1 --title-from-filename -o output/odcinek_01.mp4
```

Drugie polecenie bierze nazwę nagrania bez rozszerzenia i zamienia podkreślenia
na spacje. Powstaną film `odcinek_01.mp4` i miniatura `odcinek_01_thumbnail.jpg`
w rozdzielczości 1920 × 1080 z większym, pogrubionym tekstem.
Na YouTube osobno ustaw tytuł publikacji i wybierz wygenerowany JPG.

Tytułu i numeru można używać niezależnie. Bez obu tych danych film zachowuje
poprzedni wygląd i program pomija miniaturę. Opcja `--overwrite` obejmuje oba pliki.

- `--title-duration 15` wygasza napisy przed końcem 15. sekundy. Domyślne 0 pozostawia je do końca filmu.
- `--no-thumbnail` wyłącza zapis JPG.
- `--no-progress` ukrywa złoty pasek u dołu filmu. Pasek mierzy czas podglądu lub pełnego odcinka i wymaga znanej długości nagrania.

Możesz zapisać ustawienia jednego odcinka w osobnym pliku JSON i wskazać go
przez `--config odcinek.json`. Wystarczy podać zmieniane pola.

```json
{
  "title": {
    "text": "Jak przejąć kontrolę nad życiowym autopilotem?",
    "episode": 1,
    "fade": 2,
    "display_duration": 0
  }
}
```

W sekcji `title` pola `position_x` i `position_y` oznaczają lewy górny róg,
a `max_width` i `max_height` wymiary pola napisów w ułamkach kadru.
Tekst zawija się i zmniejsza automatycznie. `font_size` to rozmiar wyjściowy
w pikselach przy Full HD. `font` przyjmuje nazwę dołączonej czcionki
[Lora](fonts/OFL.txt) lub ścieżkę do własnego pliku TTF.
`color` zmienia kolor tytułu, `shadow` steruje cieniem, a `fade` określa czas
przejścia w sekundach. Ustaw `thumbnail` lub `progress` na `false`, aby
wyłączyć odpowiedni dodatek. `enabled: false` wyłącza całą sekcję.

## Wygląd

Domyślne wartości są w `config.json`. Opcja `--config moj.json` pozwala
nadpisać wybrane pola. Parametry z wiersza poleceń mają najwyższy priorytet.
Przykład pliku dla mniejszej wizualizacji bliżej górnej krawędzi

```json
{
  "position": 0.12,
  "width": 0.45,
  "height": 0.10,
  "color": "#FFFFFF"
}
```

| Pole | Znaczenie |
|---|---|
| resolution | Rozdzielczość, domyślnie 1920x1080. Oba wymiary parzyste. |
| fps | Klatki na sekundę, 10–60, domyślnie 30. |
| style | Obecnie dostępny jest styl bars. |
| bars | Nieparzysta liczba słupków od 3 do 301. Każdy wymaga min. 3 pikseli szerokości. |
| color, background | Kolor słupków i tła za okładką w formacie #RRGGBB. |
| width, height | Ułamek szerokości i wysokości kadru zajęty przez animację. |
| position | Wysokość środka animacji liczona od góry, 0.5 oznacza środek kadru. |
| gain_db | Czułość wizualizacji od −40 do 40 dB. Zwiększ przy cichym nagraniu. Głośność filmu pozostaje bez zmian. |

## Testy

```bash
python3 -m unittest discover -s tests -v
```
