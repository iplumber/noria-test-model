import Foundation

// Exercise the actual desktop reader and pure rules, without creating an AppState
// or changing a user's remembered mappings.
@main
struct ReadGIS {
    typealias Rules = NetworkSHPImportRules

    struct Feature: Encodable {
        var attributes: [String: String]
        var path: [[Double]]
        var problems: [String]
    }

    struct Layer: Encodable {
        var epsg: Int?
        var picks: [String: String]
        var rows: [Feature]
    }

    static func main() throws {
        let target = Rules.locatedCRS(epsg: 32644)!
        let kind = ["junction": "节点", "reservoir": "水库", "tank": "水塔", "pipe": "管段"]
        var layers = [String: Layer]()
        var nodes = [String: [Double]]()
        // Input paths are supplied with all point layers before any lines.
        for arg in CommandLine.arguments.dropFirst() {
            let url = URL(fileURLWithPath: arg)
            let key = url.deletingPathExtension().lastPathComponent
            let raw = try NetworkImportSHP.loadRaw(fromSHPURL: url)
            let crs = Rules.recognizeProjection(raw.prjText)
            var layer = Layer(epsg: crs?.epsg, picks: [:], rows: [])
            if let name = kind[key] {
                for field in Rules.fields(for: name) {
                    layer.picks[field] = Rules.suggestColumn(
                        columns: raw.columns, field: field, used: Set(layer.picks.values),
                        project: [], machine: [], sources: raw.sourceColumns)
                }
            }
            var seen = Set<String>()
            for row in raw.rows {
                let a = row.attributes
                let id = Rules.prepareIdentifier(a["ID"]!).text!
                var problems = [String]()
                if !seen.insert(id).inserted { problems.append("duplicate") }
                let path = row.path.map { pt -> [Double] in
                    if let crs, crs.epsg == 4326 {
                        let p = Rules.reproject(pt.x, pt.y, from: crs, to: target)!
                        return [p.0, p.1]
                    }
                    return [pt.x, pt.y]
                }
                if raw.family == .point {
                    precondition(path.count == 1)
                    nodes[id] = path[0]
                } else {
                    precondition(raw.family == .polyline && row.parts.count == 1 && path.count >= 2)
                    if key == "pipe", Rules.parseDiameterText(a["DIAM"]!) == nil {
                        problems.append("unparsed_diameter")
                    }
                    for (field, end) in [("NODE1", path.first!), ("NODE2", path.last!)] {
                        let ref = a[field]!
                        let node = nodes[ref]
                        let distance = node.map { hypot($0[0] - end[0], $0[1] - end[1]) }
                        switch Rules.chooseEnd(columnMapped: true, idText: ref, nodeExists: node != nil,
                                               distance: distance, tolerance: 0.50) {
                        case .missingNode: problems.append("missing_" + field)
                        case .connect(let far): if far { problems.append("far_" + field) }
                        }
                    }
                }
                layer.rows.append(Feature(attributes: a, path: path, problems: problems))
            }
            layers[key] = layer
        }
        FileHandle.standardOutput.write(try JSONEncoder().encode(layers))
    }
}
