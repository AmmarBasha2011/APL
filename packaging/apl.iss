; Inno Setup script for the APL installer (Windows).
; Built by the build workflow:  iscc /DAppVersion=... /DSourceDir=... /DOutDir=... packaging\apl.iss
#define AppName "APL"
#ifndef AppVersion
  #define AppVersion "1.0.0-dev"
#endif

[Setup]
AppId={{6C3D1E0B-4A77-4F0E-9B52-0A1B2C3D4E5F}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Ammar Elkhateeb
AppPublisherURL=https://ammarbasha2011.github.io/APL/
AppSupportURL=https://github.com/AmmarBasha2011/APL
DefaultDirName={autopf}\APL
DefaultGroupName=APL
UninstallDisplayIcon={app}\icons\apl.ico
SetupIconFile={#SourceDir}\icons\apl.ico
OutputDir={#OutDir}
OutputBaseFilename=APL-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
; Per-user install: no administrator prompt, and PATH is the user's own.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ChangesEnvironment=yes
ChangesAssociations=yes
WizardStyle=modern
; Dark green wizard art with the Arabic text baked in (tools/make_installer_art.py).
WizardImageFile=art\wizard-100.bmp,art\wizard-150.bmp,art\wizard-200.bmp
WizardSmallImageFile=art\small-100.bmp,art\small-150.bmp,art\small-200.bmp
WizardImageBackColor=$0C1106
WizardImageAlphaFormat=none
UninstallDisplayName=APL - لغة عمار البرمجية
ArchitecturesInstallIn64BitMode=x64compatible

[Messages]
WelcomeLabel1=أهلاً بك في APL
WelcomeLabel2=هيتثبّت لغة APL (لغة عمار البرمجية) ومعاها بايثون خاص بيها وستة برامج: Terminal وREPL وLibraries وDocs وExamples وBenchmark. وبتتضاف apl وعمار على PATH.%n%nالمثبّت ده مش موقّع (مفيش شهادة توقيع كود)، فويندوز بيحذّرك. تقدر تتأكد من الملف اللي نزّلته قبل ما تكمّل: عمار تحقق-تنزيل <الملف> --بصمات SHA256SUMS.txt
FinishedHeadingLabel=APL اتثبّتت
FinishedLabelNoIcons=التثبيت خلص. افتح ترمنال جديد واكتب: عمار نسخة
ConfirmUninstall=هتتمسح APL من الجهاز (برامجك وملفاتك مش هتتأثر). تكمّل؟
UninstalledAll=APL اتمسحت من الجهاز.

[Tasks]
Name: "desktopicon"; Description: "أيقونة APL REPL على سطح المكتب"; Flags: unchecked
Name: "associate"; Description: "فتح ملفات .apl بـ APL"; Flags: checkedonce

[Files]
Source: "{#SourceDir}\apl.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SourceDir}\apl.exe"; DestDir: "{app}"; DestName: "عمار.exe"; Flags: ignoreversion
Source: "{#SourceDir}\apl-terminal.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SourceDir}\APL-Docs\*"; DestDir: "{app}\APL-Docs"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#SourceDir}\python\*"; DestDir: "{app}\python"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#SourceDir}\icons\*.ico"; DestDir: "{app}\icons"; Flags: ignoreversion

[Icons]
Name: "{group}\APL Terminal"; Filename: "{app}\apl.exe"; Parameters: "terminal"; IconFilename: "{app}\icons\terminal.ico"; Comment: "Command-line terminal for the system and APL"
Name: "{group}\APL REPL"; Filename: "{app}\apl.exe"; Parameters: "repl"; IconFilename: "{app}\icons\repl.ico"; Comment: "Try APL commands directly"
Name: "{group}\APL Libraries"; Filename: "{app}\apl.exe"; Parameters: "libraries"; IconFilename: "{app}\icons\libraries.ico"; Comment: "The libraries we maintain"
Name: "{group}\APL Docs"; Filename: "{app}\apl.exe"; Parameters: "docs"; IconFilename: "{app}\icons\docs.ico"; Comment: "Offline docs"
Name: "{group}\APL Examples"; Filename: "{app}\apl.exe"; Parameters: "examples"; IconFilename: "{app}\icons\examples.ico"; Comment: "Browse, copy and run examples"
Name: "{group}\APL Benchmark"; Filename: "{app}\apl.exe"; Parameters: "benchmark"; IconFilename: "{app}\icons\benchmark.ico"; Comment: "Speed benchmark"
Name: "{group}\APL Repair"; Filename: "{app}\apl.exe"; Parameters: "repair"; IconFilename: "{app}\icons\apl.ico"; Comment: "Check the install and fix problems"
Name: "{group}\APL Studio"; Filename: "{app}\apl.exe"; Parameters: "studio"; IconFilename: "{app}\icons\apl.ico"; Comment: "Code editor with one-click run"
Name: "{group}\APL Playground"; Filename: "{app}\apl.exe"; Parameters: "playground"; IconFilename: "{app}\icons\apl.ico"; Comment: "Type a line, see the result"
Name: "{group}\APL Debugger"; Filename: "{app}\apl.exe"; Parameters: "debugger"; IconFilename: "{app}\icons\apl.ico"; Comment: "Step through a program"
Name: "{group}\APL Packager"; Filename: "{app}\apl.exe"; Parameters: "packager"; IconFilename: "{app}\icons\apl.ico"; Comment: "Build a program into an executable"
Name: "{group}\APL Learn"; Filename: "{app}\apl.exe"; Parameters: "learn-app"; IconFilename: "{app}\icons\apl.ico"; Comment: "Lessons with runnable examples"
Name: "{group}\APL Projects"; Filename: "{app}\apl.exe"; Parameters: "projects"; IconFilename: "{app}\icons\apl.ico"; Comment: "Create and open projects"
Name: "{group}\APL Profiler"; Filename: "{app}\apl.exe"; Parameters: "profiler"; IconFilename: "{app}\icons\apl.ico"; Comment: "Which line is slow"
Name: "{group}\APL Formatter"; Filename: "{app}\apl.exe"; Parameters: "formatter"; IconFilename: "{app}\icons\apl.ico"; Comment: "Auto-format your code"
Name: "{group}\APL Tests"; Filename: "{app}\apl.exe"; Parameters: "tests"; IconFilename: "{app}\icons\apl.ico"; Comment: "Run your project tests"
Name: "{group}\APL Games"; Filename: "{app}\apl.exe"; Parameters: "games"; IconFilename: "{app}\icons\apl.ico"; Comment: "Games to learn from and edit"
Name: "{group}\APL Store"; Filename: "{app}\apl.exe"; Parameters: "store"; IconFilename: "{app}\icons\apl.ico"; Comment: "Libraries and ready projects"
Name: "{group}\APL Update"; Filename: "{app}\apl.exe"; Parameters: "update-app"; IconFilename: "{app}\icons\apl.ico"; Comment: "What is new and library updates"
Name: "{group}\Uninstall APL"; Filename: "{uninstallexe}"
Name: "{autodesktop}\APL REPL"; Filename: "{app}\apl.exe"; Parameters: "repl"; IconFilename: "{app}\icons\repl.ico"; Tasks: desktopicon

[Registry]
; PATH: add the install folder once.
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}"; Check: NeedsAddPath(ExpandConstant('{app}'))
; .apl files
Root: HKA; Subkey: "Software\Classes\.apl"; ValueType: string; ValueData: "APL.Program"; Flags: uninsdeletevalue; Tasks: associate
Root: HKA; Subkey: "Software\Classes\APL.Program"; ValueType: string; ValueData: "APL program"; Flags: uninsdeletekey; Tasks: associate
Root: HKA; Subkey: "Software\Classes\APL.Program\DefaultIcon"; ValueType: string; ValueData: "{app}\icons\apl.ico"; Tasks: associate
Root: HKA; Subkey: "Software\Classes\APL.Program\shell\open\command"; ValueType: string; ValueData: """{app}\apl.exe"" run ""%1"""; Tasks: associate

[Run]
Filename: "{app}\apl.exe"; Parameters: "repl"; Description: "تشغيل APL REPL"; Flags: postinstall nowait skipifsilent unchecked

[Code]
function NeedsAddPath(Param: string): Boolean;
var
  Existing: string;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', Existing) then
  begin
    Result := True;
    exit;
  end;
  Result := Pos(';' + Lowercase(Param) + ';', ';' + Lowercase(Existing) + ';') = 0;
end;

procedure RemoveFromPath(Param: string);
var
  Existing, Cleaned: string;
  P: Integer;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', Existing) then exit;
  Cleaned := ';' + Existing + ';';
  P := Pos(';' + Lowercase(Param) + ';', Lowercase(Cleaned));
  if P = 0 then exit;
  Delete(Cleaned, P, Length(Param) + 1);
  if (Length(Cleaned) > 0) and (Cleaned[1] = ';') then Delete(Cleaned, 1, 1);
  if (Length(Cleaned) > 0) and (Cleaned[Length(Cleaned)] = ';') then Delete(Cleaned, Length(Cleaned), 1);
  RegWriteExpandStringValue(HKCU, 'Environment', 'Path', Cleaned);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    RemoveFromPath(ExpandConstant('{app}'));
end;
