FROM debian:trixie-slim

# ── Environment ──────────────────────────────────────────────────────────────
ENV MPLBACKEND=Agg
ENV MPLCONFIGDIR=/cache
ENV XDG_CACHE_HOME=/cache
ENV PYTHONUNBUFFERED=1
# Force CPU-only JAX — must be set before the Python process imports colabfold.batch
ENV JAX_PLATFORMS=cpu
ENV CUDA_VISIBLE_DEVICES=
ENV XLA_PYTHON_CLIENT_MEM_FRACTION=4.0
ENV CONDA_VERSION=25.9.1-0
ENV FLASK_APP=app

VOLUME /cache

# ── System deps ───────────────────────────────────────────────────────────────
RUN apt-get update && \
    apt-get install -y --no-install-suggests wget git && \
    rm -rf /var/lib/apt/lists/*

# ── Conda + bioinformatics tools ─────────────────────────────────────────────
# kalign2  — multiple sequence alignment (required by colabfold)
# hhsuite  — HHblits/HHsearch for template search (required when use_templates=True)
# mmseqs2  — local MSA search (optional; remote API is used by default)
SHELL ["/bin/bash", "--login", "-x", "-c"]
RUN wget -qnc \
        https://github.com/conda-forge/miniforge/releases/download/${CONDA_VERSION}/Miniforge3-${CONDA_VERSION}-Linux-x86_64.sh && \
    bash Miniforge3-${CONDA_VERSION}-Linux-x86_64.sh -bfp /usr/local && \
    conda config --set auto_update_conda false && \
    rm -f Miniforge3-${CONDA_VERSION}-Linux-x86_64.sh && \
    conda install -y -c conda-forge -c bioconda \
        kalign2=2.04 \
        hhsuite=3.3.0 \
        mmseqs2 && \
    conda clean -afy

# ── Python packages ──────────────────────────────────────────────────────────
# 1. ColabFold with AlphaFold2 and OpenMM (CPU relaxation).
#    The [alphafold] extra pulls in tensorflow-cpu, dm-haiku, alphafold-colabfold.
#    The [openmm] extra pulls in openmm and pdbfixer.
# 2. Force-reinstall jax[cpu] last so the CPU-only variant wins over any
#    cuda variant that the alphafold extra might have pulled in as a dependency.
# 3. Web stack: Flask, Gunicorn, Celery+Redis broker, Requests (Mailgun API).
RUN pip install --no-cache-dir \
        "colabfold[alphafold,openmm]==1.6.1" \
        "flask>=3.0,<4" \
        "gunicorn>=22" \
        "celery[redis]>=5.3" \
        "redis>=5" \
        "requests>=2.31" && \
    pip install --no-cache-dir "jax[cpu]<0.8" --force-reinstall && \
    rm -rf /root/.cache/pip

# ── Application ───────────────────────────────────────────────────────────────
WORKDIR /app
COPY app ./app

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "60", "app:create_app()"]
