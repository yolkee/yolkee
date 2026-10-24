# The sandbox a Yolkee node runs commands in when it joined with --sandbox (yolkee/node.py):
#   docker build -t yolkee-sandbox:1 packaging/sandbox
# Every command gets a fresh container from this image: no network, not root, read-only except /workspace.
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-pip ca-certificates coreutils \
        findutils grep sed gawk jq file less unzip zip curl git \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 1000 --create-home --shell /bin/bash sandbox \
    && mkdir /workspace && chown sandbox /workspace
USER 1000:1000
WORKDIR /workspace
