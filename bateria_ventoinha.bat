@echo off
REM Bateria de testes da ventoinha do chopper (feche a interface antes; firmware 2.7.0 ou mais novo).
REM Ex.: bateria_ventoinha.bat --rapido     (confere o setup, ~10 min)    |    bateria_ventoinha.bat   (completa, ~26 min)
REM Ajuda: bateria_ventoinha.bat --help
cd /d "%~dp0"
set PY=%USERPROFILE%\miniconda3\python.exe
if not exist "%PY%" set PY=python
"%PY%" interface\bateria_ventoinha.py %*
