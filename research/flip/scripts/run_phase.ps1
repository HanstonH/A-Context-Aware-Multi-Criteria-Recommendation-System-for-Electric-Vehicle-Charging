# One command per phase:  powershell -File scripts\run_phase.ps1 <1|2|3|4|report|xgb_variants|horizons|deck>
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
    "horizons"     { & $py -m src.run_horizons; if ($LASTEXITCODE -eq 0) { & $py -m src.report_horizons }; exit $LASTEXITCODE }   # 15/30/60 -> results/mh/
    "deck"         { node scripts/deck/build_deck.js; exit $LASTEXITCODE }   # -> results/flip_prediction_results.pptx
    default {
        & $py -m "src.run_phase$Phase" 2>&1 | Tee-Object -FilePath "results\phase${Phase}_log.txt"
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & $py scripts\make_notebooks.py ("0" + $Phase)
        & $py -m nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=7200 ("notebooks\" + $nb[$Phase] + ".ipynb")
    }
}
