import time
import requests
from worker.engines.ffmpeg_engine import generate_video_from_image

API_URL = "http://127.0.0.1:8000"

def main():
    print("🟢 Worker iniciado. Esperando jobs...")

    while True:
        jobs = requests.get(f"{API_URL}/jobs").json()

        for job_id, job in jobs.items():
            if job["status"] == "queued":
                print(f"🎬 Procesando job {job_id}")

                requests.post(
                    f"{API_URL}/jobs/{job_id}/update",
                    json={"status": "processing"}
                )

                try:
                    video_path = generate_video_from_image(
                        image_path=job["image_path"],
                        output_dir="storage/outputs",
                        seconds=5
                    )

                    requests.post(
                        f"{API_URL}/jobs/{job_id}/update",
                        json={
                            "status": "done",
                            "result_video_path": video_path
                        }
                    )

                    print(f"✅ Job {job_id} terminado")

                except Exception as e:
                    requests.post(
                        f"{API_URL}/jobs/{job_id}/update",
                        json={
                            "status": "failed",
                            "error": str(e)
                        }
                    )
                    print(f"❌ Error en job {job_id}: {e}")

        time.sleep(2)

if __name__ == "__main__":
    main()
