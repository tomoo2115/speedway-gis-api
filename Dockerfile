# Obraz bazowy Python 3.11 w wersji slim
FROM python:3.11-slim

# Konfiguracja środowiska Python
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive

# Instalacja podstawowych narzędzi systemowych oraz bibliotek C dla modułów GIS (GDAL/GEOS)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libsqlite3-mod-spatialite \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Ustawienie katalogu roboczego
WORKDIR /app

# Kopiowanie listy zależności i ich instalacja
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Kopiowanie kodu aplikacji, skryptów, danych oraz testów
COPY src/ /app/src/
COPY scripts/ /app/scripts/
COPY data/ /app/data/
COPY tests/ /app/tests/

# Otwarcie portu 8000
EXPOSE 8000

# Start serwera Uvicorn (bez uruchamiania import_data.py w fazie build)
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
