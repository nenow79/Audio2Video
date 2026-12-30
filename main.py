import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

from src.renderer import render
from src.titles import validate

ROOT = Path(__file__).resolve().parent


def sample(extensions):
    files = [p for p in (ROOT / "sample").glob("*") if p.suffix.lower() in extensions]
    if len(files) != 1:
        raise ValueError("Wskaż pliki przez --audio i --image. W sample/ oczekuję jednej pary.")
    return files[0]


def settings(args):
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    if args.config:
        custom = json.loads(args.config.read_text(encoding="utf-8"))
        if not isinstance(custom, dict) or custom.keys() - config.keys():
            raise ValueError("Niepoprawna konfiguracja lub nieznane klucze.")
        title = custom.pop("title", {})
        if not isinstance(title, dict) or title.keys() - config["title"].keys():
            raise ValueError("Niepoprawna konfiguracja title.")
        config["title"].update(title)
        config.update(custom)
    for key in ("resolution", "fps", "style", "color", "bars", "gain_db"):
        if getattr(args, key) is not None:
            config[key] = getattr(args, key)
    if not re.fullmatch(r"[0-9]{2,4}x[0-9]{2,4}", str(config["resolution"])):
        raise ValueError("Podaj rozdzielczość w formacie 1920x1080.")
    w, h = map(int, config["resolution"].split("x"))
    if min(w, h) < 64 or max(w, h) > 4096 or w % 2 or h % 2:
        raise ValueError("Oba wymiary muszą być parzyste i mieścić się w zakresie 64–4096.")
    for key in ("color", "background"):
        if not re.fullmatch("#[0-9a-fA-F]{6}", str(config[key])):
            raise ValueError(f"{key} wymaga koloru #RRGGBB.")
    for key, low, high in (("fps", 10, 60), ("bars", 3, 301), ("gain_db", -40, 40),
                           ("width", 0.01, 1), ("height", 0.01, 0.5), ("position", 0, 1)):
        value = config[key]
        if type(value) not in (int, float) or not low <= value <= high:
            raise ValueError(f"{key} musi być liczbą z zakresu {low}–{high}.")
    if type(config["fps"]) != int or type(config["bars"]) != int or config["bars"] % 2 == 0:
        raise ValueError("FPS musi być całkowite, a liczba słupków całkowita i nieparzysta.")
    if abs(config["position"] - 0.5) + config["height"] / 2 > 0.5:
        raise ValueError("Wizualizacja wychodzi poza kadr.")
    if config["style"] != "bars":
        raise ValueError("Dostępny styl to bars.")
    return config


def main():
    parser = argparse.ArgumentParser(description="Tworzy MP4 z podcastu i okładki.")
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--image", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--preview", type=float, metavar="SEKUNDY")
    parser.add_argument("--resolution")
    parser.add_argument("--fps", type=int)
    parser.add_argument("--style", choices=["bars"])
    parser.add_argument("--color", help="Kolor słupków #RRGGBB")
    parser.add_argument("--bars", type=int)
    parser.add_argument("--gain-db", type=float, help="Czułość animacji w dB")
    parser.add_argument("--overwrite", action="store_true", help="Zastąp istniejący film")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--title", help="Tytuł odcinka")
    group.add_argument("--title-from-filename", action="store_true", help="Użyj nazwy nagrania")
    parser.add_argument("--episode", type=int, help="Numer odcinka")
    parser.add_argument("--title-duration", type=float, help="Czas napisów w sekundach, 0 = cały film")
    parser.add_argument("--no-thumbnail", action="store_true", help="Pomiń miniaturę JPG")
    parser.add_argument("--no-progress", action="store_true", help="Pomiń pasek postępu")
    args = parser.parse_args()
    if args.preview is not None and not (math.isfinite(args.preview) and args.preview > 0):
        parser.error("Długość podglądu musi być dodatnia.")
    config = settings(args)
    audio = (args.audio or sample({".mp3", ".m4a", ".aac", ".ogg", ".wav", ".flac", ".opus"})).resolve()
    image = (args.image or sample({".png", ".jpg", ".jpeg", ".webp", ".bmp"})).resolve()
    title = config["title"]
    if args.title_from_filename:
        title["text"] = audio.stem.replace("_", " ")
    elif args.title is not None:
        title["text"] = args.title
    if args.episode is not None:
        title["episode"] = args.episode
    if args.title_duration is not None:
        title["display_duration"] = args.title_duration
    validate(title)
    title["enabled"] = title["enabled"] and bool(title["text"] or title["episode"])
    title["progress"] = title["progress"] and not args.no_progress
    suffix = "_preview.mp4" if args.preview else ".mp4"
    output = (args.output or ROOT / "output" / (audio.stem + suffix)).absolute()
    if output.suffix.lower() != ".mp4" or output.resolve() in (audio, image):
        parser.error("Wybierz osobny plik wynikowy .mp4.")
    if output.exists() and not args.overwrite:
        parser.error(f"Plik już istnieje. Użyj --overwrite lub zmień --output. {output}")
    thumbnail = None
    if title["enabled"] and title["thumbnail"] and not args.no_thumbnail:
        thumbnail = output.with_name(output.stem + "_thumbnail.jpg")
        if thumbnail.resolve() in (audio, image):
            parser.error("Miniatura nadpisałaby plik źródłowy. Zmień --output.")
        if thumbnail.exists() and not args.overwrite:
            parser.error(f"Miniatura już istnieje. Użyj --overwrite lub zmień --output. {thumbnail}")
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise RuntimeError(f"Brak {tool} w PATH. Zainstaluj FFmpeg.")
    for path, stream in ((audio, "a:0"), (image, "v:0")):
        if not path.is_file():
            raise ValueError(f"Brak pliku {path}")
        probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream,
                                "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
                               stdout=subprocess.PIPE)
        if probe.returncode or not probe.stdout.strip():
            raise ValueError(f"Brak wymaganej ścieżki {stream} w {path}")
    render(audio, image, output, config, args.preview, args.overwrite, thumbnail)
    if thumbnail:
        print(f"Zapisano {thumbnail}")
    print(f"Zapisano {output}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, KeyError) as error:
        sys.exit(f"Błąd — {error}")
    except KeyboardInterrupt:
        sys.exit("Przerwano renderowanie.")
