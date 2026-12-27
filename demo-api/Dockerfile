# Temel imaj özetle (digest) sabit; kökteki Dockerfile ile aynı imaj. Dependabot yalnızca 3.11.x yamalarını önerir.
FROM python:3.11.18-slim-trixie@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /uygulama

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
RUN useradd --create-home radde
USER radde

EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/saglik')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
