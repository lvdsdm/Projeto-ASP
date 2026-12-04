@echo off
chcp 65001 >nul
setlocal
for %%V in (3.12 3.13) do (
    py -%%V -c "import sys" >nul 2>nul
    if not errorlevel 1 (
        py -%%V -X utf8 "%~dp0iniciar.py" %*
        exit /b
    )
)
python -c "import sys; sys.exit(0 if sys.version_info[:2] in ((3,12),(3,13)) else 1)" >nul 2>nul
if not errorlevel 1 (
    python -X utf8 "%~dp0iniciar.py" %*
    exit /b
)
echo Python 3.12 ou 3.13 nao encontrado. Instale Python com a opcao de adicionar ao PATH.
exit /b 1
