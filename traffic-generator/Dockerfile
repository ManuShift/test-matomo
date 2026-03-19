FROM python:3.12-slim

WORKDIR /app

# Dependencies zuerst installieren (besseres Layer-Caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Log-Verzeichnis anlegen
RUN mkdir -p /app/logs

# Das Skript kommt per Bind-Mount rein (/app),
# sodass du es lokal bearbeiten kannst ohne neu zu bauen.

CMD ["python", "generate_traffic.py"]
