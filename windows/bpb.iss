; Inno Setup script for BPB's Windows installer (Inno Setup 6.3 or newer).
; build.ps1 passes AppVersion, SourceDir and OutputDir.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\build\windows\dist\BPB"
#endif
#ifndef OutputDir
  #define OutputDir "out"
#endif

[Setup]
AppId={{8C1F4A2E-5B7D-4E3A-9F61-2D7C8B4E6A13}
AppName=BPB
AppVersion={#AppVersion}
AppVerName=BPB {#AppVersion}
AppPublisher=BPB
; Installs for the current user without asking for admin rights (in
; %LOCALAPPDATA%\Programs); people can still choose an install for everyone.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\BPB
DisableDirPage=auto
DefaultGroupName=BPB
DisableProgramGroupPage=yes
OutputDir={#OutputDir}
OutputBaseFilename=BPB-{#AppVersion}-windows-setup
SetupIconFile=bpb.ico
UninstallDisplayIcon={app}\BPB.exe
UninstallDisplayName=BPB
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\BPB"; Filename: "{app}\BPB.exe"
Name: "{autodesktop}\BPB"; Filename: "{app}\BPB.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\BPB.exe"; Description: "{cm:LaunchProgram,BPB}"; Flags: nowait postinstall skipifsilent
