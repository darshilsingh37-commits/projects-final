Dim objShell, fso, exePath, outputPath, currentDir, command

Set objShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

' 1. Force-terminate Google Chrome safely
objShell.Run "taskkill /F /IM chrome.exe", 0, True
WScript.Sleep 2000

' 2. Get the folder path
currentDir = fso.GetParentFolderName(WScript.ScriptFullName)

' 3. Define paths
exePath = """" & currentDir & "\ChromeCookiesView.exe"""
outputPath = """" & currentDir & "\decrypted_cookies.txt"""

' 4. Added /RunAsAdmin so Windows can process the DPAPI decryption key
command = exePath & " /RunAsAdmin /stext " & outputPath

' 5. Execute the tool hidden
objShell.Run command, 0, True

MsgBox "Chrome closed and export process completed! Check decrypted_cookies.txt.", 64, "Testing Complete"
