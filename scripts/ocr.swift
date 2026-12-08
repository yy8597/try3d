import Foundation
import Vision
import AppKit
let url = URL(fileURLWithPath: CommandLine.arguments[1])
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
request.recognitionLanguages = ["en-US"]
let handler = VNImageRequestHandler(url: url)
try handler.perform([request])
let results: [[String: Any]] = (request.results ?? []).compactMap { item in
    guard let candidate = item.topCandidates(1).first else { return nil }
    let r = item.boundingBox
    var characters: [[String: Any]] = []
    for start in candidate.string.indices {
        let end = candidate.string.index(after: start)
        if let observation = try? candidate.boundingBox(for: start..<end) {
            let c = observation.boundingBox
            characters.append(["text": String(candidate.string[start..<end]),
                               "box": [c.minX, 1-c.maxY, c.width, c.height]])
        }
    }
    return ["text": candidate.string, "confidence": candidate.confidence, "characters": characters,
            "alternatives": item.topCandidates(3).map { $0.string },
            "box": [r.minX, 1-r.maxY, r.width, r.height]]
}
let data = try JSONSerialization.data(withJSONObject: results, options: [.prettyPrinted, .sortedKeys])
FileHandle.standardOutput.write(data)
