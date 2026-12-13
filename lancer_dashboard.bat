@echo off
rem Double clic : lance le dashboard UEMOA 360 dans le navigateur.
rem Si rien ne se passe, ouvrez Anaconda Prompt, placez vous dans ce dossier et tapez : python -m streamlit run app.py
cd /d "%~dp0"
python -m streamlit run app.py
pause
