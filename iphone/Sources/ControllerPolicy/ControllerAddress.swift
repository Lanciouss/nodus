import Foundation

public enum ControllerAddress {
    public static func parse(_ input: String) -> URL? {
        let text = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard var parts = URLComponents(string: text), parts.scheme?.lowercased() == "https",
              let host = parts.host, !host.isEmpty,
              parts.user == nil, parts.password == nil, parts.query == nil, parts.fragment == nil,
              parts.path.isEmpty || parts.path == "/",
              parts.port.map({ (1...65535).contains($0) }) ?? true else { return nil }
        parts.scheme = "https"
        parts.host = host.lowercased()
        parts.path = ""
        return parts.url
    }

    public static func permits(_ destination: URL, for origin: URL) -> Bool {
        destination.scheme?.lowercased() == "https"
            && destination.host?.lowercased() == origin.host?.lowercased()
            && (destination.port ?? 443) == (origin.port ?? 443)
            && destination.user == nil && destination.password == nil
    }

    public static func permitsWorkspaceFrame(_ destination: URL, for origin: URL) -> Bool {
        origin.scheme?.lowercased() == "https"
            && origin.host?.lowercased().hasSuffix(".ts.net") == true
            && destination.scheme?.lowercased() == "https"
            && destination.host?.lowercased() == origin.host?.lowercased()
            && destination.port == 8445 && (origin.port ?? 443) != 8445
            && destination.user == nil && destination.password == nil
            && destination.query == nil && (destination.path.isEmpty || destination.path == "/")
    }
}
