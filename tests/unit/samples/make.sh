#!/bin/bash
# Makes the small Windows files the tests look at. They are kept in the repository, so this only has to run again to change them.
# Needs: mingw-w64 nsis wixl osslsigncode openssl wine xvfb python3-pil. Run it in an empty folder; the results end up in ./files.
set -e
mkdir -p work; cd work
cat > app.c <<'C'
#include <windows.h>
#include <stdio.h>
int WINAPI WinMain(HINSTANCE a, HINSTANCE b, LPSTR line, int s) {
  FILE *f = fopen("C:\\ran.txt", "a"); if (f) { fprintf(f, "%s|%s\n", APP, line); fclose(f); }
  return 0;
}
C
python3 - <<'P'
from PIL import Image, ImageDraw
im = Image.new("RGBA", (256, 256), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.ellipse((10, 10, 246, 246), fill=(40, 120, 220, 255)); d.rectangle((100, 60, 156, 196), fill=(255, 255, 255, 255))
im.save("app.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
P
res() { # name company description version
cat > "$1.rc" <<R
1 ICON "app.ico"
1 VERSIONINFO
FILEVERSION 2,4,1,0
PRODUCTVERSION 2,4,1,0
BEGIN
 BLOCK "StringFileInfo" BEGIN BLOCK "040904b0" BEGIN
  VALUE "CompanyName", "$2"
  VALUE "FileDescription", "$3"
  VALUE "ProductName", "$4"
  VALUE "ProductVersion", "2.4.1"
 END END
 BLOCK "VarFileInfo" BEGIN VALUE "Translation", 0x409, 1200 END
END
R
}
res plain "Paper Boat Ltd" "Paper Boat editor" "Paper Boat"
x86_64-w64-mingw32-windres plain.rc plain.res -O coff
x86_64-w64-mingw32-gcc -DAPP='"plain"' -s -Os -mwindows app.c plain.res -o "PaperBoat-2.4.1-x64.exe"
i686-w64-mingw32-gcc -DAPP='"noinfo"' -s -Os -mwindows app.c -o noinfo.exe
x86_64-w64-mingw32-gcc -DAPP='"game"' -s -Os -mwindows app.c plain.res -o Racer.exe -ld3d11
cat > setup.nsi <<'N'
Unicode true
Name "Paper Boat"
OutFile "PaperBoat-Setup-2.4.1.exe"
InstallDir "$PROGRAMFILES64\Paper Boat"
RequestExecutionLevel admin
VIProductVersion "2.4.1.0"
VIAddVersionKey "ProductName" "Paper Boat Setup"
VIAddVersionKey "CompanyName" "Paper Boat Ltd"
VIAddVersionKey "FileDescription" "Paper Boat Installer"
VIAddVersionKey "FileVersion" "2.4.1"
VIAddVersionKey "LegalCopyright" "x"
Section
 SetOutPath "$INSTDIR"
 File "/oname=PaperBoat.exe" "PaperBoat-2.4.1-x64.exe"
 WriteUninstaller "$INSTDIR\uninstall.exe"
 CreateDirectory "$SMPROGRAMS\Paper Boat"
 CreateShortcut "$SMPROGRAMS\Paper Boat\Paper Boat.lnk" "$INSTDIR\PaperBoat.exe" "" "$INSTDIR\PaperBoat.exe" 0
 CreateShortcut "$SMPROGRAMS\Paper Boat\Paper Boat (safe mode).lnk" "$INSTDIR\PaperBoat.exe" '--safe "two words"'
 CreateShortcut "$SMPROGRAMS\Paper Boat\Uninstall Paper Boat.lnk" "$INSTDIR\uninstall.exe"
 CreateShortcut "$DESKTOP\Paper Boat.lnk" "$INSTDIR\PaperBoat.exe"
SectionEnd
Section "Uninstall"
SectionEnd
N
makensis -V1 setup.nsi
cat > pkg.wxs <<'W'
<?xml version="1.0"?>
<Wix xmlns="http://schemas.microsoft.com/wix/2006/wi">
 <Product Id="*" Name="Boat Tools" Language="1033" Version="3.1.0" Manufacturer="Paper Boat Ltd" UpgradeCode="11111111-2222-3333-4444-555555555555">
  <Package InstallerVersion="200" Compressed="yes" InstallScope="perMachine"/>
  <Media Id="1" Cabinet="a.cab" EmbedCab="yes"/>
  <Directory Id="TARGETDIR" Name="SourceDir"><Directory Id="ProgramFilesFolder"><Directory Id="INSTALLDIR" Name="Boat Tools">
   <Component Id="C1" Guid="11111111-2222-3333-4444-555555555556"><File Id="F1" Source="noinfo.exe" KeyPath="yes"/></Component></Directory></Directory></Directory>
  <Feature Id="A" Level="1"><ComponentRef Id="C1"/></Feature>
 </Product>
</Wix>
W
wixl -o "Boat Tools.msi" pkg.wxs
# signing: a root of our own, a code-signing certificate from it, and one nobody knows
openssl req -x509 -newkey rsa:2048 -nodes -keyout root.key -out root.pem -days 3650 -subj "/C=US/O=Test Roots/CN=Test Code Root" 2>/dev/null
for who in good stranger; do
 openssl req -newkey rsa:2048 -nodes -keyout $who.key -out $who.csr -subj "/C=US/O=Paper Boat, Inc./CN=Paper Boat, Inc." 2>/dev/null
 printf 'extendedKeyUsage=codeSigning\nkeyUsage=digitalSignature\nbasicConstraints=CA:FALSE\n' > ext
 if [ $who = good ]; then openssl x509 -req -in $who.csr -CA root.pem -CAkey root.key -CAcreateserial -out $who.pem -days 3000 -extfile ext 2>/dev/null
 else openssl x509 -req -in $who.csr -signkey $who.key -out $who.pem -days 3000 -extfile ext 2>/dev/null; fi
 osslsigncode sign -certs $who.pem -key $who.key -h sha256 -in PaperBoat-Setup-2.4.1.exe -out signed-$who.exe >/dev/null
done
osslsigncode sign -certs good.pem -key good.key -h sha256 -in "Boat Tools.msi" -out signed.msi >/dev/null
python3 - <<'P'
raw = bytearray(open("signed-good.exe", "rb").read()); raw[0x600] ^= 0xFF; open("signed-changed.exe", "wb").write(raw)
open("dos.exe", "wb").write(b"MZ" + b"\x90\0" + b"\0" * 56 + b"\0\0\0\0" + b"\xCD\x20" * 50)
open("broken.exe", "wb").write(b"<html>Not found</html>")
open("half.exe", "wb").write(open("PaperBoat-Setup-2.4.1.exe", "rb").read()[:300])
P
printf '@echo off\r\necho hi> C:\\ran-bat.txt\r\n' > hello.bat
mkdir -p ../files
cp -f *.exe *.msi *.bat root.pem app.ico ../files/
export WINEPREFIX=$PWD/pfx WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml=" HOME=$PWD
timeout 100 xvfb-run -a wine PaperBoat-Setup-2.4.1.exe /S 2>/dev/null || true
wineserver -w || true
find pfx/drive_c -name '*.lnk' | head; mkdir -p ../files/links; find pfx/drive_c -iname '*boat*.lnk' -exec cp {} ../files/links/ \;
ls -la ../files ../files/links
