import Foundation

@main
struct ImportCheck {
    typealias CSV = ScadaCSVImporter

    static func main() throws {
        for arg in CommandLine.arguments.dropFirst() {
            let dir = URL(fileURLWithPath: arg, isDirectory: true)
            let inp = dir.appendingPathComponent("BaguaTown-\(dir.lastPathComponent).inp")
            var nodes = Set<String>(), pipes = Set<String>(), section = ""
            for line in try String(contentsOf: inp, encoding: .utf8).split(separator: "\n") {
                if line.first == "[" { section = String(line); continue }
                guard let token = line.split(separator: " ").first else { continue }
                if section == "[JUNCTIONS]" { nodes.insert(String(token)) }
                if section == "[PIPES]" { pipes.insert(String(token)) }
            }
            let mapping = try ScadaMappingConfiguration.load(from: ScadaMappingConfiguration.defaultURL(forInpURL: inp))
            let catalog = try CSV.loadDeviceCatalog(
                flowDeviceURL: dir.appendingPathComponent(mapping.flowDeviceCSVFileName!),
                pressureDeviceURL: dir.appendingPathComponent(mapping.pressureDeviceCSVFileName!))
            let inventory = try String(contentsOf: dir.appendingPathComponent("devices.csv"), encoding: .utf8)
            let entries = inventory.split(separator: "\n").dropFirst().map { CSV.parseCSVLine(String($0)) }
            let expected = Dictionary(uniqueKeysWithValues: entries.map { ($0[0], $0) })
            precondition(expected.count == catalog.flowByDeviceId.count + catalog.pressureByDeviceId.count)
            let start = ISO8601DateFormatter().date(from: "2026-12-14T00:00:00+08:00")!
            for kind in [ScadaDeviceKind.pressure, .flow] {
                let url = dir.appendingPathComponent("\(kind.rawValue)-series.csv")
                let headers = try CSV.timeSeriesCSVHeaders(url: url)
                let selection = CSV.suggestedTimeSeriesColumnSelection(headers: headers, kind: kind)
                let samples = try CSV.loadTimeSeries(url: url, mapping: selection.mapping!, kind: kind)
                let devices = kind == .pressure ? catalog.pressureByDeviceId : catalog.flowByDeviceId
                let ids = kind == .pressure ? nodes : pipes
                let missing = CSV.unmatchedHostIds(rows: Array(devices.values), kind: kind,
                                                   mapping: mapping, projectContains: ids.contains)
                precondition(missing.isEmpty && !devices.isEmpty)
                var counts = [String: Int]()
                for row in samples {
                    let d = devices[row.scadaID]!
                    let info = expected[d.id]!
                    precondition(info[1] == d.model && info[2] == row.scadaType && d.kind == kind)
                    precondition(d.x!.isFinite && d.y!.isFinite && row.value.isFinite && d.calibratedValue(row.value) == row.value)
                    if kind == .pressure {
                        precondition(info[3] == "m" && d.deviceElevationMeters != nil && d.mountHeightMeters == 0)
                        precondition(d.resolvedEpanetNodeId(mapping: mapping) == d.model)
                    } else {
                        precondition(info[3] == "L/s" && Double(d.diameter)! > 0)
                        precondition(d.resolvedEpanetLinkId(mapping: mapping) == d.model)
                    }
                    let seconds = counts[d.id, default: 0] * Int(info[5])!
                    precondition(row.time.timeIntervalSince(start) == Double(seconds))
                    counts[d.id, default: 0] += 1
                }
                for id in devices.keys {
                    precondition(counts[id]! * Int(expected[id]![5])! == 86400)
                }
                print(dir.lastPathComponent, kind.rawValue, devices.count, samples.count, "PASS")
            }
        }
    }
}
