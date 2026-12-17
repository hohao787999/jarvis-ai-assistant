#define AppName "Jarvis"
#define AppVersion "1.0.2"
#define AppPublisher "Jarvis"
#define AppExeName "Jarvis.exe"
#ifndef BuildOutput
  #error Build using build_app.ps1 to supply a fresh BuildOutput
#endif

[Setup]
AppId={{9F0A9B23-4D2E-4D4B-8EEB-7A9A6B4A1C11}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\Jarvis
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\release
OutputBaseFilename=Jarvis-Setup-{#AppVersion}
SetupIconFile=..\ui\assets\jarvis.ico
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Tao shortcut tren Desktop"; GroupDescription: "Shortcut:"; Flags: unchecked
Name: "startup"; Description: "Khoi dong cung Windows"; GroupDescription: "Shortcut:"; Flags: unchecked

[Files]
Source: "{#BuildOutput}\Jarvis\Jarvis.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#BuildOutput}\Jarvis\_internal\*"; DestDir: "{app}\_internal"; Flags: recursesubdirs ignoreversion
Source: "{#BuildOutput}\Jarvis\config\settings.json"; DestDir: "{app}\config"; Flags: onlyifdoesntexist uninsneveruninstall

[Dirs]
Name: "{app}\config"
Name: "{app}\memory"
Name: "{app}\logs"
Name: "{app}\temp"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "JarvisPersonalAssistant"; ValueData: """{app}\{#AppExeName}"" --hidden"; Tasks: startup; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Mo {#AppName}"; Flags: nowait postinstall skipifsilent

