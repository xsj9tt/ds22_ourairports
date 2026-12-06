FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ src/
COPY tests/ tests/
COPY expected/ expected/
COPY pytest.ini .
# Only the small fixed samples are baked in; the full CSVs are mounted at run time.
COPY data/airports_sample.csv data/countries_sample.csv data/

RUN mkdir -p output

CMD ["python", "-m", "etl.pipeline"]
