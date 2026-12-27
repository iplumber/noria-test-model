set -eu
sed '/ static func run() async throws {/,$d' Audit.swift > Clean.swift
cat >> Clean.swift <<'SW'
 static func run() async throws {
  let p=w.appendingPathComponent("pristine/network.enp")
  let a=try await load(p)
  let original=try Data(contentsOf:p)
  let ts=URL(fileURLWithPath:p.path+"-ts")
  let data=try Data(contentsOf:ts)
  print("initial",a.hasUnsavedChanges,a.archivedHydraulicResultsAvailable)
  a.beginRuntimeParameterPreview(path:w.appendingPathComponent("data/L2/high-15000/runtime.inc").path)
  a.selectRuntimeParameterItems(mode:.allValid)
  a.selectRuntimeParameterItems(mode:.overwriteConflicts)
  let r=a.confirmRuntimeParameterImport()
  print(r,"edited",a.hasUnsavedChanges,"archived",a.archivedHydraulicResultsAvailable,"message",a.errorMessage ?? "none")
  guard !a.hasUnsavedChanges,r.unchanged,r.same==37,original == (try Data(contentsOf:p)),data == (try Data(contentsOf:ts)) else { throw failure("clean repeat") }
  print("ENP & TS byte-identical")
  a.enpDatabase?.close()
 }
}
SW
sh compile.sh Clean
mkdir pristine
cp recheck/L2-high/network.enp* pristine/
./Clean > clean.log
