Set WshShell = CreateObject("WScript.Shell")
appDir = "F:\jaze-invoice-app"
WshShell.CurrentDirectory = appDir

Function IsServerRunning()
    On Error Resume Next
    Dim http
    Set http = CreateObject("WinHttp.WinHttpRequest.5.1")
    http.SetTimeouts 400, 400, 400, 400
    http.Open "GET", "http://127.0.0.1:8000/api/health", False
    http.Send
    IsServerRunning = (Err.Number = 0 And http.Status = 200)
    On Error GoTo 0
End Function

If Not IsServerRunning() Then
    WshShell.Run """" & appDir & "\.venv\Scripts\pythonw.exe"" """ & appDir & "\app.py""", 0, False
    WScript.Sleep 1200
End If

WshShell.Run "http://127.0.0.1:8000", 1, False
