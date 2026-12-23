#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "🎯 RiverHub Kiosk Mode Installation"
echo "===================================="
echo ""

# Check if running on Raspberry Pi
if ! grep -q "Raspberry Pi" /proc/device-tree/model 2>/dev/null; then
    echo "⚠️  Warning: This doesn't appear to be a Raspberry Pi"
    echo "Installation will continue but may not work as expected"
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Make scripts executable
echo "🔧 Making scripts executable..."
chmod +x "$SCRIPT_DIR/build.sh"
chmod +x "$SCRIPT_DIR/start-production.sh"
chmod +x "$SCRIPT_DIR/kiosk.sh"
chmod +x "$SCRIPT_DIR/dev.sh"
chmod +x "$SCRIPT_DIR/sync.sh" 2>/dev/null || true

# Build frontend
echo ""
echo "📦 Building frontend for production..."
"$SCRIPT_DIR/build.sh"

# Set up backend environment
echo ""
echo "⚙️  Setting up backend environment..."
cd "$SCRIPT_DIR/backend"

if [ ! -f .env ]; then
    cp .env.example .env
    echo "✅ Created backend/.env from template"
    echo "⚠️  Please edit backend/.env to configure your Sonos speaker name"
fi

# Install systemd services, filling in the path and user
echo ""
echo "🔧 Installing systemd services..."
echo "   Install path: $SCRIPT_DIR"
echo "   Running as user: $USER"

for service in riverhub.service riverhub-kiosk.service; do
    sed -e "s|INSTALL_PATH|$SCRIPT_DIR|g" -e "s|INSTALL_USER|$USER|g" "$SCRIPT_DIR/$service" |
        sudo tee "/etc/systemd/system/$service" > /dev/null
done
sudo systemctl daemon-reload

# Enable and start backend service
echo ""
echo "🚀 Enabling RiverHub backend service..."
sudo systemctl enable riverhub.service
sudo systemctl restart riverhub.service

# Enable kiosk service (will start on next boot when GUI loads)
echo "🌐 Enabling RiverHub kiosk service..."
sudo systemctl enable riverhub-kiosk.service

# Check backend status
echo ""
echo "📊 Backend service status:"
sudo systemctl status riverhub.service --no-pager || true

echo ""
echo "✅ Installation complete!"
echo ""
echo "Services installed:"
echo "  • riverhub.service      - Backend (running now)"
echo "  • riverhub-kiosk.service - Chromium kiosk (starts with GUI)"
echo ""
echo "Useful commands:"
echo "  sudo systemctl status riverhub         - Check backend status"
echo "  sudo systemctl restart riverhub        - Restart backend"
echo "  sudo systemctl status riverhub-kiosk   - Check kiosk status"
echo "  sudo journalctl -u riverhub -f         - View backend logs"
echo "  sudo journalctl -u riverhub-kiosk -f   - View kiosk logs"
echo ""
echo "To start kiosk mode now (without rebooting):"
echo "  sudo systemctl start riverhub-kiosk"
echo ""
echo "The app will automatically start in fullscreen kiosk mode on next boot!"
