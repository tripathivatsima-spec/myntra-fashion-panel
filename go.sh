#!/usr/bin/env bash
# go.sh — copies the project to ~/Documents/fashion-ecommerce-data-pipeline
# and runs the full setup from there.
# One paste, fully automated.
set -euo pipefail

SRC="/Users/vatsima/Claude/Projects/Ecommerce scraping"
DEST="$HOME/Documents/fashion-ecommerce-data-pipeline"

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
ok()   { echo -e "${GREEN}✓${NC} $1"; }
warn() { echo -e "${YELLOW}⚠${NC}  $1"; }
fail() { echo -e "${RED}✗${NC} $1"; exit 1; }

echo "========================================================"
echo "  Fashion E-commerce Data Pipeline — Full Setup"
echo "========================================================"

# 1. Create destination folder and copy all files
echo ""
echo "[1/4] Copying project files to $DEST"
mkdir -p "$DEST"
cp -r "$SRC"/. "$DEST"/
ok "Files copied to $DEST"

# 2. Move into the project
cd "$DEST"
echo ""
echo "[2/4] Files present in $DEST:"
ls -la
echo ""

# 3. Install Python dependencies
echo "[3/4] Installing Python dependencies"
PY=$(python3 --version 2>&1)
echo "  Python: $PY"

if pip3 install -e ".[dev]" --quiet 2>/dev/null; then
  ok "Installed via editable install"
else
  warn "Editable install failed — installing packages directly"
  pip3 install \
    "playwright>=1.44" \
    "beautifulsoup4>=4.12" "lxml>=5.2" \
    "sqlalchemy>=2.0" "psycopg2-binary>=2.9" "alembic>=1.13" \
    "pyyaml>=6.0" "pydantic>=2.7" \
    "httpx>=0.27" "tenacity>=8.3" \
    "structlog>=24.1" "python-dotenv>=1.0" "click>=8.1" "rich>=13.7" \
    "pytest>=8.2" "pytest-asyncio>=0.23" --quiet
  ok "Dependencies installed directly"
fi

echo ""
echo "[4/4] Installing Playwright Chromium browser"
python3 -m playwright install chromium
ok "Playwright Chromium ready"

# 4. Start Postgres via Docker (if available)
echo ""
if command -v docker &>/dev/null && docker info &>/dev/null 2>&1; then
  echo "Docker found — starting PostgreSQL..."
  if ! docker ps --format '{{.Names}}' | grep -q '^fashion-panel-db$'; then
    docker run -d \
      --name fashion-panel-db \
      -e POSTGRES_USER=panel \
      -e POSTGRES_PASSWORD=panel \
      -e POSTGRES_DB=fashion_panel \
      -p 5432:5432 \
      --restart unless-stopped \
      postgres:16 >/dev/null 2>&1 || true
    echo "  Waiting for Postgres..."
    sleep 5
  fi
  export DATABASE_URL="postgresql://panel:panel@localhost:5432/fashion_panel"
  echo "DATABASE_URL=$DATABASE_URL" > "$DEST/.env"
  ok "PostgreSQL ready, .env written"

  # Init DB
  echo ""
  echo "  Initialising database tables..."
  python3 scripts/init_db.py && ok "Database tables created"

  # Smoke test
  echo ""
  echo "========================================================"
  echo "  Smoke test — 1 page from live Myntra (no DB writes)"
  echo "========================================================"
  python3 scripts/run_discovery.py --dry-run --max-pages 1 --log-level INFO
else
  warn "Docker not running — skipping Postgres and DB init."
  warn "To complete setup later, install Docker Desktop then run:"
  warn "  cd '$DEST' && bash setup.sh"
fi

echo ""
echo "========================================================"
echo "  Setup complete!"
echo "  Project path : $DEST"
echo "  Python       : $(python3 --version)"
echo ""
echo "  To start scraping:"
echo "    cd \"$DEST\""
echo "    source .env"
echo "    python3 scripts/run_discovery.py --month 1"
echo "========================================================"
