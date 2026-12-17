Option Explicit
Dim shell
Set shell = CreateObject("WScript.Shell")
shell.CurrentDirectory = "D:\AI_Assistant"
shell.Run """D:\AI_Assistant\.venv\Scripts\pythonw.exe"" ""D:\AI_Assistant\jarvis_reader.pyw""", 0, False
