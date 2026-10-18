#if os(iOS)
import SwiftUI
import WebKit
import ControllerPolicy

@main
struct NodusApp: App {
    var body: some Scene {
        WindowGroup { ControllerWorkspace().preferredColorScheme(.dark) }
    }
}

struct ControllerWorkspace: View {
    @AppStorage("controllerOrigins") private var saved = "[]"
    @AppStorage("selectedController") private var selected = ""
    @State private var showControllers = false
    @State private var address = ""
    @State private var error: String?
    @State private var reloadID = UUID()
    @StateObject private var browser = BrowserState()
    private let accent = Color(red: 0.40, green: 0.85, blue: 0.84)

    private var origins: [String] {
        ((try? JSONDecoder().decode([String].self, from: Data(saved.utf8))) ?? [])
            .filter { ControllerAddress.parse($0) != nil }
    }

    var body: some View {
        ZStack(alignment: .topLeading) {
            Color(red: 0.02, green: 0.04, blue: 0.05).ignoresSafeArea()
            if let origin = ControllerAddress.parse(selected), origins.contains(origin.absoluteString) {
                ControllerWebView(origin: origin, state: browser).id(reloadID)
                    .ignoresSafeArea(.container, edges: [.top, .bottom])
                if browser.canSwitchController || browser.error != nil { Button { showControllers = true } label: {
                    PowerMark(color: accent).frame(width: 32, height: 32)
                        .frame(width: 44, height: 44)
                        .background(.ultraThinMaterial, in: Circle())
                }
                .accessibilityLabel("Choose a controller")
                .padding(.leading, 12).padding(.top, 4)
                }
            } else {
                connectionForm
            }
        }
        .tint(accent)
        .sheet(isPresented: $showControllers) {
            NavigationStack {
                List {
                    Section("Saved controllers") {
                        ForEach(origins, id: \.self) { origin in
                            Button {
                                selected = origin
                                reloadID = UUID()
                                showControllers = false
                            } label: {
                                HStack {
                                    Text(origin).lineLimit(2)
                                    Spacer()
                                    if origin == selected { Image(systemName: "checkmark") }
                                }
                            }
                        }
                    }
                    Section {
                        addressField
                        if let error { Text(error).foregroundStyle(.red) }
                        Button("Add controller") { connect() }
                            .disabled(ControllerAddress.parse(address) == nil)
                    } footer: {
                        Text("Use the same private HTTPS address as the browser app, including its port. Pair with a fresh code inside that controller.")
                    }
                }
                .navigationTitle("Controllers")
                .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Done") { showControllers = false } } }
            }
            .tint(accent)
        }
    }

    private var connectionForm: some View {
        VStack(alignment: .leading, spacing: 24) {
            Spacer()
            PowerMark(color: accent).frame(width: 64, height: 64)
                .accessibilityLabel("Power control")
            Text("Connect your controller").font(.system(.largeTitle, design: .rounded, weight: .semibold))
            Text("Connect Tailscale, then enter your controller’s private HTTPS app address. You’ll pair with its eight-digit code next.")
                .foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
            addressField.padding(14).background(.white.opacity(0.05), in: RoundedRectangle(cornerRadius: 14))
            if let error { Text(error).foregroundStyle(.red) }
            Button("Open controller") { connect() }
                .buttonStyle(.borderedProminent).controlSize(.large)
                .disabled(ControllerAddress.parse(address) == nil)
            Spacer()
        }
        .padding(28).frame(maxWidth: 540).frame(maxWidth: .infinity)
    }

    private var addressField: some View {
        TextField("https://controller.example.ts.net:8444", text: $address)
            .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
            .accessibilityLabel("Private controller app address")
            .onSubmit { connect() }
    }

    private func connect() {
        guard let origin = ControllerAddress.parse(address) else {
            error = "Use an HTTPS address with no sign-in details or path. Include the app’s port."
            return
        }
        var updated = origins
        if !updated.contains(origin.absoluteString) { updated.append(origin.absoluteString) }
        guard let data = try? JSONEncoder().encode(updated), let text = String(data: data, encoding: .utf8) else {
            error = "Could not save this address. Try again."
            return
        }
        saved = text
        selected = origin.absoluteString
        error = nil
        address = ""
        reloadID = UUID()
        showControllers = false
    }
}
#endif
