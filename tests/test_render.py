import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src.visualizer import Bars, levels

ROOT = Path(__file__).resolve().parents[1]


class VisualizationTests(unittest.TestCase):
    def test_silence_attack_release(self):
        silence = bytes(960)
        sound = b"\x00\x40" * 480
        quiet, loud, fading = levels(io.BytesIO(silence + sound + silence), 30, 0)
        self.assertEqual(quiet, 0)
        self.assertGreater(loud, fading)
        self.assertGreater(fading, 0)

    def test_peak_at_center_and_no_extra_frames(self):
        config = json.loads((ROOT / "config.json").read_text())
        bars = Bars(640, 360, config)
        frames = list(bars.frames([0, 1, 0]))
        self.assertEqual(len(frames), 3)
        size = bars.pitch * bars.height * 4
        start = (bars.count // 2) * size
        self.assertEqual(frames[1][start:start+size], bars.tile(bars.height // 2))
        self.assertEqual(list(bars.frames([])), [])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Brak FFmpeg")
class RenderTests(unittest.TestCase):
    def test_mp4(self):
        with tempfile.TemporaryDirectory() as folder:
            audio = Path(folder) / "głos.wav"
            image = Path(folder) / "tło.png"
            output = Path(folder) / "film.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "sine=duration=1.2", str(audio), "-f", "lavfi", "-i",
                            "color=navy:s=128x128", "-frames:v", "1", str(image)],
                           check=True, timeout=15)
            cmd = [sys.executable, str(ROOT / "main.py"), "--audio", str(audio),
                   "--image", str(image), "--resolution", "640x360", "-o", str(output)]
            for args, duration in [([], 1.2), (["--overwrite", "--preview", "0.5"], 0.5)]:
                subprocess.run(cmd + args, check=True, timeout=20, capture_output=True)
                info = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                                "-of", "json", str(output)])
                video, sound = json.loads(info)["streams"]
                self.assertEqual((video["codec_name"], sound["codec_name"]), ("h264", "aac"))
                self.assertEqual(int(video["nb_frames"]), round(30 * duration))
                self.assertAlmostEqual(float(sound["duration"]), duration, delta=0.03)
                self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)

    def test_title_and_thumbnail(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            audio = root / "Zażółć_gęślą_jaźń.wav"
            image = root / "tło.png"
            output = root / "film.mp4"
            thumbnail = root / "film_thumbnail.jpg"
            Image.new("RGB", (640, 360), "black").save(image)
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "anullsrc=d=2", str(audio)], check=True)
            custom = root / "custom.json"
            custom.write_text('{"title":{"fade":0.2}}')
            cmd = [sys.executable, str(ROOT / "main.py"), "--audio", str(audio),
                   "--image", str(image), "--resolution", "640x360", "-o", str(output),
                   "--title-from-filename", "--episode", "1", "--title-duration", "1",
                   "--config", str(custom)]
            subprocess.run(cmd, check=True, timeout=20, capture_output=True)
            with Image.open(thumbnail) as jpg:
                self.assertEqual(jpg.size, (1920, 1080))
                self.assertGreater(jpg.crop((150, 140, 1050, 350)).getextrema()[0][1], 180)

            def brightness(time):
                pixels = subprocess.check_output([
                    "ffmpeg", "-v", "error", "-ss", str(time), "-i", str(output),
                    "-frames:v", "1", "-vf", "crop=320:80:50:40", "-pix_fmt", "gray",
                    "-f", "rawvideo", "-"])
                return max(pixels)

            self.assertLess(brightness(0), 30)
            self.assertGreater(brightness(0.5), 170)
            self.assertLess(brightness(1.5), 30)
            output.unlink()
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertFalse(output.exists())
            thumbnail.unlink()
            subprocess.run(cmd + ["--no-thumbnail", "--no-progress"], check=True,
                           timeout=20, capture_output=True)
            self.assertFalse(thumbnail.exists())
