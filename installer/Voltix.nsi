; Voltix 安装包（NSIS 3 / MUI2）
; 生成：makensis /DAPP_VERSION=1.0.0 Voltix.nsi
; 产物：..\dist\Voltix-Setup-<版本>.exe

Unicode true
SetCompressor /SOLID lzma
SetCompressorDictSize 64
SetCompress force

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!include "nsDialogs.nsh"
!include "x64.nsh"

!define APP_NAME "Voltix"
!define APP_DISPLAY "Voltix 外设电量管家"
!define APP_EXE "Voltix.exe"
!define APP_PUBLISHER "Voltix"
!ifndef APP_VERSION
  !define APP_VERSION "1.0.0"
!endif
; 主程序目录，由构建脚本传入；默认用 dist\Voltix
!ifndef DIST_DIR
  !define DIST_DIR "..\dist\Voltix"
!endif

!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Voltix"
!define RUN_KEY "Software\Microsoft\Windows\CurrentVersion\Run"

Name "${APP_DISPLAY}"
OutFile "..\dist\Voltix-Setup-${APP_VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\Voltix"
InstallDirRegKey HKCU "Software\Voltix" "InstallDir"
RequestExecutionLevel user
BrandingText "${APP_DISPLAY} ${APP_VERSION}"
XPStyle on
ShowInstDetails nevershow
ShowUninstDetails nevershow

VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey "ProductName" "${APP_DISPLAY}"
VIAddVersionKey "CompanyName" "${APP_PUBLISHER}"
VIAddVersionKey "FileDescription" "Voltix 安装程序"
VIAddVersionKey "FileVersion" "${APP_VERSION}.0"
VIAddVersionKey "ProductVersion" "${APP_VERSION}.0"
VIAddVersionKey "LegalCopyright" "Copyright (C) 2026 Voltix"

; ---------------------------------------------------------------- 外观
!define MUI_ICON "..\assets\voltix.ico"
!define MUI_UNICON "..\assets\voltix.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "..\assets\wizard.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "..\assets\wizard.bmp"
!define MUI_ABORTWARNING

!define MUI_WELCOMEPAGE_TITLE "欢迎安装 ${APP_DISPLAY}"
!define MUI_WELCOMEPAGE_TEXT "这个向导会把 Voltix 安装到你的电脑。$\r$\n$\r$\nVoltix 常驻系统托盘，用数字显示鼠标、键盘、耳机等外设的剩余电量。它只读取电量相关的数据，不联网、不上传、不读取文件。$\r$\n$\r$\n点击「下一步」继续。"

!define MUI_LICENSEPAGE_TEXT_TOP "请阅读下面的使用许可与隐私说明。"
!define MUI_LICENSEPAGE_TEXT_BOTTOM "Voltix 只读取电池电量与设备名称，不访问文件、键盘、摄像头或网络。"
!define MUI_LICENSEPAGE_BUTTON "我接受，继续"

!define MUI_DIRECTORYPAGE_TEXT_TOP "Voltix 会安装到下面的文件夹。默认装在当前用户目录，安装与运行都不需要管理员权限。"

!define MUI_FINISHPAGE_TITLE "Voltix 已安装完成"
!define MUI_FINISHPAGE_TEXT "Voltix 现在可以从系统托盘启动。$\r$\n$\r$\n左键点击托盘图标查看各外设电量，右键可以刷新、打开设置或退出。$\r$\n如果托盘区没有直接显示图标，点任务栏右侧的 ^ 展开折叠区，把 Voltix 拖到任务栏即可常驻。$\r$\n卸载入口在「设置 → 应用 → 已安装的应用」里，也可以在设置的「数据与权限」页直接卸载。"
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "立即运行 Voltix"
!define MUI_FINISHPAGE_NOREBOOTSUPPORT

!define MUI_UNCONFIRMPAGE_TEXT_TOP "即将从这台电脑上卸载 ${APP_DISPLAY}。$\r$\n卸载前会先关闭正在运行的 Voltix，并移除程序文件、开始菜单与桌面快捷方式。"

; ---------------------------------------------------------------- 页面
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "LICENSE.txt"
!insertmacro MUI_PAGE_DIRECTORY
Page custom OptionsPageCreate OptionsPageLeave
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

UninstPage custom un.ConfirmPageCreate un.ConfirmPageLeave
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "SimpChinese"

