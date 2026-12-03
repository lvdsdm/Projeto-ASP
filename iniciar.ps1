param(
    [ValidateSet('Abrir','Recalcular','Testar','Instalar')][string]$Acao='Abrir',
    [switch]$NaoAbrir,
    [string]$PythonPath=''
)
$ErrorActionPreference='Stop'
$taskRoot=$PSScriptRoot
$taskPython=Join-Path $taskRoot '.venv\Scripts\python.exe'
$taskPidFile=Join-Path $taskRoot '.painel.pid'
$taskPanel=Join-Path $taskRoot 'painel_disjuntor.py'
Set-Location -LiteralPath $taskRoot

function Invoke-TaskPython {
    param([string[]]$Arguments)
    & $taskPython @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Python terminou com código $LASTEXITCODE. Consulte a mensagem acima." }
}

function Resolve-TaskPython {
    if ($PythonPath -and (Test-Path -LiteralPath $PythonPath)) { return $PythonPath }
    $taskRuntimeFile=Join-Path $taskRoot '.runtime_local.json'
    if (Test-Path -LiteralPath $taskRuntimeFile) {
        $taskSaved=(Get-Content -LiteralPath $taskRuntimeFile -Raw | ConvertFrom-Json).python_base
        if ($taskSaved -and (Test-Path -LiteralPath $taskSaved)) { return $taskSaved }
    }
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        foreach ($taskVersion in @('-3.12','-3.13')) {
            $taskCandidate=& py.exe $taskVersion -c 'import sys; print(sys.executable)' 2>$null
            if ($LASTEXITCODE -eq 0 -and $taskCandidate -and (Test-Path -LiteralPath $taskCandidate)) { return $taskCandidate }
        }
    }
    $taskPackages=Get-AppxPackage -Name '*CodexPrimaryRuntime*' -ErrorAction SilentlyContinue | Sort-Object Version -Descending
    foreach ($taskPackage in $taskPackages) {
        $taskCandidate=Join-Path $taskPackage.InstallLocation 'dependencies\python\python.exe'
        if (Test-Path -LiteralPath $taskCandidate) { return $taskCandidate }
    }
    throw 'Python 3.12/3.13 não foi encontrado. Instale Python ou execute iniciar.ps1 -PythonPath CAMINHO_DO_PYTHON.exe.'
}

if (!(Test-Path -LiteralPath $taskPython)) {
    $taskBasePython=Resolve-TaskPython
    Write-Host 'Criando ambiente isolado do projeto...'
    & $taskBasePython -m venv (Join-Path $taskRoot '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Não foi possível criar o ambiente Python.' }
    @{python_base=$taskBasePython} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $taskRoot '.runtime_local.json') -Encoding UTF8
}

& $taskPython -c 'import pandapower, numpy, pandas, scipy, streamlit, plotly, pdfplumber' 2>$null
$taskDepsOk=$LASTEXITCODE -eq 0
if (!$taskDepsOk -or $Acao -eq 'Instalar') {
    $taskRequirements=Join-Path $taskRoot 'requirements-lock.txt'
    if (!(Test-Path -LiteralPath $taskRequirements)) { $taskRequirements=Join-Path $taskRoot 'requirements.txt' }
    Write-Host 'Instalando bibliotecas somente no ambiente deste projeto...'
    Invoke-TaskPython -Arguments @('-m','pip','install','-r',$taskRequirements,'--disable-pip-version-check')
}
if ($Acao -eq 'Instalar') { Write-Host 'Ambiente pronto.'; exit 0 }
if ($Acao -eq 'Testar') {
    Invoke-TaskPython -Arguments @('-X','utf8','-m','unittest','discover','-s','tests','-v')
    Write-Host 'Testes concluídos.'; exit 0
}
if ($Acao -eq 'Recalcular' -or !(Test-Path -LiteralPath (Join-Path $taskRoot 'resultados\resumo_execucao.json'))) {
    Invoke-TaskPython -Arguments @('-X','utf8',(Join-Path $taskRoot 'gemeo_dt_disjuntor.py'))
}
if ($Acao -eq 'Recalcular') { Write-Host 'Resultados atualizados na pasta resultados.'; exit 0 }

$taskPort=0
foreach ($taskTryPort in 8501..8510) {
    $taskListener=[System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback,$taskTryPort)
    try { $taskListener.Start();$taskListener.Stop();$taskPort=$taskTryPort;break } catch { $taskListener.Stop() }
}
if (!$taskPort) { throw 'Não há porta livre entre 8501 e 8510.' }
Write-Host "Painel local: http://127.0.0.1:$taskPort"
Write-Host 'Mantenha esta janela aberta ou minimizada. Para encerrar, pressione Ctrl+C ou feche a janela.'
$taskHeadless=if ($NaoAbrir) { 'true' } else { 'false' }
Invoke-TaskPython -Arguments @('-m','streamlit','run',$taskPanel,'--server.address','127.0.0.1','--server.port',"$taskPort",'--server.headless',$taskHeadless,'--browser.gatherUsageStats','false')
