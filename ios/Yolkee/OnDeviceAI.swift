// Apple Intelligence on this iPhone (iOS 26+): free, private, works with no Mac and no internet.
// Never falls back to a paid service.
import Foundation
#if canImport(FoundationModels)
import FoundationModels
#endif

enum OnDeviceAI {
    static var available: Bool {
        #if canImport(FoundationModels)
        if #available(iOS 26.0, *) {
            if case .available = SystemLanguageModel.default.availability { return true }
        }
        #endif
        return false
    }

    static func ask(_ prompt: String) async -> (text: String?, error: String?) {
        #if canImport(FoundationModels)
        if #available(iOS 26.0, *) {
            guard available else { return (nil, "Turn on Apple Intelligence in Settings to ask this iPhone.") }
            do {
                let session = LanguageModelSession(instructions:
                    "You are a warm personal assistant. Answer briefly and kindly, in the language of the question.")
                let r = try await session.respond(to: String(prompt.prefix(6000)))
                return (r.content, nil)
            } catch {
                return (nil, "This iPhone's AI couldn't answer that one.")
            }
        }
        #endif
        return (nil, "This iPhone doesn't have Apple Intelligence.")
    }
}
