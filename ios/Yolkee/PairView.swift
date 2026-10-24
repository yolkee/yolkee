// First run: connect to your Mac by scanning the code it shows (or pasting its link).
import SwiftUI
import VisionKit

struct PairView: View {
    @EnvironmentObject private var link: MacLink
    @State private var text = ""
    @State private var busy = false
    @State private var error: String?
    @State private var scanning = false

    private var canScan: Bool { DataScannerViewController.isSupported && DataScannerViewController.isAvailable }

    var body: some View {
        VStack(spacing: 18) {
            Spacer()
            Image("Mascot").resizable().scaledToFit().frame(width: 132, height: 132)
            Text("Connect to your Mac").font(.title.bold())
            Text("On your Mac, open Yolkee → Profile → Devices and show the code for a new phone.")
                .font(.subheadline).foregroundStyle(.secondary).multilineTextAlignment(.center).padding(.horizontal, 32)
            Spacer()
            if canScan {
                Button { scanning = true } label: {
                    Label("Scan the Code", systemImage: "qrcode.viewfinder").frame(maxWidth: .infinity).padding(.vertical, 6)
                }
                .buttonStyle(.borderedProminent).controlSize(.large)
            }
            HStack {
                TextField("Or paste the link", text: $text)
                    .textInputAutocapitalization(.never).autocorrectionDisabled().keyboardType(.URL)
                    .padding(12).background(Color(.secondarySystemBackground), in: RoundedRectangle(cornerRadius: 12))
                Button("Connect") { connect(text) }.disabled(text.isEmpty || busy)
            }
            if busy { ProgressView() }
            if let e = error { Text(e).font(.footnote).foregroundStyle(.red).multilineTextAlignment(.center) }
            Spacer().frame(height: 12)
        }
        .padding(.horizontal, 20)
        .sheet(isPresented: $scanning) {
            QRScanner { code in
                scanning = false
                connect(code)
            }
            .ignoresSafeArea()
        }
    }

    private func connect(_ s: String) {
        busy = true
        error = nil
        Task {
            do { try await link.pair(with: s) } catch { self.error = error.localizedDescription }
            busy = false
        }
    }
}

struct QRScanner: UIViewControllerRepresentable {
    var onCode: (String) -> Void

    func makeCoordinator() -> Coordinator { Coordinator(onCode: onCode) }

    func makeUIViewController(context: Context) -> DataScannerViewController {
        let vc = DataScannerViewController(recognizedDataTypes: [.barcode(symbologies: [.qr])],
                                           qualityLevel: .balanced, isHighlightingEnabled: true)
        vc.delegate = context.coordinator
        return vc
    }

    func updateUIViewController(_ vc: DataScannerViewController, context: Context) {
        if !vc.isScanning { try? vc.startScanning() }
    }

    @MainActor
    final class Coordinator: NSObject, DataScannerViewControllerDelegate {
        let onCode: (String) -> Void
        private var done = false
        init(onCode: @escaping (String) -> Void) { self.onCode = onCode }

        func dataScanner(_ dataScanner: DataScannerViewController, didAdd addedItems: [RecognizedItem], allItems: [RecognizedItem]) {
            guard !done else { return }
            for item in addedItems {
                if case .barcode(let b) = item, let s = b.payloadStringValue, s.contains("code=") {
                    done = true
                    dataScanner.stopScanning()
                    onCode(s)
                    return
                }
            }
        }
    }
}
