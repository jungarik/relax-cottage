param([switch]$Resume)
$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $project '.runtime\ifcmcp-313'
$python = Join-Path $venv 'Scripts\python.exe'
$upstream = Join-Path $project '.runtime\IfcOpenShell-src'
if (!$Resume) {
    if (!(Test-Path $python)) {
        $interpreter = '3.13'
        $localPython = 'C:\temp\blender524\5.2\python\bin\python.exe'
        if (Test-Path $localPython) { $interpreter = $localPython }
        uv venv $venv --python $interpreter
        if ($LASTEXITCODE) { throw 'Could not create IfcMCP environment' }
    }
    if (!(Test-Path $upstream)) {
        git clone --depth 1 --filter=blob:none --sparse --branch v0.9.0 https://github.com/IfcOpenShell/IfcOpenShell.git $upstream
        if ($LASTEXITCODE) { throw 'Could not fetch the official IfcOpenShell repository' }
    }
    git -C $upstream sparse-checkout set src/ifcmcp src/ifcquery src/ifcedit
    if ($LASTEXITCODE) { throw 'Could not check out the IfcMCP sources' }
    $serverPackage = (Join-Path $upstream 'src\ifcmcp') + '[mcp]'
    uv pip install --python $python (Join-Path $upstream 'src\ifcquery') (Join-Path $upstream 'src\ifcedit') $serverPackage jsonschema
    if ($LASTEXITCODE) { throw 'IfcMCP installation failed; check the package index and Python compatibility' }
}
# Some binary wheels omit the structural queries used by this IfcQuery checkout.
$structural = Join-Path $venv 'Lib\site-packages\ifcopenshell\util\structural.py'
if (!(Test-Path $structural)) {
    & $python -c "import pathlib, subprocess, sys; data = subprocess.check_output(['git', '-C', sys.argv[1], 'show', 'HEAD:src/ifcopenshell-python/ifcopenshell/util/structural.py']); pathlib.Path(sys.argv[2]).write_bytes(data)" $upstream $structural
    if ($LASTEXITCODE) { throw 'Could not restore the structural query module from the IfcQuery source revision' }
}
& $python -c "import importlib.util, sys; sys.exit(importlib.util.find_spec('pytest') is None)"
if ($LASTEXITCODE) {
    uv pip install --python $python pytest
    if ($LASTEXITCODE) { throw 'Could not install pytest, required by IfcOpenShell EXPRESS validation' }
}
& $python -c "from ifcmcp.server import build_server; build_server()"
if ($LASTEXITCODE) { throw 'IfcMCP startup check failed before the stdio handshake' }
& $python (Join-Path $project 'scripts\validations\ifcmcp_initial_audit.py')
if ($LASTEXITCODE) { throw 'MCP audit failed before registration' }
codex mcp add ifc -- (Join-Path $venv 'Scripts\ifcmcp.exe')
if ($LASTEXITCODE) { throw 'Codex could not register IfcMCP' }
codex mcp get ifc

