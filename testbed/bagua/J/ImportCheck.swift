import Foundation

@main
struct WeekImportCheck {
    typealias CSV = ScadaCSVImporter

    static func main() throws {
        let start = ISO8601DateFormatter().date(from: "2026-12-14T00:00:00+08:00")!
        for arg in CommandLine.arguments.dropFirst() {
            let folder = URL(fileURLWithPath: arg, isDirectory: true)
            let model = folder.appendingPathComponent("BaguaTown-\(folder.lastPathComponent).inp")
            let mapping = try ScadaMappingConfiguration.load(from: ScadaMappingConfiguration.defaultURL(forInpURL: model))
            let catalog = try CSV.loadDeviceCatalog(
                flowDeviceURL: folder.appendingPathComponent(mapping.flowDeviceCSVFileName!),
                pressureDeviceURL: folder.appendingPathComponent(mapping.pressureDeviceCSVFileName!))
            let raw = try String(contentsOf: folder.appendingPathComponent("devices.csv"), encoding: .utf8)
            let records = raw.split(separator: "\n").dropFirst().map { CSV.parseCSVLine(String($0)) }
            let index = Dictionary(uniqueKeysWithValues: records.map { ($0[0], $0) })
            let days = folder.deletingLastPathComponent().lastPathComponent == "exercise" ? 6 : 7
            precondition(index.count == catalog.flowByDeviceId.count + catalog.pressureByDeviceId.count)
            for kind in [ScadaDeviceKind.pressure, .flow] {
                let url = folder.appendingPathComponent("\(kind.rawValue)-series.csv")
                let headers = try CSV.timeSeriesCSVHeaders(url: url)
                let selection = CSV.suggestedTimeSeriesColumnSelection(headers: headers, kind: kind)
                let rows = try CSV.loadTimeSeries(url: url, mapping: selection.mapping!, kind: kind)
                let devices = kind == .pressure ? catalog.pressureByDeviceId : catalog.flowByDeviceId
                var counts = [String: Int]()
                for row in rows {
                    let device = devices[row.scadaID]!
                    let info = index[device.id]!
                    let host = kind == .pressure ? device.resolvedEpanetNodeId(mapping: mapping)
                                                 : device.resolvedEpanetLinkId(mapping: mapping)
                    precondition(host == info[1] && row.scadaType == info[2] && device.model == host)
                    precondition(row.value.isFinite && device.calibratedValue(row.value) == row.value)
                    let seconds = counts[device.id, default: 0] * Int(info[5])!
                    precondition(row.time.timeIntervalSince(start) == Double(seconds))
                    counts[device.id, default: 0] += 1
                }
                for id in devices.keys {
                    let expected = days == 6 && index[id]![4] == "holdout" ? 0 : days * 86400
                    precondition(counts[id, default: 0] * Int(index[id]![5])! == expected)
                }
                print(folder.lastPathComponent, days, "days", kind.rawValue, rows.count, "PASS")
            }
        }
    }
}
