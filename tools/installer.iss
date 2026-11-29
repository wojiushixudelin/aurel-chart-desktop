[Setup]
AppId={{9E22C7DC-3025-475E-91A5-44F09647B133}
AppName=AUREL Chart
AppVersion=0.1.0
AppPublisher=AUREL Chart contributors
AppPublisherURL=https://github.com/wojiushixudelin/aurel-chart-desktop
DefaultDirName={localappdata}\Programs\AUREL Chart
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\build\installer
OutputBaseFilename=AUREL-Chart-0.1.0-dev-unsigned-x64
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\desktop\icon.ico
UninstallDisplayIcon={app}\AurelChart.exe
LicenseFile=..\LICENSE
[Files]
Source: "..\build\dist\AurelChart\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: checkedonce
[Icons]
Name: "{autoprograms}\AUREL Chart"; Filename: "{app}\AurelChart.exe"
Name: "{autodesktop}\AUREL Chart"; Filename: "{app}\AurelChart.exe"; Tasks: desktopicon
