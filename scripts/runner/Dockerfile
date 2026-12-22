# Shared runner image for all scripts: uv + a default Python + supercronic.
# Scripts are mounted read-only at /app and executed via their own shebang; the
# entrypoint is language-agnostic. Python scripts use `uv run --script` with inline
# (PEP 723) dependencies. If a script's requires-python excludes the bundled Python,
# uv downloads a matching managed Python into the per-script /cache volume.
FROM ghcr.io/astral-sh/uv:python3.15-trixie-slim

ARG SUPERCRONIC_VERSION=v0.2.52
ARG SUPERCRONIC_SHA256_AMD64=e618162b8c48b42027460defcfebf68349011c99c65e263a9965623a035be48f
ARG SUPERCRONIC_SHA256_ARM64=24b5a952bd025cb4d49f900b9c68e3d7c525e155296b08457cb9bc6514be2a1d
ARG TARGETARCH

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && case "$TARGETARCH" in \
         amd64) sha="$SUPERCRONIC_SHA256_AMD64" ;; \
         arm64) sha="$SUPERCRONIC_SHA256_ARM64" ;; \
         *) echo "unsupported arch: $TARGETARCH" >&2; exit 1 ;; \
       esac \
    && curl -fsSLo /usr/local/bin/supercronic \
         "https://github.com/aptible/supercronic/releases/download/${SUPERCRONIC_VERSION}/supercronic-linux-${TARGETARCH}" \
    && echo "${sha}  /usr/local/bin/supercronic" | sha256sum -c - \
    && chmod +x /usr/local/bin/supercronic

# Mount points. Named volumes inherit this ownership on first creation,
# so the unprivileged user can write to /cache and /state.
RUN mkdir -p /app /cache /state && chown 65534:65534 /cache /state

ENV HOME=/tmp \
    UV_CACHE_DIR=/cache/uv \
    UV_PYTHON_INSTALL_DIR=/cache/python \
    UV_NO_PROGRESS=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint.sh

USER 65534:65534
WORKDIR /state
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
