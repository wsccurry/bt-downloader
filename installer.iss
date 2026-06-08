; BT Downloader - Inno Setup Installer Script
; Usage: iscc /DAppVersion=x.x.x installer.iss

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{B7D2F3E1-5A6C-4D8F-9E3B-1C2A4F6D8E0A}
AppName=BT Downloader
AppVersion={#AppVersion}
AppPublisher=BT Downloader
AppPublisherURL=https://github.com/user/bt-downloader
AppSupportURL=https://github.com/user/bt-downloader/issues
DefaultDirName={autopf}\BT Downloader
DefaultGroupName=BT Downloader
AllowNoIcons=yes
OutputDir=output
OutputBaseFilename=BT-Downloader-Setup-{#AppVersion}
SetupIconFile=app.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog commandline
MinVersion=10.0
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\BT-Downloader.exe
UninstallDisplayName=BT Downloader

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startupicon"; Description: "Auto-start with Windows"; GroupDescription: "Options:"; Flags: unchecked

[Files]
Source: "dist\BT-Downloader\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\BT Downloader"; Filename: "{app}\BT-Downloader.exe"
Name: "{group}\Uninstall BT Downloader"; Filename: "{uninstallexe}"
Name: "{autodesktop}\BT Downloader"; Filename: "{app}\BT-Downloader.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; \
    ValueType: string; ValueName: "BTDownloader"; \
    ValueData: """{app}\BT-Downloader.exe"""; \
    Flags: uninsdeletevalue; Tasks: startupicon

[Run]
Filename: "{app}\BT-Downloader.exe"; Description: "{cm:LaunchProgram,BT Downloader}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
