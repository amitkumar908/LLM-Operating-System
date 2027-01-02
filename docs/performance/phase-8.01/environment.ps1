$ErrorActionPreference = 'Stop'
$cpu = Get-CimInstance Win32_Processor
$osInfo = Get-CimInstance Win32_OperatingSystem
$ram = Get-CimInstance Win32_PhysicalMemory
$chrome = Get-Item (Join-Path $env:ProgramFiles 'Google/Chrome/Application/chrome.exe')
$volume = Get-PSDrive -Name (Get-Item $PSScriptRoot).PSDrive.Name
$ollama = Get-Command ollama.exe -ErrorAction SilentlyContinue
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$deps = & "$root/llm-os/.venv/Scripts/python.exe" -c "import importlib.metadata as m,json,sqlite3,sys;print(json.dumps(dict(python=sys.version.split()[0],sqlite=sqlite3.sqlite_version,**{n:m.version(n) for n in ['fastapi','uvicorn','pydantic','playwright','pytest','ruff']})))" | ConvertFrom-Json
$front = @{}
foreach ($name in 'react','vite','zustand') {
    $front[$name] = (Get-Content "$root/os_frontend/node_modules/$name/package.json" -Raw | ConvertFrom-Json).version
}
[ordered]@{
    utc=(Get-Date).ToUniversalTime().ToString('o'); os=$osInfo.Caption; build=$osInfo.BuildNumber
    cpu=$cpu.Name; cores=$cpu.NumberOfCores; logical=$cpu.NumberOfLogicalProcessors
    installed_bytes=($ram | Measure-Object Capacity -Sum).Sum
    usable_bytes=1024L*$osInfo.TotalVisibleMemorySize; available_bytes=1024L*$osInfo.FreePhysicalMemory
    disk_free_bytes=$volume.Free; graphics=@((Get-CimInstance Win32_VideoController).Name)
    node=(node --version); chrome=$chrome.VersionInfo.ProductVersion; python_packages=$deps
    frontend=$front
    ollama_installed=[bool]$ollama
} | ConvertTo-Json -Depth 4 | Set-Content "$PSScriptRoot/environment.json" -Encoding UTF8
