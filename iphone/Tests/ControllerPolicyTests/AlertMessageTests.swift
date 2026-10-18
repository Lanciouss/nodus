import XCTest
@testable import ControllerPolicy

final class AlertMessageTests: XCTestCase {
    func testNotificationMessagesAreBoundedAndContainNoNativeCommands() {
        let valid: [String: Any] = ["action": "show", "id": "test-1", "title": "Controller unavailable", "body": "Check Tailscale and refresh."]
        XCTAssertNotNil(AlertMessage(valid))
        let invalid: [[String: Any]] = [["action": "execute"], ["token": "secret"], ["title": "Bad\nheader"], ["body": String(repeating: "a", count: 241)], ["id": ""]]
        for patch in invalid {
            XCTAssertNil(AlertMessage(valid.merging(patch) { _, new in new }))
        }
    }
}
