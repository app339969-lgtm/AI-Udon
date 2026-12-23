@echo off
echo Starting Skill 59 Dashboard locally at http://127.0.0.1:8080 ...
echo Judge test account: judge / skill59
start "" "http://127.0.0.1:8080"
python -m http.server 8080 --bind 127.0.0.1 --directory "%~dp0public"
