FROM colabfold:latest

# Switch to CPU-only JAX (base image installs jax[cuda])
RUN pip install --no-cache-dir "jax[cpu]<0.8" --force-reinstall

COPY requirements.txt /tmp/requirements-web.txt
RUN pip install --no-cache-dir -r /tmp/requirements-web.txt

WORKDIR /app
COPY app ./app

ENV FLASK_APP=app
ENV PYTHONUNBUFFERED=1

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "60", "app:create_app()"]
