@echo off
rem Start de portfolio lokaal, zodat de arcade (Python in de browser) werkt.
rem Dubbelklik dit bestand. Sluit het zwarte venster om te stoppen.
cd /d "%~dp0"
rem Haal eerst de nieuwste puntenkaart op (lukt dat niet, dan blijft de oude staan)
python tools\update_punten.py
start "" http://127.0.0.1:8765/
python -m http.server 8765 --bind 127.0.0.1
