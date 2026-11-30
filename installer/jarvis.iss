; Installer di Jarvis: per singolo utente, senza bisogno di amministratore
[Setup]
AppName=Jarvis
AppVersion={#Versione}
AppPublisher=Jarvis
DefaultDirName={localappdata}\Jarvis
DefaultGroupName=Jarvis
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Jarvis-Installa
Compression=lzma2/max
SolidCompression=yes
SetupIconFile=..\jarvis.ico
UninstallDisplayIcon={app}\app\jarvis.ico
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=yes

[Languages]
Name: "italiano"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "icona"; Description: "Crea un'icona sul desktop"; GroupDescription: "Icone:"
Name: "avvio"; Description: "Avvia Jarvis quando accendo il PC"; GroupDescription: "Avvio:"; Flags: unchecked

[Files]
Source: "..\dist\python\*"; DestDir: "{app}\python"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\dist\app\*"; DestDir: "{app}\app"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Jarvis"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app\app.py"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\jarvis.ico"
Name: "{autodesktop}\Jarvis"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app\app.py"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\jarvis.ico"; Tasks: icona
Name: "{userstartup}\Jarvis"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app\app.py"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\jarvis.ico"; Tasks: avvio

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app\app.py"""; WorkingDir: "{app}\app"; Description: "Avvia Jarvis"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\app"
