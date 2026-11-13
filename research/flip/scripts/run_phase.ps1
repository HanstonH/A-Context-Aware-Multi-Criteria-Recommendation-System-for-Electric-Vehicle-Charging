# One command per phase:  powershell -File scripts\run_phase.ps1 <1|2|3|4|report|xgb_variants>
# Runs the phase with the project venv, then executes its notebook in place.
param([Parameter(Mandatory = $true)][string]$Phase)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"
$env:PYTHONIOENCODING = "utf-8"
$nb = @{ "1" = "01_audit"; "2" = "02_baselines"; "3" = "03_weather_poi"; "4" = "04_sdgnn" }
switch ($Phase) {
    "report"       { & $py -m src.report; exit $LASTEXITCODE }
    "xgb_variants" { & $py -m src.run_xgb_variants; exit $LASTEXITCODE }
    default {
        & $py -m "src.run_phase$Phase" 2>&1 | Tee-Object -FilePath "results\phase${Phase}_log.txt"
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & $py scripts\make_notebooks.py ("0" + $Phase)
        & $py -m nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=7200 ("notebooks\" + $nb[$Phase] + ".ipynb")
    }
}