; ---------------------------------------------------------------- 变量
Var DesktopCheck
Var AutostartCheck
Var KeepData
Var PrevVersion

; ---------------------------------------------------------------- 初始化
Function .onInit
  ; 仅支持 64 位 Windows 10 / 11
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Voltix 需要 64 位的 Windows 10 或 Windows 11。"
    Abort
  ${EndIf}

  StrCpy $DesktopCheck "1"
  StrCpy $AutostartCheck "1"
  StrCpy $KeepData "0"

  ReadRegStr $PrevVersion HKCU "${UNINST_KEY}" "DisplayVersion"
FunctionEnd

; ---------------------------------------------------------------- 安装选项页
Function OptionsPageCreate
  !insertmacro MUI_HEADER_TEXT "安装选项" "选择安装时要一并完成的事情。"

  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    Abort
  ${EndIf}

  ${If} $PrevVersion != ""
    ${NSD_CreateLabel} 0 0 100% 22u "检测到已安装的 Voltix $PrevVersion，将继续安装 ${APP_VERSION}，原有设置与电量历史会保留。"
    Pop $1
  ${Else}
    ${NSD_CreateLabel} 0 0 100% 22u "Voltix 会常驻系统托盘，只在需要时显示面板。"
    Pop $1
  ${EndIf}

  ${NSD_CreateCheckbox} 0 32u 100% 12u "创建桌面快捷方式"
  Pop $DesktopCheck
  ${NSD_Check} $DesktopCheck

  ${NSD_CreateCheckbox} 0 50u 100% 12u "开机时自动启动 Voltix（推荐）"
  Pop $AutostartCheck
  ${NSD_Check} $AutostartCheck

  ${NSD_CreateLabel} 0 72u 100% 28u "这两项以后都能改：开机自启在托盘右键菜单和设置页，桌面快捷方式直接删除即可。"
  Pop $2

  nsDialogs::Show
FunctionEnd

Function OptionsPageLeave
  ${NSD_GetState} $DesktopCheck $0
  StrCpy $DesktopCheck $0
  ${NSD_GetState} $AutostartCheck $1
  StrCpy $AutostartCheck $1
FunctionEnd

; ---------------------------------------------------------------- 关闭运行中的实例
Function CloseRunning
  IfFileExists "$INSTDIR\${APP_EXE}" 0 done
  DetailPrint "正在关闭已运行的 Voltix..."
  nsExec::ExecToLog '"$INSTDIR\${APP_EXE}" --quit'
  Sleep 1500
  nsExec::ExecToLog 'taskkill /F /IM ${APP_EXE}'
  Sleep 400
  done:
FunctionEnd

Function un.CloseRunning
  IfFileExists "$INSTDIR\${APP_EXE}" 0 done
  DetailPrint "正在关闭 Voltix..."
  nsExec::ExecToLog '"$INSTDIR\${APP_EXE}" --quit'
  Sleep 1500
  nsExec::ExecToLog 'taskkill /F /IM ${APP_EXE}'
  Sleep 400
  done:
FunctionEnd

