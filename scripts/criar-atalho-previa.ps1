[CmdletBinding()]
param([string] $Folder = [Environment]::GetFolderPath('DesktopDirectory'))

$ErrorActionPreference = 'Stop'
$code = Split-Path -Parent $PSScriptRoot
if ((Split-Path -Leaf $code) -ne 'candidate') { throw 'Use a copia da previa sintetica.' }
$python = Join-Path $code '.venv\Scripts\pythonw.exe'
$entry = Join-Path $PSScriptRoot 'mesa.pyw'
$icon = Join-Path $PSScriptRoot 'marca\CEI.ico'
foreach ($file in @($python, $entry, $icon)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw 'Previa incompleta.' }
}
$destination = Join-Path $Folder 'CEI - Mesa de Estudos (previa sintetica).lnk'
$arguments = '-I -B "' + $entry + '"'
$shell = New-Object -ComObject WScript.Shell
if (Test-Path -LiteralPath $destination) {
    $existing = $shell.CreateShortcut($destination)
    if ($existing.TargetPath -eq $python -and $existing.Arguments -ceq $arguments -and
        $existing.WorkingDirectory -eq $code -and $existing.IconLocation -eq ($icon + ',0')) {
        Write-Output $destination
        return
    }
    throw 'Ja existe outro atalho com este nome. Ele foi preservado.'
}
$temporary = Join-Path $Folder ('cei-' + [Guid]::NewGuid().ToString('N') + '.lnk')
try {
    $shortcut = $shell.CreateShortcut($temporary)
    $shortcut.TargetPath = $python
    $shortcut.Arguments = $arguments
    $shortcut.WorkingDirectory = $code
    $shortcut.IconLocation = $icon + ',0'
    $shortcut.Description = 'Caderno de Erros Inteligente - previa sintetica na porta 8765'
    $shortcut.Save()
    [IO.File]::Move($temporary, $destination)
    Write-Output $destination
} finally {
    if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary }
}
