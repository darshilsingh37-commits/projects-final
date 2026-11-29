$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$sdk = "C:\Users\darsh\AppData\Local\Android\Sdk"
$buildTools = "$sdk\build-tools\34.0.0"
$androidJar = "$sdk\platforms\android-34\android.jar"
$keystore = "$ScriptDir\debug.keystore"
$outDir = "$ScriptDir\build_tmp"
$finalApk = "$ScriptDir\HomeCctvCam.apk"

if (Test-Path $outDir) { Remove-Item -Recurse -Force $outDir }
New-Item -ItemType Directory -Path "$outDir\obj" | Out-Null
New-Item -ItemType Directory -Path "$outDir\gen" | Out-Null

Write-Host "1. Compiling resources with aapt2..."
& "$buildTools\aapt2.exe" compile --dir "$ScriptDir\res" -o "$outDir\resources.zip"

Write-Host "2. Linking resources with aapt2..."
& "$buildTools\aapt2.exe" link -o "$outDir\unaligned.apk" -I $androidJar --manifest "$ScriptDir\AndroidManifest.xml" "$outDir\resources.zip" --java "$outDir\gen" --auto-add-overlay

Write-Host "3. Compiling Java sources..."
$javaFiles = Get-ChildItem -Path "$ScriptDir\src", "$outDir\gen" -Recurse -Filter "*.java" | Select-Object -ExpandProperty FullName
& javac --release 8 -encoding UTF-8 -d "$outDir\obj" -cp "$androidJar;$outDir\gen" $javaFiles

Write-Host "4. Archiving classes into JAR..."
& jar cf "$outDir\classes.jar" -C "$outDir\obj" .

Write-Host "5. Dexing JAR with d8..."
cmd /c "`"$buildTools\d8.bat`" --lib `"$androidJar`" --output `"$outDir`" --min-api 24 `"$outDir\classes.jar`""

Write-Host "6. Adding classes.dex to APK..."
python -c "
import zipfile
with zipfile.ZipFile(r'$outDir\unaligned.apk', 'a', compression=zipfile.ZIP_DEFLATED) as z:
    z.write(r'$outDir\classes.dex', 'classes.dex')
"

Write-Host "7. Zipaligning APK..."
& "$buildTools\zipalign.exe" -f -p 4 "$outDir\unaligned.apk" "$outDir\aligned.apk"

Write-Host "8. Signing APK..."
cmd /c "`"$buildTools\apksigner.bat`" sign --ks `"$keystore`" --ks-pass pass:android --key-pass pass:android --out `"$finalApk`" `"$outDir\aligned.apk`""

Remove-Item -Recurse -Force $outDir
Write-Host "SUCCESS! Built: $finalApk"
