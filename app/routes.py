import uuid

from flask import Blueprint, current_app, jsonify, redirect, render_template, request, url_for

from .tasks import celery_app, run_prediction
from .validation import sanitise_jobname, validate_sequence

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    return render_template("index.html")


@bp.route("/submit", methods=["POST"])
def submit():
    sequence = request.form.get("sequence", "").strip()
    jobname = request.form.get("jobname", "").strip()
    email = request.form.get("email", "").strip()

    errors = {}

    seq_error = validate_sequence(sequence)
    if seq_error:
        errors["sequence"] = seq_error

    if not jobname:
        errors["jobname"] = "Job name is required."

    if not email or "@" not in email:
        errors["email"] = "A valid email address is required."

    if errors:
        return render_template("index.html", errors=errors, form=request.form), 422

    job_id = str(uuid.uuid4())

    # Strip FASTA headers before storing the clean sequence
    clean_seq = "".join(
        line for line in sequence.splitlines() if not line.startswith(">")
    ).replace(" ", "")

    run_prediction.apply_async(
        kwargs=dict(
            job_id=job_id,
            sequence=clean_seq,
            jobname=sanitise_jobname(jobname),
            email=email,
            msa_mode=request.form.get("msa_mode", "mmseqs2_uniref_env"),
            model_type=request.form.get("model_type", "auto"),
            num_recycles=int(request.form.get("num_recycles", 3)),
            num_models=int(request.form.get("num_models", 5)),
            num_relax=int(request.form.get("num_relax", 0)),
            use_templates=request.form.get("use_templates") == "on",
        ),
        task_id=job_id,
        queue="colabfold",
    )

    return redirect(url_for("main.job_status", job_id=job_id))


@bp.route("/job/<job_id>")
def job_status(job_id):
    return render_template("job.html", job_id=job_id)


@bp.route("/api/job/<job_id>")
def api_job_status(job_id):
    result = celery_app.AsyncResult(job_id)
    state = result.state
    info = result.info or {}

    if state == "FAILURE":
        error = str(info) if isinstance(info, Exception) else str(info)
        payload = {"status": "failure", "error": error, "ftp_path": None}
    elif state == "SUCCESS":
        data = info if isinstance(info, dict) else {}
        payload = {"status": "success", "ftp_path": data.get("ftp_path"), "error": None}
    elif state == "STARTED":
        payload = {"status": "started", "progress": info.get("progress", ""), "error": None, "ftp_path": None}
    else:
        payload = {"status": "pending", "error": None, "ftp_path": None}

    return jsonify(payload)
