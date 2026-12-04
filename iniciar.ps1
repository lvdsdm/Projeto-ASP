# Compatibilidade com comandos antigos. A lógica comum está em iniciar.py.
param(
    [ValidateSet('Abrir','Recalcular','Testar','Instalar')][string]$Acao='Abrir',
    [switch]$NaoAbrir,
    [string]$PythonPath=''
)
$taskArgs = @((Join-Path $PSScriptRoot 'iniciar.py'), $Acao.ToLowerInvariant())
if ($NaoAbrir) { $taskArgs += '--nao-abrir' }
if ($PythonPath) {
    & $PythonPath @taskArgs
} else {
    $taskBatArgs = @($Acao.ToLowerInvariant())
    if ($NaoAbrir) { $taskBatArgs += '--nao-abrir' }
    & (Join-Path $PSScriptRoot 'iniciar.bat') @taskBatArgs
}
exit $LASTEXITCODE
