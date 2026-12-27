set -eu
prod=/Users/iamxp/Library/Developer/Xcode/DerivedData/EPANET3Xcode-djmlftinmuldxsevlnxozncjvymv/Build/Products/Debug
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
xcrun swiftc -parse-as-library -target arm64-apple-macosx14.0 -I "$prod" "$1.swift" "$prod"/*.o /Users/iamxp/xcode-cursor/epanet3-macos-ios/EPANET3App/build/libepanet22-arm64.a -lc++ -lsqlite3 -o "$1"
