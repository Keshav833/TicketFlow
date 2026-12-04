@echo off
set DB_HOST=127.0.0.1
set DB_PORT=5433
set TEST_DB_USER=ticketflow
venv\Scripts\python.exe -m pytest -q --tb=short
