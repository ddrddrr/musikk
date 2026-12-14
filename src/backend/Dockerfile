FROM python:3.14-slim-trixie AS python-builder

ENV UV_LINK_MODE=copy
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
# the venv links to this image's Python, which the runtime stage has at the same path
ENV UV_PYTHON_DOWNLOADS=never
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libc6-dev \
    libffi-dev \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.11.7 /uv /bin/

WORKDIR /app
COPY pyproject.toml uv.lock ./

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --group seed


FROM python:3.14-slim-trixie AS backend

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PATH="/opt/venv/bin:/opt/ffmpeg/bin:$PATH"
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Debian's FFmpeg has no libfdk_aac. Jellyfin's has it, with the fdk-aac version that leaves out HE-AAC.
# The repository setup follows https://jellyfin.org/docs/general/installation/advanced/manual/
# apt reads the key in its text form, so gnupg is not needed to convert it.
# The env files point at /opt/ffmpeg/bin, so the binaries are linked there.
ARG JELLYFIN_FFMPEG_VERSION=8.1.3-2-trixie
RUN curl -fsSL https://repo.jellyfin.org/jellyfin_team.gpg.key -o /etc/apt/keyrings/jellyfin.asc \
    && printf '%s\n' \
    'Types: deb' \
    'URIs: https://repo.jellyfin.org/debian' \
    'Suites: trixie' \
    'Components: main' \
    'Signed-By: /etc/apt/keyrings/jellyfin.asc' \
    > /etc/apt/sources.list.d/jellyfin.sources \
    && apt-get update && apt-get install -y --no-install-recommends \
    "jellyfin-ffmpeg8=${JELLYFIN_FFMPEG_VERSION}" \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/ffmpeg/bin \
    && ln -s /usr/lib/jellyfin-ffmpeg/ffmpeg /usr/lib/jellyfin-ffmpeg/ffprobe /opt/ffmpeg/bin/

COPY --from=python-builder /opt/venv /opt/venv

ARG TARGETARCH
ARG SHAKA_VERSION=v3.4.2
RUN case "$TARGETARCH" in \
    amd64) SHAKA_BINARY=packager-linux-x64 ;; \
    arm64) SHAKA_BINARY=packager-linux-arm64 ;; \
    *) echo "Shaka Packager has no Linux binary for the '$TARGETARCH'" >&2; exit 1 ;; \
    esac \
    && curl -fsSL "https://github.com/shaka-project/shaka-packager/releases/download/${SHAKA_VERSION}/${SHAKA_BINARY}" -o /opt/ffmpeg/bin/packager \
    && chmod +x /opt/ffmpeg/bin/packager \
    && ln -sf /opt/ffmpeg/bin/packager /opt/ffmpeg/bin/shaka-packager

RUN ffmpeg -version && ffprobe -version && packager --version

WORKDIR /app
COPY setup/entrypoint.sh ./
RUN chmod +x entrypoint.sh

COPY musikk ./

ENTRYPOINT ["./entrypoint.sh"]
