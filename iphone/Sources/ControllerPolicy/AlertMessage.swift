import Foundation

public struct AlertMessage {
    public let id: String
    public let title: String
    public let body: String

    public init?(_ value: Any) {
        guard let data = value as? [String: Any], Set(data.keys) == ["action", "id", "title", "body"],
              data["action"] as? String == "show",
              let id = data["id"] as? String, let title = data["title"] as? String, let body = data["body"] as? String,
              !id.isEmpty, id.count <= 100, !title.isEmpty, title.count <= 80, !body.isEmpty, body.count <= 240,
              [id, title, body].allSatisfy({ $0.rangeOfCharacter(from: .controlCharacters) == nil }) else { return nil }
        self.id = id; self.title = title; self.body = body
    }
}
