import Foundation

@main
struct ImportCheck {
    typealias CSV = ScadaCSVImporter

    static func main() throws {
        let folders = Array(CommandLine.arguments.dropFirst())
        // Each worker owns its parser, date formatter and readback ledger.
        DispatchQueue.concurrentPerform(iterations: min(4, folders.count)) { worker in
            for i in stride(from: worker, to: folders.count, by: 4) {
                do { try check(folders[i]) }
                catch { fatalError("\(folders[i]): \(error)") }
            }
        }
    }

    static func check(_ path: String) throws {
        let dir = URL(fileURLWithPath: path, isDirectory: true)
        let name = dir.lastPathComponent
        let inp = dir.appendingPathComponent("BaguaTown-\(name).inp")
        let mapping = try ScadaMappingConfiguration.load(from: ScadaMappingConfiguration.defaultURL(forInpURL: inp))
        let catalog = try CSV.loadDeviceCatalog(
            flowDeviceURL: dir.appendingPathComponent(mapping.flowDeviceCSVFileName!),
            pressureDeviceURL: dir.appendingPathComponent(mapping.pressureDeviceCSVFileName!))
        let ledger = try String(contentsOf: dir.appendingPathExtension("csv"), encoding: .utf8)
        var expected = [String: [String]]()
        for line in ledger.split(separator: "\n") {
            let fields = CSV.parseCSVLine(String(line))
            expected[fields[0] + ":" + fields[1]] = fields
        }
        let start = ISO8601DateFormatter().date(from: "2026-12-14T00:00:00+08:00")!
        for kind in [ScadaDeviceKind.pressure, .flow] {
            let url = dir.appendingPathComponent("\(kind.rawValue)-series.csv")
            let headers = try CSV.timeSeriesCSVHeaders(url: url)
            let selection = CSV.suggestedTimeSeriesColumnSelection(headers: headers, kind: kind)
            let samples = try CSV.loadTimeSeries(url: url, mapping: selection.mapping!, kind: kind)
            let devices = kind == .pressure ? catalog.pressureByDeviceId : catalog.flowByDeviceId
            precondition(Set(samples.map(\.scadaID)) == Set(devices.keys))
            for row in samples {
                let d = devices[row.scadaID]!
                let seconds = row.time.timeIntervalSince(start)
                let e = expected.removeValue(forKey: "\(d.id):\(Int(seconds))")!
                precondition(seconds == Double(e[1])! && d.kind == kind && row.scadaType == kind.rawValue)
                precondition(row.value == Double(e[2])!)
                precondition(abs(d.calibratedValue(row.value) - Double(e[3])!) < 0.000001)
                if kind == .pressure {
                    precondition(d.mountHeightMeters == Double(e[4]) && d.deviceElevationMeters != nil)
                    precondition(d.resolvedEpanetNodeId(mapping: mapping) == e[5])
                } else {
                    precondition(d.resolvedEpanetLinkId(mapping: mapping) == e[5])
                }
            }
        }
        precondition(expected.isEmpty)
        print(name, "PASS")
    }
}
