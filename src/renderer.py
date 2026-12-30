import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .titles import prepare
from .visualizer import Bars, levels


def extras(audio, image, size, config, preview, folder, thumbnail):
    options = config["title"]
    if not options["enabled"]:
        return [], ""
    overlay = folder / "title.png"
    x, y = prepare(image, size, config, overlay, thumbnail)
    fps = config["fps"]
    duration = options["display_duration"]
    fade = min(options["fade"], duration / 2) if duration else options["fade"]
    filters = "[3:v]format=rgba"
    if fade or duration:
        filters += ",loop=loop=-1:size=1:start=0"
        if fade:
            filters += f",fade=t=in:d={fade}:alpha=1"
            if duration:
                filters += f",fade=t=out:st={duration-fade}:d={fade}:alpha=1"
        filters += f",trim=duration={(duration or fade) + 2 / fps}"
    filters += f"[text];[bg][text]overlay={x}:{y}"
    if duration:
        filters += f":enable='lt(t,{duration})'"
    if options["progress"]:
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", str(audio)], capture_output=True, text=True)
        try:
            total = float(probe.stdout)
        except ValueError:
            total = 0
        if total > 0:
            total = min(total, preview) if preview else total
            width, height = size
            thickness = max(2, 2 * round(height / 720))
            filters += (f"[titled];color=c={config['color']}:s={width}x{thickness}:r={fps}[line];"
                        f"[titled][line]overlay=x='-W+W*t/{total}':y=H-h")
    return ["-framerate", str(fps), "-i", str(overlay)], filters + "[decorated];"


def render(audio, image, output, config, preview, overwrite, thumbnail=None):
    width, height = map(int, config["resolution"].split("x"))
    fps = config["fps"]
    strip = Bars(width, height, config)
    limit = ["-t", str(preview)] if preview else []
    ffmpeg = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"]
    decode = ffmpeg + ["-i", str(audio), *limit, "-map", "0:a:0", "-ac", "1",
                       "-ar", str(480 * fps), "-f", "s16le", "pipe:1"]
    top = round(height * config["position"] - strip.height / 2)
    filters = (
        f"[0:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color={config['background']},"
        "setsar=1,format=yuv420p,loop=loop=-1:size=1:start=0[bg];"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        folder = Path(temp)
        jpg = folder / "thumbnail.jpg" if thumbnail else None
        inputs, decorations = extras(audio, image, (width, height), config, preview, folder, jpg)
        background = "decorated" if decorations else "bg"
        filters += decorations + (
            "[1:v]transpose=clock[bars];"
            f"[{background}][bars]overlay=(W-w)/2:{top}:shortest=1[out]"
        )
        encode = ffmpeg + [
            "-stats", "-y", "-framerate", str(fps), "-i", str(image),
            "-f", "rawvideo", "-pixel_format", "rgba", "-video_size",
            f"{strip.height}x{strip.width}", "-framerate", str(fps), "-i", "pipe:0",
            "-i", str(audio), *inputs, "-filter_complex", filters, "-map", "[out]", "-map", "2:a:0",
            *limit, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart",
        ]
        result = Path(temp) / "render.mp4"
        with subprocess.Popen(decode, stdout=subprocess.PIPE) as reader:
            try:
                with subprocess.Popen(encode + [str(result)], stdin=subprocess.PIPE) as writer:
                    try:
                        for frame in strip.frames(levels(reader.stdout, fps, config["gain_db"])):
                            writer.stdin.write(frame)
                        writer.stdin.close()
                        if reader.wait() or writer.wait():
                            raise RuntimeError("FFmpeg nie ukończył renderowania.")
                    finally:
                        if writer.poll() is None:
                            writer.kill()
            finally:
                if reader.poll() is None:
                    reader.kill()
        publish(result, output, overwrite)
        if thumbnail:
            publish(jpg, thumbnail, overwrite)


def publish(result, output, overwrite):
    if overwrite:
        os.replace(result, output)
    else:
        try:
            os.link(result, output)
        except FileExistsError:
            raise
        except OSError:
            # Removable drives such as exFAT may lack hard links.
            with output.open("xb") as target, result.open("rb") as source:
                shutil.copyfileobj(source, target)
