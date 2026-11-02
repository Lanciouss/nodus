import XCTest
@testable import ControllerPolicy

final class ControllerAddressTests: XCTestCase {
    func testOnlyExplicitHTTPSOriginsAreAccepted() {
        XCTAssertEqual(ControllerAddress.parse(" https://Controller.example:8444/ ")?.absoluteString, "https://controller.example:8444")
        for invalid in ["http://controller.example", "javascript:alert(1)", "file:///tmp/app", "https://user:password@controller.example", "https://controller.example/connect", "https://controller.example?code=12345678", "https://controller.example/#token", "https://controller.example:0", "https://controller.example:65536"] {
            XCTAssertNil(ControllerAddress.parse(invalid), invalid)
        }
    }

    func testNavigationCannotChangeSchemeHostOrPort() throws {
        let origin = try XCTUnwrap(ControllerAddress.parse("https://controller.example:8444"))
        XCTAssertTrue(ControllerAddress.permits(try XCTUnwrap(URL(string: "https://controller.example:8444/devices/pair?id=test")), for: origin))
        for blocked in ["http://controller.example:8444", "https://other.example:8444", "https://controller.example", "https://user@controller.example:8444", "https://controller.example.attacker.invalid:8444"] {
            XCTAssertFalse(ControllerAddress.permits(try XCTUnwrap(URL(string: blocked)), for: origin), blocked)
        }
    }

    func testWorkspacePermissionIsSeparateFromMainPageAndOnlyAllowsThePrivateViewer() throws {
        let origin = try XCTUnwrap(ControllerAddress.parse("https://controller.tailfixture.ts.net:8444"))
        let viewer = try XCTUnwrap(URL(string: "https://controller.tailfixture.ts.net:8445/#temporary-claim"))
        XCTAssertTrue(ControllerAddress.permitsWorkspaceFrame(viewer, for: origin))
        XCTAssertFalse(ControllerAddress.permits(viewer, for: origin))
        for blocked in ["http://controller.tailfixture.ts.net:8445/", "https://other.tailfixture.ts.net:8445/", "https://controller.tailfixture.ts.net:8446/", "https://controller.tailfixture.ts.net:8445/internal/status", "https://user@controller.tailfixture.ts.net:8445/", "https://controller.tailfixture.ts.net:8445/?token=query"] {
            XCTAssertFalse(ControllerAddress.permitsWorkspaceFrame(try XCTUnwrap(URL(string: blocked)), for: origin), blocked)
        }
    }
}
