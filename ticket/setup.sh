#!/bin/bash

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║   🚆  IRCTC Auto Booker — Setup           ║"
echo "╚══════════════════════════════════════════╝"
echo ""

# Check Node.js
if ! command -v node &> /dev/null; then
  echo "❌  Node.js not found. Installing via nvm..."
  curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.7/install.sh | bash
  export NVM_DIR="$HOME/.nvm"
  source "$NVM_DIR/nvm.sh"
  nvm install --lts
  nvm use --lts
else
  echo "✅  Node.js $(node -v) found"
fi

# Check npm
if ! command -v npm &> /dev/null; then
  echo "❌  npm not found. Please install Node.js manually from https://nodejs.org"
  exit 1
else
  echo "✅  npm $(npm -v) found"
fi

echo ""
echo "📦  Installing Node dependencies..."
npm install

echo ""
echo "🌐  Installing Playwright Chromium browser..."
npx playwright install chromium

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║   ✅  Setup complete!                     ║"
echo "║   👉  Run:  npm start                     ║"
echo "║   👉  Open: http://localhost:3000         ║"
echo "╚══════════════════════════════════════════╝"
echo ""