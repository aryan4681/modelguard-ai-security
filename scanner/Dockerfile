FROM python:3.12-slim

WORKDIR /app

# Install deps first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY detector.py telemetry.py worker.py ./

# Run as non-root
RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 9100
CMD ["python", "-u", "worker.py"]
