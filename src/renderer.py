import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .visualizer import Bars, levels


def render(audio, image, output, config, preview, overwrite):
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
        "[1:v]transpose=clock[bars];"
        f"[bg][bars]overlay=(W-w)/2:{top}:shortest=1[out]"
    )
    encode = ffmpeg + [
        "-stats", "-y", "-framerate", str(fps), "-i", str(image),
        "-f", "rawvideo", "-pixel_format", "rgba", "-video_size",
        f"{strip.height}x{strip.width}", "-framerate", str(fps), "-i", "pipe:0",
        "-i", str(audio), "-filter_complex", filters, "-map", "[out]", "-map", "2:a:0",
        *limit, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart",
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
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
