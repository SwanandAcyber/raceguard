FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt

COPY . .

# Train synthetic ML / RUL / LSTM / Isolation Forest artifacts if missing
RUN if [ ! -f artifacts/model_report.json ]; then python -m app.ml.train_all; fi

EXPOSE 5000

CMD ["python", "run.py"]
