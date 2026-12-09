FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/* && useradd -m -u 10001 triggs
WORKDIR /app
COPY gateway.py cloud_check.py ./
COPY ui ./ui
USER triggs
ENV TRIGGS_HEADLESS=1
# Host networking on Linux only; service binds to loopback, not public interfaces.
CMD ["python", "gateway.py"]
