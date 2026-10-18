#if os(iOS)
import UserNotifications
import Foundation
import ControllerPolicy

enum AlertFailure: Error { case untrusted, invalid, rateLimited }

@MainActor
final class LocalAlerts: NSObject, UNUserNotificationCenterDelegate {
    static let shared = LocalAlerts()
    private let center = UNUserNotificationCenter.current()
    private var recent: [String: Date] = [:]

    override private init() {
        super.init()
        center.delegate = self
    }

    func handle(_ value: Any) async throws -> Any {
        guard let data = value as? [String: Any], let action = data["action"] as? String else { throw AlertFailure.invalid }
        if action == "permission", data.count == 1 {
            return try await center.requestAuthorization(options: [.alert, .sound, .badge]) ? "granted" : "denied"
        }
        if action == "status", data.count == 1 {
            let status = await center.notificationSettings().authorizationStatus
            return status == .authorized || status == .provisional ? "granted" : status == .notDetermined ? "default" : "denied"
        }
        guard let notice = AlertMessage(value) else { throw AlertFailure.invalid }
        let status = await center.notificationSettings().authorizationStatus
        guard status == .authorized || status == .provisional else { return false }
        recent = recent.filter { Date().timeIntervalSince($0.value) < 60 }
        if recent[notice.id] != nil { return true }
        guard recent.count < 10 else { throw AlertFailure.rateLimited }
        recent[notice.id] = Date()
        let content = UNMutableNotificationContent()
        content.title = notice.title; content.body = notice.body; content.sound = .default
        do { try await center.add(UNNotificationRequest(identifier: "nodus-" + notice.id, content: content, trigger: nil)) }
        catch { recent.removeValue(forKey: notice.id); throw error }
        return true
    }

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification) async -> UNNotificationPresentationOptions {
        [.banner, .list, .sound]
    }
}
#endif
