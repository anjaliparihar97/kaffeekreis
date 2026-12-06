FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

ENV KAFFEEKREIS_DB=/app/data/kaffeekreis.db
EXPOSE 8000

# Load example data on first start, then run the web server.
CMD ["sh", "-c", "python -m app.seed --if-empty && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
