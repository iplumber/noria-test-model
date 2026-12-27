cat Audit.in > Audit.swift
echo 'extension AppState {' >> Audit.swift
sed -n '/    private func makeEpanet22ExportContext/,/    private func presentEpanet22ExportAlert/{ /private func presentEpanet22ExportAlert/d; /func _testCollectEpanet22Vertices/,/^    }/d; s/private func makeEpanet22ExportContext/func makeEpanet22ExportContext/; p; }' /Users/iamxp/xcode-cursor/epanet3-macos-ios/EPANET3App/EPANET3App/AppState+Epanet22Export.swift >> Audit.swift
echo '}' >> Audit.swift
sh compile.sh Audit
