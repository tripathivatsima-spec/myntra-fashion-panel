# Fashion E-Commerce Panel Pipeline
# Multi-stage build: keeps the final image lean

# ---------------------------------------------------------------------------
# Stage 1: builder — install Python deps
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS builder

WORKDIR /build

# System deps for psycopg2, lxml
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    libxml2-dev \
    libxslt-dev \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install --upgrade pip \
    && pip install --prefix=/install . \
    && pip install --prefix=/install playwright

# ---------------------------------------------------------------------------
# Stage 2: runtime
# ---------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

# Runtime system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    libxml2 \
    libxslt1.1 \
    # Playwright Chromium dependencies
    libnss3 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Install Playwright browsers (Chromium only — keeps image size down)
RUN playwright install chromium --with-deps

# Copy application code
COPY . .

# Non-root user for security
RUN useradd -m -u 1000 panel && chown -R panel:panel /app
USER panel

# Create runtime directories
RUN mkdir -p /app/archive /app/logs

# Metadata
LABEL maintainer="vatsima@socioven.com"
LABEL description="Fashion e-commerce longitudinal panel pipeline"
LABEL version="0.1.0"

# No default CMD — workflows are invoked explicitly
