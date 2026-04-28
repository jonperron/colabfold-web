import os
import re
from pathlib import Path

from celery import Celery
from celery.utils.log import get_task_logger

from .email import send_email

REDIS_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
RESULTS_DIR = Path(os.environ.get("RESULTS_DIR", "/results"))

celery_app = Celery("colabfold", broker=REDIS_URL, backend=REDIS_URL)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    result_expires=604800,  # 7 days
)

logger = get_task_logger(__name__)

# colabfold.batch imports JAX at module level. JAX_PLATFORMS=cpu must be set
# in the Docker environment before the worker process starts. With concurrency=1,
# JAX and AlphaFold weights stay loaded in RAM across jobs (faster after first run).
from colabfold.batch import run  # noqa: E402
from colabfold.input import get_queries  # noqa: E402


@celery_app.task(bind=True, name="run_prediction", queue="colabfold")
def run_prediction(
    self,
    job_id: str,
    sequence: str,
    jobname: str,
    email: str,
    msa_mode: str = "mmseqs2_uniref_env",
    model_type: str = "auto",
    num_recycles: int = 3,
    num_models: int = 5,
    num_relax: int = 0,
    use_templates: bool = False,
):
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", jobname)[:50]
    result_dir = RESULTS_DIR / job_id
    result_dir.mkdir(parents=True, exist_ok=True)

    fasta_path = result_dir / f"{job_id}.fasta"
    fasta_path.write_text(f">{safe_name}\n{sequence}\n")

    self.update_state(state="STARTED", meta={"progress": "Running AlphaFold2…"})
    logger.info("Starting prediction for job %s (%s)", job_id, safe_name)

    try:
        queries, is_complex = get_queries(fasta_path)
        run(
            queries=queries,
            result_dir=result_dir,
            num_models=num_models,
            is_complex=is_complex,
            num_recycles=num_recycles,
            model_type=model_type,
            msa_mode=msa_mode,
            use_templates=use_templates,
            num_relax=num_relax,
            zip_results=True,
        )
    except Exception as exc:
        logger.error("Job %s failed: %s", job_id, exc)
        send_email(
            to=email,
            subject=f"ColabFold job failed — {safe_name}",
            body=(
                f"Your AlphaFold2 job '{safe_name}' (ID: {job_id}) failed.\n\n"
                f"Error:\n{exc}"
            ),
        )
        raise

    logger.info("Job %s complete", job_id)
    send_email(
        to=email,
        subject=f"ColabFold job complete — {safe_name}",
        body=(
            f"Your AlphaFold2 prediction for '{safe_name}' is ready.\n\n"
            f"Results are available in the FTP folder: results/{job_id}/\n\n"
            f"Files include PDB structures, confidence plots (pLDDT, PAE), "
            f"and a ZIP archive of all results."
        ),
    )
    return {"job_id": job_id, "ftp_path": f"results/{job_id}/"}
