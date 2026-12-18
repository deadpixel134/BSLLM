# Install a verified map on Windows

Install a finished chart or revision when local delivery is in scope. Leave the game untouched for review, a ZIP-only request or a release-only job. Keep any requested trial separate. Identify the exact game folder with `Beat Saber.exe` and its existing `Beat Saber_Data/CustomLevels`. Resolve shared BSManager directories once. Preserve user edits and unrelated charts.

From the skill folder, substitute verified paths and the SHA-256 from the package check.

```powershell
$game = 'C:\Games\Beat Saber'
$package = 'C:\Maps\Song.zip'
$folder = 'Song - Artist'
$verifiedHash = (Get-FileHash -LiteralPath $package -Algorithm SHA256).Hash
python -B scripts/install_map.py $package --game-root $game --folder $folder --sha256 $verifiedHash --check
if ($LASTEXITCODE -ne 0) { throw 'Review the package and installed files.' }
python -B scripts/install_map.py $package --game-root $game --folder $folder --sha256 $verifiedHash
if ($LASTEXITCODE -ne 0) { throw 'Review the installer report.' }
python -B scripts/install_map.py $package --game-root $game --folder $folder --sha256 $verifiedHash --check
```

The first check can return `would_install` or `would_update`. Let the process wait for a running game to close. Do not force a shutdown. Expect `installed`, `updated` or `already_installed`, then `already_installed` from the final check. Preserve the adjacent `.zip.installed.json` receipt and the original backups in `CodexMapBackups`. Report the path, SHA-256, backup location and test status.

For a renamed revision, use `--previous` with the prior receipt or prior verified ZIP when required. Only replace a directory that still matches its recorded files. If it differs, reconcile local edits first. Never fabricate a receipt. Installing the map does not authorize changing game settings, installing plugins or uploading files.
