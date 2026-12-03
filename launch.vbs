Option Explicit

Dim fso, shell, appDir, localApp, candidates, candidate, pythonwExe, runScript, i
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

appDir = fso.GetParentFolderName(WScript.ScriptFullName)
runScript = appDir & "\run_server.py"

If Not fso.FileExists(runScript) Then
    MsgBox "Could not find " & runScript, vbCritical, "Muscle Memory"
    WScript.Quit 1
End If

localApp = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
candidates = Array( _
    appDir & "\.venv\Scripts\pythonw.exe", _
    localApp & "\Programs\Python\Python313\pythonw.exe", _
    localApp & "\Programs\Python\Python312\pythonw.exe", _
    localApp & "\Programs\Python\Python311\pythonw.exe" _
)

pythonwExe = ""
For i = 0 To UBound(candidates)
    If fso.FileExists(candidates(i)) Then
        pythonwExe = """" & candidates(i) & """"
        Exit For
    End If
Next

If pythonwExe = "" Then
    pythonwExe = "pythonw.exe"
End If

shell.CurrentDirectory = appDir
shell.Run pythonwExe & " """ & runScript & """ --open", 0, False
