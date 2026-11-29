$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BaseDir = Split-Path -Parent $ScriptDir

$sdk = "C:\Users\darsh\AppData\Local\Android\Sdk"
$buildTools = "$sdk\build-tools\34.0.0"
$androidJar = "$sdk\platforms\android-28\android.jar"
$srcDir = "$ScriptDir\adb_commander_src"
$outDir = "$ScriptDir\adb_commander_out"
$keystore = "$ScriptDir\debug.keystore"
$finalApk = "$BaseDir\apk\AdbCommander.apk"

if (Test-Path $outDir) { Remove-Item -Recurse -Force $outDir }
New-Item -ItemType Directory -Path $outDir | Out-Null
New-Item -ItemType Directory -Path "$outDir\obj" | Out-Null
New-Item -ItemType Directory -Path "$outDir\gen" | Out-Null

Write-Host "Compiling resources with aapt2..."
& "$buildTools\aapt2.exe" compile --dir "$srcDir\res" -o "$outDir\resources.zip"

Write-Host "Linking resources with aapt2..."
& "$buildTools\aapt2.exe" link -o "$outDir\unaligned.apk" -I $androidJar --manifest "$srcDir\AndroidManifest.xml" "$outDir\resources.zip" --java "$outDir\gen" --auto-add-overlay

Write-Host "Compiling Java sources..."
$javaFiles = Get-ChildItem -Path "$srcDir\src", "$outDir\gen" -Recurse -Filter "*.java" | Select-Object -ExpandProperty FullName
& javac -encoding UTF-8 -d "$outDir\obj" -cp "$androidJar;$outDir\gen" $javaFiles

Write-Host "Archiving classes into JAR..."
& jar cf "$outDir\classes.jar" -C "$outDir\obj" .

Write-Host "Dexing JAR with d8..."
cmd /c "`"$buildTools\d8.bat`" --lib `"$androidJar`" --output `"$outDir`" --min-api 21 `"$outDir\classes.jar`""

Write-Host "Adding classes.dex to APK with python zipfile..."
python -c "
import zipfile
with zipfile.ZipFile(r'$outDir\unaligned.apk', 'a', compression=zipfile.ZIP_DEFLATED) as z:
    z.write(r'$outDir\classes.dex', 'classes.dex')
print('Added classes.dex successfully')
"

Write-Host "Zipaligning APK..."
& "$buildTools\zipalign.exe" -v -p 4 "$outDir\unaligned.apk" "$outDir\aligned.apk" | Out-Null

Write-Host "Signing APK with apksigner..."
cmd /c "`"$buildTools\apksigner.bat`" sign --ks `"$keystore`" --ks-pass pass:android --key-pass pass:android --out `"$finalApk`" `"$outDir\aligned.apk`""

# Clean up temp build folder immediately so no useless build junk remains
Remove-Item -Recurse -Force $outDir
Write-Host "SUCCESS! Optimized AdbCommander.apk built directly into $finalApk"
