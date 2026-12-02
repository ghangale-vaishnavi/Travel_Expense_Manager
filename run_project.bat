@echo off
cd /d "%~dp0"
echo Starting Travel Expense Manager...
.venv\Scripts\python.exe -m streamlit run app.py
pause