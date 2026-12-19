; Bo cai 9Office_Setup.exe: goi file .msi (tao boi LibreOffice) trong mot trinh cai tieng Viet.
; scripts/build.sh tu goi:  ISCC /DMsiFile=... /DAppVersion=... 9Office_Setup.iss
; Dung duoc voi Inno Setup 6.3 tro len va Inno Setup 7.

#ifndef MsiFile
  #error Thieu /DMsiFile=duong-dan-file.msi
#endif
#ifndef AppVersion
  #define AppVersion "0.0.0.0"
#endif
#ifndef AppName
  #define AppName "9Office"
#endif
#ifndef OutName
  #define OutName "9Office_Setup"
#endif
#ifndef UiLangs
  #define UiLangs "en_US,vi"
#endif

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Ngoc My Kim
AppPublisherURL=https://9pos.vn
VersionInfoVersion={#AppVersion}
VersionInfoCompany=Ngoc My Kim
VersionInfoDescription={#AppName} Setup
CreateAppDir=no
DisableProgramGroupPage=yes
Uninstallable=no
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputBaseFilename={#OutName}
SetupIconFile=..\branding\installer\setup.ico
WizardImageFile=..\branding\installer\wizard.bmp
WizardSmallImageFile=..\branding\installer\wizard-small.bmp
WizardStyle=modern
; file .msi da nen san, nen lai chi ton thoi gian
Compression=none
ShowLanguageDialog=no
LanguageDetectionMethod=none

[Languages]
Name: "vi"; MessagesFile: "languages\Vietnamese.isl"

[Messages]
vi.WelcomeLabel2=Trình cài đặt sẽ cài [name/ver] — bộ ứng dụng văn phòng (văn bản, bảng tính, trình chiếu) — lên máy tính của bạn.%n%nNên đóng các ứng dụng khác trước khi tiếp tục.
vi.FinishedLabelNoIcons=Đã cài xong [name]. Mở 9Office Writer, Calc hoặc Impress từ menu Start.

[Files]
Source: "{#MsiFile}"; DestDir: "{tmp}"; DestName: "9Office.msi"; Flags: deleteafterinstall nocompression

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  Params: String;
begin
  if CurStep = ssPostInstall then
  begin
    WizardForm.StatusLabel.Caption := 'Đang cài 9Office, vui lòng chờ...';
    Params := '/i "' + ExpandConstant('{tmp}\9Office.msi') + '" /passive /norestart UI_LANGS={#UiLangs}';
    if not Exec(ExpandConstant('{sys}\msiexec.exe'), Params, '', SW_SHOW, ewWaitUntilTerminated, ResultCode) then
      MsgBox('Không chạy được msiexec.exe.', mbError, MB_OK)
    else if ResultCode = 3010 then
      MsgBox('Đã cài xong. Cần khởi động lại máy để hoàn tất.', mbInformation, MB_OK)
    else if (ResultCode <> 0) and (ResultCode <> 1602) then
      MsgBox('Cài đặt không thành công (mã lỗi ' + IntToStr(ResultCode) + ').', mbError, MB_OK);
  end;
end;
