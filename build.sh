#!/bin/zsh
# Dựng Dock Studio.app vào ~/Library/Caches/ben-build. Thêm "install" để chép vào /Applications.
# FAST="-Onone -j8" ./build.sh: dựng nhanh để xem hình, không dùng để cài.
set -e
cd "${0:A:h}"
# Không có Xcode thì dùng Command Line Tools với SDK 26: SDK 27 cần plugin macro chỉ có trong Xcode.
if [[ ! -d ${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}/Platforms/MacOSX.platform && ! -d /Applications/Xcode.app ]]; then
  export DEVELOPER_DIR=/Library/Developer/CommandLineTools
  sdks=($DEVELOPER_DIR/SDKs/MacOSX26*.sdk(Nn)); SDK=${SDK:-$sdks[-1]}
  [[ -d $SDK ]] || { echo "Cần Xcode 26 trở lên, hoặc Command Line Tools có SDK macOS 26."; exit 1 }
fi
export DEVELOPER_DIR=${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}
SDK=${SDK:-$DEVELOPER_DIR/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk}
OUT=~/Library/Caches/ben-build; mkdir -p $OUT
APP="$OUT/Dock Studio.app"
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
# Một gói cho cả hai loại chip. Phần chip Apple từ macOS 14; phần Intel từ macOS 12.3, dùng bộ thay thế trong Observe.swift và OldViews.swift (cờ OLDOS).
# ARCHS=arm64 để dựng nhanh một loại.
MIN=12.3; parts=(); jobs=()
for a in ${=ARCHS:-arm64 x86_64}; do
  if [[ $a == arm64 ]]; then t=(-target arm64-apple-macos14.0); else t=(-target x86_64-apple-macos$MIN -D OLDOS); fi
  xcrun swiftc -sdk $SDK $t -module-name Ben -swift-version 5 ${=FAST:--O -wmo} -parse-as-library Sources/*.swift -o "$OUT/Ben-$a" & jobs+=($!); parts+=("$OUT/Ben-$a")
done
for j in $jobs; do wait $j; done
xcrun lipo -create $parts -output "$APP/Contents/MacOS/Ben"; rm -f $parts
cat > "$APP/Contents/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>app.dockstudio.mac</string>
<key>CFBundleName</key><string>Dock Studio</string>
<key>CFBundleDisplayName</key><string>Dock Studio</string>
<key>CFBundleExecutable</key><string>Ben</string>
<key>CFBundleIconFile</key><string>AppIcon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>1.3.2</string>
<key>CFBundleVersion</key><string>20</string>
<key>CFBundleDevelopmentRegion</key><string>vi</string>
<key>LSMinimumSystemVersion</key><string>$MIN</string>
<key>LSMinimumSystemVersionByArchitecture</key><dict><key>arm64</key><string>14.0</string><key>x86_64</key><string>$MIN</string></dict>
<key>LSUIElement</key><true/>
<key>NSHighResolutionCapable</key><true/>
<key>NSAppleEventsUsageDescription</key><string>Dock Studio cần quyền này để xem bài đang phát, điều khiển trình phát và dọn Thùng rác.</string>
<key>NSMicrophoneUsageDescription</key><string>Dock Studio dùng micro khi bạn bấm ghi âm hoặc quay video kèm micro.</string>
<key>NSCalendarsFullAccessUsageDescription</key><string>Dock Studio hiện sự kiện kế tiếp của bạn trên dock.</string>
<key>NSDownloadsFolderUsageDescription</key><string>Dock Studio hiện các tệp mới nhất trong thư mục này.</string>
<key>NSDocumentsFolderUsageDescription</key><string>Dock Studio hiện các tệp mới nhất trong thư mục này.</string>
<key>NSDesktopFolderUsageDescription</key><string>Dock Studio hiện các tệp mới nhất trong thư mục này.</string>
</dict></plist>
P
if [[ ! -f $OUT/AppIcon.icns || Sources/App.swift -nt $OUT/AppIcon.icns ]]; then
  "$APP/Contents/MacOS/Ben" --icon $OUT/icon.png
  rm -rf $OUT/i.iconset; mkdir -p $OUT/i.iconset
  for s in 16 32 128 256 512; do
    sips -z $s $s $OUT/icon.png --out $OUT/i.iconset/icon_${s}x${s}.png >/dev/null
    sips -z $((s*2)) $((s*2)) $OUT/icon.png --out $OUT/i.iconset/icon_${s}x${s}@2x.png >/dev/null
  done
  iconutil -c icns $OUT/i.iconset -o $OUT/AppIcon.icns; rm -rf $OUT/i.iconset
fi
cp $OUT/AppIcon.icns "$APP/Contents/Resources/"
cp Assets/shortcut/nhap-ghi-am.shortcut "$APP/Contents/Resources/"; cp -R Assets/pets "$APP/Contents/Resources/"; cp -R Assets/cast "$APP/Contents/Resources/"; cp -R Assets/widgets "$APP/Contents/Resources/"; cp Assets/fluent/LICENSE.txt "$APP/Contents/Resources/pets/LICENSE-fluent-emoji.txt"
# Phần đọc bài đang phát, do /usr/bin/perl nạp nên phải có cả arm64e.
xcrun clang -fobjc-arc -O2 -dynamiclib -isysroot $SDK -arch arm64 -arch arm64e -arch x86_64 -mmacosx-version-min=$MIN -framework Foundation Helper/dang-phat.m -o "$APP/Contents/Resources/dang-phat.dylib"
/usr/bin/xattr -cr "$APP"
# Ký bằng chứng chỉ có sẵn thì quyền đã cấp (Trợ năng, quay màn hình, micro) còn nguyên sau mỗi lần cài.
ID=${SIGN_ID:-$(security find-identity -v -p codesigning | awk '/Apple Development/ {print $2; exit}')}
codesign --force --timestamp=none --sign "${ID:--}" "$APP/Contents/Resources/dang-phat.dylib"
codesign --force --timestamp=none --sign "${ID:--}" "$APP"
echo "Xong: $APP"
if [[ $1 == install ]]; then
  pkill -f '^/Applications/.*MacOS/Ben$' || true   # Dock Studio tự trả Dock rồi thoát
  sleep 3; D="/Applications/Dock Studio.app"; rm -rf "$D"; ditto "$APP" "$D"; open "$D"
  echo "Đã cài vào /Applications/Dock Studio.app"
fi
