#if os(iOS)
import SwiftUI
import WebKit
import ControllerPolicy

@MainActor
final class BrowserState: ObservableObject {
    @Published var loading = true
    @Published var error: String?
    @Published var choosingController = false
    weak var view: WKWebView?

    func retry(_ origin: URL) {
        error = nil
        loading = true
        view?.load(URLRequest(url: origin))
    }
}

struct ControllerWebView: View {
    let origin: URL
    @ObservedObject var state: BrowserState
    let onChoose: () -> Void

    var body: some View {
        ZStack {
            PrivateWebView(origin: origin, state: state)
                .ignoresSafeArea(.container, edges: [.top, .bottom])
            if state.loading { ProgressView().padding(20).background(.ultraThinMaterial, in: Circle()) }
            if let error = state.error {
                VStack(alignment: .leading, spacing: 18) {
                    Image(systemName: "network.slash").font(.largeTitle)
                    Text("Connection interrupted").font(.title2.bold())
                    Text(error).foregroundStyle(.secondary)
                    Text("Check Tailscale and that the controller is online, or choose another controller.")
                        .foregroundStyle(.secondary)
                    Button("Try again") { state.retry(origin) }.buttonStyle(.borderedProminent)
                    Button("Choose controller", action: onChoose).buttonStyle(.bordered)
                }
                .padding(28).frame(maxWidth: 460).background(.regularMaterial, in: RoundedRectangle(cornerRadius: 24))
                .padding(24)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

struct PrivateWebView: UIViewRepresentable {
    let origin: URL
    let state: BrowserState

    func makeCoordinator() -> Coordinator { Coordinator(origin: origin, state: state) }

    func makeUIView(context: Context) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = .default()
        configuration.preferences.javaScriptCanOpenWindowsAutomatically = false
        configuration.userContentController.addScriptMessageHandler(context.coordinator, contentWorld: .page, name: "nodusAlerts")
        let view = WKWebView(frame: .zero, configuration: configuration)
        view.navigationDelegate = context.coordinator
        view.uiDelegate = context.coordinator
        view.isOpaque = false
        view.backgroundColor = .clear
        view.underPageBackgroundColor = .clear
        view.scrollView.backgroundColor = .clear
        view.scrollView.contentInsetAdjustmentBehavior = .never
        if #available(iOS 26.0, *) {
            view.scrollView.topEdgeEffect.isHidden = true
        }
        view.allowsBackForwardNavigationGestures = true
        state.view = view
        let browserState = state
        context.coordinator.urlObservation = view.observe(\.url, options: [.initial, .new]) { [weak browserState] view, _ in
            Task { @MainActor in
                if view.url?.path != "/settings" { browserState?.choosingController = false }
            }
        }
        view.load(URLRequest(url: origin))
        return view
    }

    func updateUIView(_ uiView: WKWebView, context: Context) {}

    static func dismantleUIView(_ uiView: WKWebView, coordinator: Coordinator) {
        uiView.stopLoading()
        uiView.navigationDelegate = nil
        uiView.uiDelegate = nil
        uiView.configuration.userContentController.removeScriptMessageHandler(forName: "nodusAlerts", contentWorld: .page)
        uiView.loadHTMLString("", baseURL: nil)
    }

    @MainActor
    final class Coordinator: NSObject, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandlerWithReply {
        let origin: URL
        let state: BrowserState
        var urlObservation: NSKeyValueObservation?
        init(origin: URL, state: BrowserState) { self.origin = origin; self.state = state }

        func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) async -> (Any?, String?) {
            guard message.frameInfo.isMainFrame, let url = message.frameInfo.request.url,
                  ControllerAddress.permits(url, for: origin) else { return (nil, "Only the selected controller can use this feature.") }
            if let data = message.body as? [String: String], data == ["action": "controllers"] {
                guard state.view?.url?.path == "/settings" else { return (nil, "Open Settings to choose a controller.") }
                state.choosingController = true
                return (true, nil)
            }
            do { return (try await LocalAlerts.shared.handle(message.body), nil) }
            catch { return (nil, "Could not deliver this notification. Check the app’s notification permission and retry.") }
        }

        func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction) async -> WKNavigationActionPolicy {
            if action.targetFrame?.isMainFrame == false, let url = action.request.url,
               ControllerAddress.permitsWorkspaceFrame(url, for: origin) { return .allow }
            guard let url = action.request.url, ControllerAddress.permits(url, for: origin) else {
                state.loading = false
                state.error = "This page tried to open a different address. Choose that controller before connecting to it."
                return .cancel
            }
            if action.targetFrame == nil {
                webView.load(action.request)
                return .cancel
            } else {
                return .allow
            }
        }

        func webView(_ webView: WKWebView, didStartProvisionalNavigation navigation: WKNavigation!) {
            state.loading = true
            state.error = nil
        }

        func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) { state.loading = false }

        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { failed(error) }
        func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { failed(error) }

        private func failed(_ error: Error) {
            if (error as NSError).code == NSURLErrorCancelled { return }
            state.loading = false
            state.error = "The private page could not load. Check its HTTPS address and network connection, then retry."
        }

        func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
            state.loading = false
            state.error = "The web session was closed by iOS. Reload and check device status before repeating any action. Terminal shells may need reconnecting."
        }

        func webView(_ webView: WKWebView, respondTo challenge: URLAuthenticationChallenge) async -> (URLSession.AuthChallengeDisposition, URLCredential?) {
            (.performDefaultHandling, nil)
        }
    }
}
#endif
