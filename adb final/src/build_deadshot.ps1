$ErrorActionPreference = "Stop"

$sdk = "C:\Users\darsh\AppData\Local\Android\Sdk"
$buildTools = "$sdk\build-tools\34.0.0"
$androidJar = "$sdk\platforms\android-28\android.jar"
$srcDir = "C:\Users\darsh\.gemini\antigravity\scratch\tv-controls\build\deadshot_src"
$outDir = "C:\Users\darsh\.gemini\antigravity\scratch\tv-controls\build\deadshot_out"
$keystore = "C:\Users\darsh\.gemini\antigravity\scratch\tv-controls\build\debug.keystore"
$finalApk = "C:\Users\darsh\.gemini\antigravity\scratch\tv-controls\apk\Deadshot.apk"
$downloadApk = "C:\Users\darsh\Downloads\Deadshot.apk"

if (Test-Path $outDir) { Remove-Item -Recurse -Force $outDir }
New-Item -ItemType Directory -Path $outDir | Out-Null
New-Item -ItemType Directory -Path "$outDir\obj" | Out-Null
New-Item -ItemType Directory -Path "$outDir\gen" | Out-Null

Write-Host "Compiling resources with aapt2..."
& "$buildTools\aapt2.exe" compile --dir "$srcDir\res" -o "$outDir\resources.zip"

Write-Host "Linking resources with aapt2..."
& "$buildTools\aapt2.exe" link -o "$outDir\unaligned.apk" -I $androidJar --manifest "$srcDir\AndroidManifest.xml" "$outDir\resources.zip" --java "$outDir\gen" --auto-add-overlay

Write-Host "Compiling Java sources..."
& javac -d "$outDir\obj" -cp "$androidJar;$outDir\gen" "$outDir\gen\com\games\deadshot\R.java" "$srcDir\src\com\games\deadshot\MainActivity.java"

Write-Host "Dexing classes with d8..."
$classes = Get-ChildItem -Path "$outDir\obj" -Recurse -Filter "*.class" | Select-Object -ExpandProperty FullName
cmd /c "`"$buildTools\d8.bat`" --lib `"$androidJar`" --output `"$outDir`" --min-api 21 $classes"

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

Copy-Item -Force $finalApk $downloadApk
Write-Host "SUCCESS! Deadshot.apk built and copied to $finalApk and $downloadApk"
