@echo off
cd /d "%~dp0"
start "catpapadog-navpanel Backend" cmd /k "cd /d "%~dp0backend" && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
start "catpapadog-navpanel Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"
