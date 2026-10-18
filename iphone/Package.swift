// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "Nodus",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [.library(name: "Nodus", targets: ["Nodus"])],
    targets: [
        .target(name: "ControllerPolicy"),
        .target(name: "Nodus", dependencies: ["ControllerPolicy"], swiftSettings: [.unsafeFlags(["-warnings-as-errors"])]),
        .testTarget(name: "ControllerPolicyTests", dependencies: ["ControllerPolicy"]),
    ]
)
