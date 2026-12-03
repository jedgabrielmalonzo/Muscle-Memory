Option Explicit

Dim fso, shell, appDir, serverUrl, http, attempts, pythonExe, browserExe
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

appDir = fso.GetParentFolderName(WScript.ScriptFullName)
serverUrl = "http://127.0.0.1:8765"

Function IsServerUp(url)
    On Error Resume Next
    Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
    http.setTimeouts 400, 400, 400, 400
    http.Open "GET", url & "/api/health", False
    http.Send
    If Err.Number = 0 And http.Status = 200 Then
        IsServerUp = True
    Else
        IsServerUp = False
    End If
    Err.Clear
    On Error GoTo 0
End Function

If Not IsServerUp(serverUrl) Then
    shell.CurrentDirectory = appDir
    shell.Run "pythonw.exe """ & appDir & "\run_server.py""", 0, False
    attempts = 0
    Do While Not IsServerUp(serverUrl) And attempts < 40
        WScript.Sleep 150
        attempts = attempts + 1
    Loop
End If

Dim edge64, edge32, chrome64
edge32 = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
edge64 = "C:\Program Files\Microsoft\Edge\Application\msedge.exe"
chrome64 = "C:\Program Files\Google\Chrome\Application\chrome.exe"

If fso.FileExists(edge32) Then
    shell.Run """" & edge32 & """ --app=" & serverUrl, 1, False
ElseIf fso.FileExists(edge64) Then
    shell.Run """" & edge64 & """ --app=" & serverUrl, 1, False
ElseIf fso.FileExists(chrome64) Then
    shell.Run """" & chrome64 & """ --app=" & serverUrl, 1, False
Else
    shell.Run serverUrl, 1, False
End If
