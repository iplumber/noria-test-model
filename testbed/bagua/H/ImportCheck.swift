import Foundation

@main
struct ImportCheck {
    typealias CSV = WaterMeterCSVImportCore

    static func load(_ name: String, previous: [ENPMeterRecord] = []) throws -> [ENPMeterRecord] {
        let file = URL(fileURLWithPath: CommandLine.arguments[1]).appendingPathComponent(name)
        let (headers, rows) = try CSV.loadRowDicts(url: file)
        var mapping = CSV.suggestedMapping(csvHeaders: headers)
        mapping["ext.parentAssessmentMeterId"] = "母表编号"
        let groups = CSV.groupRows(rows, waterUseColumn: mapping["meterId"]!)
        let (report, meters, pending) = CSV.runImport(
            groupedByWaterUse: groups, mapping: mapping, projectEPSG: 32644, existingMeters: previous,
            policy: .overwrite, sourceFileName: name, pendingBaseline: WaterMeterCSVPendingDocument())
        precondition(report.errors.isEmpty && report.skipped == 0)
        if name == "pending.csv" {
            precondition(report.imported == 1 && report.pendingAdded == 2 && pending.items.count == 2)
            precondition(pending.items.filter { $0.reason == .missingCoordinates }.count == 1)
            let duplicates = pending.items.first { $0.reason == .duplicateCsvRows }!
            precondition(duplicates.sortedRows.count == 2 && duplicates.selectedRowIndex == 0)
            precondition(duplicates.sortedRows[0]["抄表时间"] == "2026-12-16 00:00:00")
            print(name, "PASS: 1 accepted, 2 pending, newest first")
            return meters
        }
        precondition(report.imported == rows.count && meters.count == rows.count && pending.items.isEmpty)
        var parents = [String: Int]()
        var subtotals = [String: Int]()
        var total = 0
        for meter in meters {
            let row = groups[meter.meterId]![0]
            let ext = meter.extended
            precondition(meter.nodeId == row["关联节点"] && meter.serialNo == row["水表钢号"])
            precondition(meter.x == Double(row["x"]!) && meter.y == Double(row["y"]!))
            precondition(meter.diameter == Double(row["口径"]!) && meter.meterType == row["水表类型"])
            precondition(ext.useCategory == row["用水性质"] && ext.customerName == row["户名"])
            precondition(ext.districtNote == row["分区"] && ext.readDate == row["抄表时间"])
            precondition((ext.parentAssessmentMeterId ?? "") == row["母表编号"])
            precondition(ext.dailyUsageRemote == Double(row["实用吨数"]!))
            let litres = Int((ext.dailyUsageRemote! * 1000).rounded())
            if meter.meterId.hasPrefix("C") {
                parents[meter.meterId] = litres
            } else {
                total += litres
                if let id = ext.parentAssessmentMeterId { subtotals[id, default: 0] += litres }
            }
        }
        precondition(parents == subtotals && !parents.isEmpty)
        if name == "sample.csv" {
            precondition(parents.count == 1 && parents["C0001"] == total)
        } else {
            precondition(parents.count == 135 && meters.count == 24159)
            precondition(total == (name == "H1-high.csv" ? 13200000 : 13260000))
        }
        print(name, "PASS:", meters.count, "meters,", total, "net L")
        return meters
    }

    static func main() throws {
        precondition(CSV.crsNeedsUserAcknowledgement(projectEPSG: 32644).needsAck)
        _ = try load("sample.csv")
        _ = try load("pending.csv")
        let first = try load("H1-high.csv")
        let second = try load("H2-high.csv", previous: first)
        var changed = 0
        for (old, new) in zip(first, second) {
            precondition(old.meterId == new.meterId && old.x == new.x && old.y == new.y)
            if old.serialNo != new.serialNo { changed += 1 }
        }
        precondition(changed == 12)
        print("PASS: 12 serial changes; same service IDs and coordinates")
    }
}
