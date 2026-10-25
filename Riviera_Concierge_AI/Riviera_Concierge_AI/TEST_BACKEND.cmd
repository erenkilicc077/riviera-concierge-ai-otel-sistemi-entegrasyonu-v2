@echo off
cd /d "%~dp0"
docker compose exec -T riviera-api python scripts/smoke_demo.py --base-url http://127.0.0.1:8000
pause
