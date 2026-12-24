# Install a verified map on Windows

Install a finished chart or revision when local delivery is in scope. Leave the game untouched for review, a ZIP-only request or a release-only job. Keep any requested trial separate. Identify the exact game folder with `Beat Saber.exe` and its existing `Beat Saber_Data/CustomLevels`. Resolve shared BSManager directories once. Preserve user edits and unrelated charts.

Choose one route for every check and installation. A new stage or major redesign requires the [original request, working list and completed review](stage-review.md) beside the ZIPs and `--stage-review`. For a separate chart-only review, substitute `--chart-review DIR` with the materials folder. For an existing map import or a limited edit such as volume correction without review files, use `--existing-map`. Never use that option to bypass missing evidence for a new stage. Any review file beside a package triggers review and prevents an unchanged-stage override. A `zip` delivery request never authorizes installation.

From the skill folder, substitute verified paths and the SHA-256 from the package check.

```powershell
$game = 'C:\Games\Beat Saber'
$package = 'C:\Maps\Batch\Song.zip'
$folder = 'Song - Artist'
$verifiedHash = (Get-FileHash -LiteralPath $package -Algorithm SHA256).Hash
python -B scripts/install_map.py $package --game-root $game --folder $folder --sha256 $verifiedHash --stage-review --brief --check
if ($LASTEXITCODE -ne 0) { throw 'Review the package and installed files.' }
python -B scripts/install_map.py $package --game-root $game --folder $folder --sha256 $verifiedHash --stage-review --brief
if ($LASTEXITCODE -ne 0) { throw 'Review the installer report.' }
python -B scripts/install_map.py $package --game-root $game --folder $folder --sha256 $verifiedHash --stage-review --brief --check
```

`--brief` leaves out the sentences per difficulty that `--final` has shown and the hash of every file. The checks are the same, and an installation keeps all of it in the receipt.

The first check can return `would_install` or `would_update`. If the game is running, the installer waits for it to close, five minutes by default or `--wait MINUTES`. After that it stops with `waiting_for_game` and exit code 3 without changing anything. Note the installation as pending, finish the other work and run the same command once more. If the game is still open, report the ZIP path and leave it pending. Do not force a shutdown. Expect `installed`, `updated` or `already_installed`, then `already_installed` from the final check. Preserve the adjacent `.zip.installed.json` receipt. Keep the original folder in `CodexMapBackups` until the user [chooses to delete that backup after delivery](workflow.md#cleanup-after-delivery). Report the path, SHA-256, backup location and test status.

For a renamed revision, use `--previous` with the prior receipt or prior verified ZIP when required. Only replace a directory that still matches its recorded files. If it differs, reconcile local edits first. Never fabricate a receipt. Installing the map does not authorize changing game settings, installing plugins or uploading files.

Check [audio and synchronization](audio-levels.md) on the actual ZIP and installed song. If the installed audio hash matches the verified file, reuse the comparison. For audio-only work, compare every other file with the previous receipt. For a stage-only edit verify [all difficulties](stage-readability.md) and the unchanged audio. Do not install while a required difficulty choice remains open.

**A song in a playlist (`.bplist`) drops out of it when its files change**, because the entry still names the old hash. If the user asked, back up the playlist and replace only that entry's `hash` with `levelHash` from the result, and the part after `custom_level_` in `levelid` if there is one. Leave other entries and the order alone. Otherwise just say that it drops out.

On Windows the [game access check](../scripts/game_access.py) opens the folder and media for reading and charts for read/write without relying on Administrators. If a fresh staging copy is inaccessible, only that candidate can receive the required grants for the current user. Recheck before and after replacement. Existing permissions stay unchanged. Check separately if the game uses another account.
