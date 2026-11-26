# Development container for the report (LaTeX), the simulator (Python with uv) and the
# aligned-rank ANOVA fallback (R with ARTool).
FROM mcr.microsoft.com/devcontainers/base:ubuntu-24.04 AS base

ARG UV_VERSION=0.11.32

# LaTeX, R with the ARTool dependencies from the Ubuntu archive, FFmpeg for simulator videos,
# and a system Python used only to install uv. uv provides Python 3.11 for the simulator.
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        latexmk \
        texlive-latex-extra \
        texlive-fonts-extra \
        texlive-luatex \
        texlive-science \
        texlive-bibtex-extra \
        r-base-core \
        r-cran-car \
        r-cran-dplyr \
        r-cran-emmeans \
        r-cran-formula \
        r-cran-lme4 \
        r-cran-magrittr \
        r-cran-plyr \
        r-cran-purrr \
        r-cran-rlang \
        r-cran-tibble \
        r-cran-tidyr \
        ffmpeg \
        python3 \
        python3-pip \
    && python3 -m pip install --no-cache-dir --break-system-packages "uv==${UV_VERSION}" \
    && rm -rf /var/lib/apt/lists/*

FROM base

# ARTool from CRAN; dependencies already installed from the Ubuntu archive are reused.
RUN Rscript -e 'install.packages("ARTool", repos = "https://cloud.r-project.org")' \
    && Rscript -e 'library(ARTool)'

USER vscode
WORKDIR /workspaces
