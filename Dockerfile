FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

RUN addgroup --system robocare && adduser --system --ingroup robocare robocare
COPY pyproject.toml ./
RUN python -c "import subprocess,sys,tomllib; p=tomllib.load(open('pyproject.toml','rb')); subprocess.check_call([sys.executable,'-m','pip','install','--upgrade','pip','setuptools>=75','wheel',*p['project']['dependencies']])"

COPY README.md ./
COPY backend ./backend
COPY data ./data
COPY evaluation ./evaluation
COPY alembic.ini ./
RUN pip install --no-deps --no-build-isolation .

RUN mkdir -p /app/storage/uploads && chown -R robocare:robocare /app
USER robocare
ENV PYTHONPATH=/app/backend
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
