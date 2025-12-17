import subprocess
import os
import uuid

def generate_video_from_image(image_path: str, output_dir: str, seconds: int = 5, fps: int = 25):
    """
    Genera un video simple a partir de una imagen usando FFmpeg
    (zoom suave, sin deformar)
    """

    os.makedirs(output_dir, exist_ok=True)

    output_path = os.path.join(
        output_dir,
        f"{uuid.uuid4()}.mp4"
    )

    frames = seconds * fps

    cmd = [
        "ffmpeg",
        "-y",
        "-loop", "1",
        "-i", image_path,
        "-vf", f"scale=iw:ih,zoompan=z='min(zoom+0.0005,1.05)':d={frames}",
        "-t", str(seconds),
        "-r", str(fps),
        "-pix_fmt", "yuv420p",
        output_path
    ]

    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return output_path
