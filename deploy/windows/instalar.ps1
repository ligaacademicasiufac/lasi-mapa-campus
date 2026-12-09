<#
  Mapa do Campus (LASI/UFAC): registra as tarefas do Agendador de Tarefas do Windows Server.
  - MapaCampus-Servidor: python servir.py ao ligar a máquina, reiniciando se cair;
  - MapaCampus-Rotinas: python tarefas.py loop --ciclos 1 a cada minuto (cada rotina só roda quando vence o intervalo dela).
  Rode num PowerShell como administrador, na pasta do MVP:
    powershell -ExecutionPolicy Bypass -File deploy\windows\instalar.ps1 -Python "C:\caminho\venv\Scripts\python.exe" -Usuario "SERVIDOR\mapa"
  O arquivo .env na pasta do MVP precisa existir (AMBIENTE=producao, SECRET_KEY, BASE_URL...).
#>
param(
    [Parameter(Mandatory = $true)][string]$Python,
    [Parameter(Mandatory = $true)][string]$Usuario,
    [string]$Pasta = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path $Python)) { throw "Python não encontrado em $Python" }
if (-not (Test-Path (Join-Path $Pasta '.env'))) { throw "Crie o arquivo .env em $Pasta a partir do .env.example" }

$senha = Read-Host -AsSecureString "Senha da conta $Usuario (o serviço roda com ela)"
$credencial = New-Object System.Management.Automation.PSCredential($Usuario, $senha)
$textoSenha = $credencial.GetNetworkCredential().Password

$config = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew

$servidor = New-ScheduledTaskAction -Execute $Python -Argument 'servir.py' -WorkingDirectory $Pasta
Register-ScheduledTask -TaskName 'MapaCampus-Servidor' -Action $servidor -Trigger (New-ScheduledTaskTrigger -AtStartup) `
    -Settings $config -User $Usuario -Password $textoSenha -RunLevel Limited -Force | Out-Null

$rotinas = New-ScheduledTaskAction -Execute $Python -Argument 'tarefas.py loop --ciclos 1' -WorkingDirectory $Pasta
$cadaMinuto = New-ScheduledTaskTrigger -Once -At (Get-Date).Date -RepetitionInterval (New-TimeSpan -Minutes 1)
$configRotinas = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName 'MapaCampus-Rotinas' -Action $rotinas -Trigger $cadaMinuto `
    -Settings $configRotinas -User $Usuario -Password $textoSenha -RunLevel Limited -Force | Out-Null

Start-ScheduledTask -TaskName 'MapaCampus-Servidor'
Write-Host 'Tarefas registradas: MapaCampus-Servidor (ao ligar) e MapaCampus-Rotinas (a cada minuto).'
Write-Host 'Confira: Get-ScheduledTask MapaCampus-* | Get-ScheduledTaskInfo'
