@echo off
REM Estabilidade do chopper mecanico para artigo (feche a interface antes; firmware 2.7.1 ou mais novo).
REM Completa: ~2 h 20 min.  Ajuda: estabilidade_chopper.bat --help   |   Refazer figuras: estabilidade_chopper.bat --so-graficos <pasta>
cd /d "%~dp0"
set PY=%USERPROFILE%\miniconda3\python.exe
if not exist "%PY%" set PY=python
"%PY%" interface\estabilidade_chopper.py %*
