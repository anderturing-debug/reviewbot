FROM python:3.12-slim

LABEL maintainer="Ander Turing <anderturing@gmail.com>"
LABEL org.opencontainers.image.source="https://github.com/anderturing-debug/reviewbot"

WORKDIR /app

# Install git (needed for diff analysis)
RUN apt-get update && apt-get install -y --no-install-recommends git && \
    rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md LICENSE ./
COPY reviewbot/ reviewbot/

RUN pip install --no-cache-dir .

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