; ---------------------------------------------------------------- 主安装段
Section "Voltix 主程序" SecMain
  SectionIn RO

  Call CloseRunning

  ; 同目录旧版本：静默卸载以清理旧文件（_?= 表示就地卸载，不复制到临时目录）
  ReadRegStr $1 HKCU "${UNINST_KEY}" "InstallLocation"
  ${If} $1 == "$INSTDIR"
    IfFileExists "$INSTDIR\uninstall.exe" 0 no_prev
      DetailPrint "正在移除旧版本..."
      ExecWait '"$INSTDIR\uninstall.exe" /S _?=$INSTDIR'
      Sleep 500
    no_prev:
  ${ElseIf} $1 != ""
    ; 之前装在别的目录：静默卸载旧版，避免两份程序同时存在
    IfFileExists "$1\uninstall.exe" 0 no_prev2
      DetailPrint "正在移除旧位置的 Voltix..."
      ExecWait '"$1\uninstall.exe" /S _?=$1'
      Sleep 500
    no_prev2:
  ${EndIf}

  SetOutPath "$INSTDIR"
  SetOverwrite on
  File /r "${DIST_DIR}\*.*"

  WriteUninstaller "$INSTDIR\uninstall.exe"

  ; 开始菜单
  CreateDirectory "$SMPROGRAMS\Voltix"
  CreateShortCut "$SMPROGRAMS\Voltix\Voltix.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
  CreateShortCut "$SMPROGRAMS\Voltix\卸载 Voltix.lnk" "$INSTDIR\uninstall.exe" "" "$INSTDIR\uninstall.exe" 0

  ; 桌面快捷方式（可选）
  ${If} $DesktopCheck == "1"
    CreateShortCut "$DESKTOP\Voltix.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
  ${Else}
    Delete "$DESKTOP\Voltix.lnk"
  ${EndIf}

  ; 开机自启（可选，写在当前用户 Run 项，程序设置页会同步显示为开启）
  ${If} $AutostartCheck == "1"
    WriteRegStr HKCU "${RUN_KEY}" "Voltix" '"$INSTDIR\${APP_EXE}"'
  ${Else}
    DeleteRegValue HKCU "${RUN_KEY}" "Voltix"
  ${EndIf}

  ; 程序信息
  WriteRegStr HKCU "Software\Voltix" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "Software\Voltix" "Version" "${APP_VERSION}"

  ; 应用列表（设置 → 应用 → 已安装的应用）
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "${APP_DISPLAY}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "${APP_PUBLISHER}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\${APP_EXE},0"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKCU "${UNINST_KEY}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
  WriteRegStr HKCU "${UNINST_KEY}" "Comments" "在系统托盘显示外设电量，只读取电量数据，不联网。"
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "EstimatedSize" 0x00000000

  ; 估算体积（KB），让应用列表显示正确大小
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "${UNINST_KEY}" "EstimatedSize" "$0"
SectionEnd

; ---------------------------------------------------------------- 卸载
; ---------------------------------------------------------------- 卸载确认页
Var UnKeepCheck

Function un.ConfirmPageCreate
  !insertmacro MUI_HEADER_TEXT "卸载 Voltix" "确认要从这台电脑上移除 Voltix 外设电量管家。"

  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    Abort
  ${EndIf}

  ${NSD_CreateLabel} 0 0 100% 42u "卸载前会先关闭正在运行的 Voltix，然后移除程序文件、开始菜单与桌面快捷方式。$\r$\n$\r$\n卸载完成后，这台电脑上不会留下后台进程或开机启动项。"
  Pop $1

  ${NSD_CreateCheckbox} 0 52u 100% 12u "同时删除设置与电量历史（%APPDATA%\Voltix）"
  Pop $UnKeepCheck
  ${NSD_Uncheck} $UnKeepCheck

  ${NSD_CreateLabel} 0 70u 100% 24u "不勾选则保留这些数据，以后重新安装 Voltix 还能接着用。"
  Pop $2

  nsDialogs::Show
FunctionEnd

Function un.ConfirmPageLeave
  ${NSD_GetState} $UnKeepCheck $0
  StrCpy $KeepData "1"
  ${If} $0 == "1"
    StrCpy $KeepData "0"
  ${EndIf}
FunctionEnd

Function un.onInit
  !insertmacro MUI_UNGETLANGUAGE
  StrCpy $KeepData "1"
  ReadRegStr $PrevVersion HKCU "${UNINST_KEY}" "DisplayVersion"
FunctionEnd

Section "Uninstall"
  Call un.CloseRunning

  ; 自启项
  DeleteRegValue HKCU "${RUN_KEY}" "Voltix"

  ; 快捷方式
  Delete "$DESKTOP\Voltix.lnk"
  Delete "$SMPROGRAMS\Voltix\Voltix.lnk"
  Delete "$SMPROGRAMS\Voltix\卸载 Voltix.lnk"
  RMDir "$SMPROGRAMS\Voltix"

  ; 程序文件
  RMDir /r "$INSTDIR\_internal"
  RMDir /r "$INSTDIR\_internalX"
  Delete "$INSTDIR\${APP_EXE}"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"

  ; 注册表
  DeleteRegKey HKCU "${UNINST_KEY}"
  DeleteRegKey HKCU "Software\Voltix"

  ; 用户数据
  ${If} $KeepData != "1"
    RMDir /r "$APPDATA\Voltix"
  ${Else}
    DetailPrint "已保留 %APPDATA%\Voltix 中的设置与历史。"
  ${EndIf}
SectionEnd
