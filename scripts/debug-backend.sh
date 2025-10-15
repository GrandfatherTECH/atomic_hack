#!/bin/bash
# Quick diagnostic for Dokploy 404 issue

echo "============================================"
echo "ATOMIC-HAK Backend Diagnostic"
echo "============================================"
echo ""

echo "1. Checking if backend container is running..."
if docker ps | grep -q "atomic-hak-backend"; then
    echo "   ✓ Backend container is running"
    docker ps | grep atomic-hak-backend
else
    echo "   ✗ Backend container NOT running!"
    echo "   Recent logs from stopped container:"
    docker logs atomic-hak-backend --tail 20 2>/dev/null || echo "   No logs found"
    exit 1
fi
echo ""

echo "2. Checking backend logs (last 15 lines)..."
echo "   -------------------------------------------"
docker logs atomic-hak-backend --tail 15
echo "   -------------------------------------------"
echo ""

echo "3. Testing backend from inside container..."
HEALTH_CHECK=$(docker exec atomic-hak-backend curl -s http://localhost:8000/api/health 2>/dev/null)
if [ -n "$HEALTH_CHECK" ]; then
    echo "   ✓ Backend responds: $HEALTH_CHECK"
else
    echo "   ✗ Backend not responding on port 8000"
    echo "   Checking what ports are listening..."
    docker exec atomic-hak-backend netstat -tlnp 2>/dev/null || echo "   netstat not available"
fi
echo ""

echo "4. Checking backend network configuration..."
BACKEND_IP=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' atomic-hak-backend)
echo "   Backend IP: $BACKEND_IP"
docker inspect atomic-hak-backend --format='{{json .NetworkSettings.Networks}}' | python3 -m json.tool 2>/dev/null || echo "   (raw data above)"
echo ""

echo "5. Checking exposed ports..."
docker port atomic-hak-backend
echo ""

echo "6. Testing from host machine..."
HOST_TEST=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/health 2>/dev/null)
if [ "$HOST_TEST" = "200" ]; then
    echo "   ✓ Backend responds on localhost:8000 (HTTP $HOST_TEST)"
elif [ "$HOST_TEST" = "404" ]; then
    echo "   ⚠ Backend returns 404 on localhost:8000"
    echo "   This might be a routing issue. Trying root endpoint..."
    ROOT_TEST=$(curl -s http://localhost:8000/)
    echo "   Response: $ROOT_TEST"
else
    echo "   ✗ Backend not accessible on localhost:8000 (HTTP $HOST_TEST)"
fi
echo ""

echo "7. Testing through domain..."
DOMAIN_TEST=$(curl -s -o /dev/null -w "%{http_code}" https://api-hak-3.ruka.me/api/health 2>/dev/null)
if [ "$DOMAIN_TEST" = "200" ]; then
    echo "   ✓ Backend responds through domain (HTTP $DOMAIN_TEST)"
elif [ "$DOMAIN_TEST" = "404" ]; then
    echo "   ✗ Backend returns 404 through domain"
    echo "   This is a Dokploy/Traefik routing issue!"
else
    echo "   ✗ Cannot reach domain (HTTP $DOMAIN_TEST)"
fi
echo ""

echo "8. Checking Traefik labels (if using Traefik)..."
docker inspect atomic-hak-backend --format='{{json .Config.Labels}}' | python3 -m json.tool 2>/dev/null || echo "   No Traefik labels found"
echo ""

echo "9. Checking docker-compose service name..."
docker inspect atomic-hak-backend --format='{{.Config.Labels}}' | grep -o 'com.docker.compose.service=[^,}]*' || echo "   No compose service label found"
echo ""

echo "============================================"
echo "Diagnostic Complete"
echo "============================================"
echo ""
echo "Quick Summary:"
echo "- Container running: $(docker ps | grep -q atomic-hak-backend && echo 'YES' || echo 'NO')"
echo "- Responds internally: $([ -n "$HEALTH_CHECK" ] && echo 'YES' || echo 'NO')"
echo "- Responds on localhost: $([ "$HOST_TEST" = "200" ] && echo 'YES' || echo 'NO')"
echo "- Responds through domain: $([ "$DOMAIN_TEST" = "200" ] && echo 'YES' || echo 'NO')"
echo ""

if [ "$HOST_TEST" = "200" ] && [ "$DOMAIN_TEST" != "200" ]; then
    echo "⚠️  DIAGNOSIS: Backend works but Dokploy routing is broken"
    echo "   Check Dokploy service configuration:"
    echo "   - Service Name should be: backend"
    echo "   - Container Port should be: 8000"
    echo "   - Make sure the service is in the same network as Traefik"
fi
