FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install .
# SQLite lives on the container filesystem: run ONE task, state is lost on redeploy (see README limits)
ENV NOC_DB_PATH=/tmp/noc.db
EXPOSE 8000
CMD ["uvicorn", "noc.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
