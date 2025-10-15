#!/bin/bash
# Quick diagnostic script for atomic-hak volume issues

echo "============================================"
echo "ATOMIC-HAK Volume Diagnostic"
echo "============================================"
echo ""

echo "1. Checking if shared directory exists..."
if [ -d "/var/dokploy/shared/atomic-hak-data" ]; then
    echo "   ✓ Directory exists: /var/dokploy/shared/atomic-hak-data"
    ls -la /var/dokploy/shared/atomic-hak-data
else
    echo "   ✗ Directory NOT found: /var/dokploy/shared/atomic-hak-data"
    echo "   Creating it now..."
    mkdir -p /var/dokploy/shared/atomic-hak-data
    chmod 777 /var/dokploy/shared/atomic-hak-data
    echo "   ✓ Created with permissions 777"
fi
echo ""

echo "2. Checking backend container mounts..."
if docker ps | grep -q "atomic-hak-backend"; then
    echo "   ✓ Backend container is running"
    docker inspect atomic-hak-backend --format='{{range .Mounts}}{{if eq .Destination "/app/data"}}Source: {{.Source}}{{end}}{{end}}'
else
    echo "   ✗ Backend container NOT running"
fi
echo ""

echo "3. Checking worker container mounts..."
if docker ps | grep -q "atomic-hak-worker"; then
    echo "   ✓ Worker container is running"
    docker inspect atomic-hak-worker --format='{{range .Mounts}}{{if eq .Destination "/app/data"}}Source: {{.Source}}{{end}}{{end}}'
else
    echo "   ✗ Worker container NOT running"
fi
echo ""

echo "4. Testing file sharing..."
TEST_FILE="/var/dokploy/shared/atomic-hak-data/test-$(date +%s).txt"
echo "test-content-$(date)" > "$TEST_FILE"
echo "   Created test file: $TEST_FILE"

if docker ps | grep -q "atomic-hak-backend"; then
    echo "   Checking if backend can see the file..."
    docker exec atomic-hak-backend ls -la /app/data/ | tail -5
fi

if docker ps | grep -q "atomic-hak-worker"; then
    echo "   Checking if worker can see the file..."
    docker exec atomic-hak-worker ls -la /app/data/ | tail -5
fi
echo ""

echo "5. Checking projects directory..."
if [ -d "/var/dokploy/shared/atomic-hak-data/projects" ]; then
    echo "   ✓ Projects directory exists"
    PROJECT_COUNT=$(find /var/dokploy/shared/atomic-hak-data/projects -maxdepth 1 -type d | wc -l)
    echo "   Found $((PROJECT_COUNT - 1)) projects"
else
    echo "   ℹ Projects directory doesn't exist yet (will be created on first upload)"
fi
echo ""

echo "============================================"
echo "Diagnostic Complete"
echo "============================================"
echo ""
echo "If both containers show the SAME Source path, everything is OK!"
echo "If not, you need to configure mounts in Dokploy UI."
