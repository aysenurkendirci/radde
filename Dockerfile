# Radde motoru (T36). Giriş noktası: radde
#
#   docker build -t radde .
#   docker run --rm radde --version
#   docker run --rm --network host -v "$PWD:/calisma" --env-file .env radde \
#     tara --hedef ornekler/hedef-demo.yaml --kurallar ornekler/kurallar/siparis.yaml --cikti raporlar/
#
# Ayrıntı ve Docker Desktop notları: docs/motor-docker.md
# Temel imaj özetle (digest) sabit: her derleme aynı, araya değiştirilmiş imaj giremez.
# Güncellemek için: docker pull python:3.11-slim && docker image inspect python:3.11-slim --format '{{index .RepoDigests 0}}'
FROM python:3.11.18-slim-trixie@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /uygulama

COPY pyproject.toml README.md ./
COPY radde ./radde
RUN pip install . && rm -rf build radde.egg-info && useradd --create-home radde

USER radde
# Kural, hedef ve rapor dosyaları bu klasöre bağlanır (-v "$PWD:/calisma").
WORKDIR /calisma
ENTRYPOINT ["radde"]
CMD ["--help"]
