# Clinical Agent Reliability Lab — one-command demo image.
# Builds the package and runs the FastAPI service on port 8000.
FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
ENV PIP_PROGRESS_BAR=off PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
RUN pip install --no-cache-dir --progress-bar off .

EXPOSE 8000

CMD ["uvicorn", "clinical_lab.api:app", "--host", "0.0.0.0", "--port", "8000"]
