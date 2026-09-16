FROM mcr.microsoft.com/devcontainers/base:bookworm

# TeX Live from Debian repos — all of these have native arm64 builds,
# so this image builds and runs natively on Apple Silicon.
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        texlive-latex-recommended \
        texlive-latex-extra \
        texlive-fonts-recommended \
        texlive-xetex \
        texlive-luatex \
        texlive-lang-european \
        latexmk \
        biber \
        ghostscript \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*
