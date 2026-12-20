; 安装包（Inno Setup 7）。由 packaging/build.py 调用，Version 和 Source 从命令行传入。存成带 BOM 的 UTF-8。
; - 只装给当前用户，不要管理员权限。
; - 快捷方式写和 app/window.py 相同的 AppUserModelID，否则固定到任务栏后会出现两个图标。
; - 卸载默认保留使用者的数据（设置、牌谱记录、权重、组件），问过才删。

#ifndef Version
  #error 请用 packaging/build.py 生成
#endif

[Setup]
AppId={{5B0E6C1D-8E0B-4C3A-9E57-2F4D1A7C9B36}
AppName={cm:App}
AppVersion={#Version}
AppVerName={cm:App} {#Version}
AppPublisher=WhyDiscard
VersionInfoVersion={#Version}
VersionInfoProductName=WhyDiscard
VersionInfoDescription=WhyDiscard Setup
DefaultDirName={localappdata}\Programs\WhyDiscard
DisableProgramGroupPage=yes
DisableDirPage=no
DisableWelcomePage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputBaseFilename=WhyDiscard-{#Version}-setup
SetupIconFile={#SourcePath}\..\app\web\icon.ico
WizardSmallImageFile={#SourcePath}\..\docs\images\icon-512.png
UninstallDisplayIcon={app}\WhyDiscard.exe
UninstallDisplayName={cm:App}
WizardStyle=modern dynamic
WizardImageFile={#Wizard}\wizard-100.png,{#Wizard}\wizard-150.png,{#Wizard}\wizard-200.png
WizardImageFileDynamicDark={#Wizard}\wizard-100.png,{#Wizard}\wizard-150.png,{#Wizard}\wizard-200.png
WizardImageBackColor=#e6eee9
WizardImageBackColorDynamicDark=#1b211e
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
LZMANumBlockThreads=4
ShowLanguageDialog=yes
; 软件开着时提示先关掉。标记由 launcher.c 创建
AppMutex=WhyDiscardRunning
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "zh"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"

[CustomMessages]
zh.App=为何切
en.App=WhyDiscard
ja.App=なぜ切る
zh.Comment=日麻赛后复盘
en.Comment=Riichi mahjong post-game review
ja.Comment=麻雀の対局後の検討
zh.DeleteData=要把你的数据也一起删除吗？%n%n%1%n%n里面有设置、分析过的牌谱、下载的 AI 权重和组件。删除后找不回来。选“否”会保留，以后重新安装还能接着用。
en.DeleteData=Delete your data as well?%n%n%1%n%nIt contains your settings, analyzed games, downloaded AI weights and components. This cannot be undone. Choose No to keep it for a later reinstall.
ja.DeleteData=あなたのデータも削除しますか？%n%n%1%n%n設定、解析した牌譜、ダウンロードした AI の重みとコンポーネントが入っています。削除すると元に戻せません。「いいえ」を選ぶと残り、再インストール後も使えます。

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; 升级时先清掉旧版的程序文件，免得新旧混在一起。只在确认是本软件的文件夹时才删
Type: filesandordirs; Name: "{app}\app"; Check: Ours
Type: filesandordirs; Name: "{app}\lib"; Check: Ours
Type: filesandordirs; Name: "{app}\python"; Check: Ours
Type: filesandordirs; Name: "{app}\prototype"; Check: Ours
Type: filesandordirs; Name: "{app}\vendor"; Check: Ours
Type: filesandordirs; Name: "{app}\node"; Check: Ours
Type: filesandordirs; Name: "{app}\userscript"; Check: Ours
Type: filesandordirs; Name: "{app}\licenses"; Check: Ours

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{cm:App}"; Filename: "{app}\WhyDiscard.exe"; Comment: "{cm:Comment}"; AppUserModelID: "WhyDiscard"
Name: "{autodesktop}\{cm:App}"; Filename: "{app}\WhyDiscard.exe"; Comment: "{cm:Comment}"; AppUserModelID: "WhyDiscard"; Tasks: desktopicon

[Run]
Filename: "{app}\WhyDiscard.exe"; Description: "{cm:LaunchProgram,{cm:App}}"; Flags: nowait postinstall skipifsilent

[Code]
function Ours: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\packaged.json')) and FileExists(ExpandConstant('{app}\WhyDiscard.exe'));
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Data: String;
begin
  if (Step <> usPostUninstall) or UninstallSilent then
    Exit;
  Data := GetEnv('USERPROFILE') + '\.nazekiru';
  if (GetEnv('USERPROFILE') <> '') and DirExists(Data) then
    if MsgBox(FmtMessage(CustomMessage('DeleteData'), [Data]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(Data, True, True, True);
end;
