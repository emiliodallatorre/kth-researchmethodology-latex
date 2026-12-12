# Development container for the report (LaTeX), the simulator (Python with uv) and the
# aligned-rank ANOVA fallback (R with ARTool).
FROM ghcr.io/astral-sh/uv:0.11.32 AS uv

FROM mcr.microsoft.com/devcontainers/base:ubuntu-24.04 AS base

# LaTeX (with latexindent from texlive-extra-utils), R with the ARTool dependencies from the Ubuntu archive and FFmpeg for simulator videos.
# uv is copied from its official multi-architecture image and provides Python 3.11 for the simulator.
COPY --from=uv /uv /uvx /usr/local/bin/

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        latexmk \
        texlive-latex-extra \
        texlive-fonts-extra \
        texlive-luatex \
        texlive-extra-utils \
        texlive-science \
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
    && rm -rf /var/lib/apt/lists/* \
    && latexindent --version

FROM base

# ARTool from CRAN; dependencies already installed from the Ubuntu archive are reused.
RUN Rscript -e 'install.packages("ARTool", repos = "https://cloud.r-project.org")' \
    && Rscript -e 'library(ARTool)'

USER vscode
WORKDIR /workspaces
