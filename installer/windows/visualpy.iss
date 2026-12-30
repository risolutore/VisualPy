; Installer of VisualPy Studio. Compiled by build.py, which passes the values below.
#ifndef AppVersion
  #error Run installer/windows/build.py instead of compiling this file directly
#endif

[Setup]
; Never change AppId: Windows uses it to recognise and update an existing installation
AppId={{52A5C1D5-3B7F-4C39-9C55-6E0C7D1B8E42}
AppName=VisualPy Studio
AppVersion={#AppVersion}
AppVerName=VisualPy Studio {#AppVersion}
AppPublisher=VisualPy
AppPublisherURL=https://github.com/risolutore/VisualPy
AppSupportURL=https://github.com/risolutore/VisualPy/issues
AppUpdatesURL=https://github.com/risolutore/VisualPy/releases
; Installed for the current user: no administrator password, and Python packages can be added later
PrivilegesRequired=lowest
DefaultDirName={autopf}\VisualPy
DisableProgramGroupPage=yes
LicenseFile={#AppDir}\LICENSE.txt
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir={#OutputDir}
OutputBaseFilename=VisualPy-{#AppVersion}-windows-x64-setup
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\VisualPy.exe
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
LZMANumBlockThreads=4
LZMAUseSeparateProcess=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; An update replaces the whole runtime: files of two Qt or Python versions must not mix
Type: filesandordirs; Name: "{app}\{#RuntimeDir}"

[Files]
Source: "{#AppDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; The Studio opens in Documents, so its file dialogs do not start in the installation folder
Name: "{autoprograms}\VisualPy Studio"; Filename: "{app}\VisualPy.exe"; WorkingDir: "{userdocs}"; AppUserModelID: "VisualPy.Studio"
Name: "{autodesktop}\VisualPy Studio"; Filename: "{app}\VisualPy.exe"; WorkingDir: "{userdocs}"; AppUserModelID: "VisualPy.Studio"; Tasks: desktopicon

[Run]
Filename: "{app}\VisualPy.exe"; WorkingDir: "{userdocs}"; Description: "{cm:LaunchProgram,VisualPy Studio}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Files that Python creates while the Studio is used
Type: filesandordirs; Name: "{app}\{#RuntimeDir}"
Type: filesandordirs; Name: "{app}\plugins"
