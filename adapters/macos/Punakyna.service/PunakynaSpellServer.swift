// Punakynä NSSpellServer-delegaatti.
// Kääntyy puhtaasti ilman varoituksia:
//   swiftc -parse-as-library -typecheck -warnings-as-errors PunakynaSpellServer.swift
// TODO(Mac): Interaktiivinen macOS Spelling-paneelin ajonaikainen testaus ja
// checkGrammar-delegaatin vakaus nyky-macOS:lla odottavat vielä manuaalista vahvistusta.
import Darwin
import Foundation

/// Converts Python Unicode codepoint (`UnicodeScalarView`) offsets to and from
/// UTF-16 `NSRange` values used by `NSSpellServer`.
enum OffsetMap {
    static func nsRange(in text: String, scalarStart: Int, scalarEnd: Int) -> NSRange? {
        guard scalarStart >= 0, scalarEnd >= scalarStart else { return nil }
        var scalarIndex = 0
        var utf16Index = 0
        var utf16Start: Int?
        var utf16End: Int?

        for scalar in text.unicodeScalars {
            if scalarIndex == scalarStart { utf16Start = utf16Index }
            if scalarIndex == scalarEnd {
                utf16End = utf16Index
                break
            }
            scalarIndex += 1
            utf16Index += scalar.utf16.count
        }
        if scalarIndex == scalarStart && utf16Start == nil { utf16Start = utf16Index }
        if scalarIndex == scalarEnd && utf16End == nil { utf16End = utf16Index }

        guard let start = utf16Start, let end = utf16End else { return nil }
        return NSRange(location: start, length: end - start)
    }

    static func scalarRange(in text: String, nsRange: NSRange) -> (start: Int, end: Int)? {
        guard nsRange.location != NSNotFound,
              nsRange.location >= 0,
              nsRange.length >= 0 else { return nil }
        let (targetEnd, overflow) = nsRange.location.addingReportingOverflow(nsRange.length)
        guard !overflow else { return nil }

        let targetStart = nsRange.location
        var scalarIndex = 0
        var utf16Index = 0
        var startScalar: Int?
        var endScalar: Int?

        for scalar in text.unicodeScalars {
            if utf16Index == targetStart { startScalar = scalarIndex }
            if utf16Index == targetEnd {
                endScalar = scalarIndex
                break
            }
            let width = scalar.utf16.count
            if targetStart > utf16Index && targetStart < utf16Index + width {
                return nil  // splits a UTF-16 surrogate pair
            }
            if targetEnd > utf16Index && targetEnd < utf16Index + width {
                return nil  // splits a UTF-16 surrogate pair
            }
            scalarIndex += 1
            utf16Index += width
        }
        if utf16Index == targetStart && startScalar == nil { startScalar = scalarIndex }
        if utf16Index == targetEnd && endScalar == nil { endScalar = scalarIndex }

        guard let start = startScalar, let end = endScalar else { return nil }
        return (start: start, end: end)
    }
}

/// Validates and reads the per-app bearer token without creating it.
/// Matches `punakyna/tokenfile.py` invariants: regular file, no symlinks,
/// exact mode `0o600`, minimum length 32.
enum TokenStore {
    static let minTokenLength = 32
    static let maxTokenBytes = 4096
    static let appName = "macos-service"

    static func tokenPath(environment: [String: String] = ProcessInfo.processInfo.environment) -> String {
        let base: String
        if let raw = environment["PUNAKYNA_CONFIG"], !raw.isEmpty {
            base = NSString(string: raw).expandingTildeInPath
        } else {
            base = FileManager.default.homeDirectoryForCurrentUser
                .appendingPathComponent(".config/punakyna")
                .path
        }
        return URL(fileURLWithPath: base)
            .appendingPathComponent("tokens")
            .appendingPathComponent(appName)
            .path
    }

    static func readToken(at path: String) -> String? {
        guard !path.isEmpty else { return nil }

        var st = stat()
        guard lstat(path, &st) == 0 else { return nil }
        // Reject symlinks and non-regular files before opening.
        guard (st.st_mode & S_IFMT) == S_IFREG,
              (st.st_mode & S_IFMT) != S_IFLNK,
              (st.st_mode & 0o777) == 0o600 else {
            return nil
        }

        let fd = open(path, O_RDONLY | O_NOFOLLOW)
        guard fd >= 0 else { return nil }
        defer { close(fd) }

        var fst = stat()
        guard fstat(fd, &fst) == 0,
              (fst.st_mode & S_IFMT) == S_IFREG,
              (fst.st_mode & 0o777) == 0o600 else {
            return nil
        }

        var buffer = [UInt8](repeating: 0, count: maxTokenBytes + 1)
        var totalRead = 0
        while totalRead < buffer.count {
            let n = buffer.withUnsafeMutableBytes { ptr -> Int in
                guard let base = ptr.baseAddress else { return -1 }
                return read(fd, base.advanced(by: totalRead), ptr.count - totalRead)
            }
            if n < 0 {
                if errno == EINTR { continue }
                return nil
            }
            if n == 0 { break }
            totalRead += n
        }
        guard totalRead <= maxTokenBytes else { return nil }

        let data = Data(buffer.prefix(totalRead))
        guard let raw = String(data: data, encoding: .utf8) else { return nil }
        let token = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard token.count >= minTokenLength else { return nil }
        // Guard against HTTP header injection via control characters.
        guard token.unicodeScalars.allSatisfy({ $0.value >= 0x20 && $0.value != 0x7f }) else {
            return nil
        }
        return token
    }
}

struct PunakynaSuggestion: Decodable, Sendable {
    let rule: String
    let category: String
    let severity: String
    let start: Int
    let end: Int
    let message: String
    let replacements: [String]
}

private struct CheckRequest: Encodable {
    let text: String
    let use_rules: Bool
    let use_spelling: Bool
    let use_suggest: Bool
}

private struct CheckResponse: Decodable {
    let suggestions: [PunakynaSuggestion]
}

private final class TransferState: @unchecked Sendable {
    private let lock = NSLock()
    private let maxBytes: Int
    private let semaphore = DispatchSemaphore(value: 0)
    private var buffer = Data()
    private var statusOK = false
    private var overflowed = false
    private var failed = false

    init(maxBytes: Int) {
        self.maxBytes = maxBytes
    }

    func acceptResponse(_ response: URLResponse) -> Bool {
        guard let http = response as? HTTPURLResponse, http.statusCode == 200 else {
            lock.lock()
            failed = true
            lock.unlock()
            return false
        }
        if http.expectedContentLength > Int64(maxBytes) {
            lock.lock()
            overflowed = true
            lock.unlock()
            return false
        }
        lock.lock()
        statusOK = true
        lock.unlock()
        return true
    }

    func append(_ chunk: Data) -> Bool {
        lock.lock()
        defer { lock.unlock() }
        if buffer.count + chunk.count > maxBytes {
            overflowed = true
            buffer.removeAll(keepingCapacity: false)
            return false
        }
        buffer.append(chunk)
        return true
    }

    func finish(error: Error?) {
        lock.lock()
        if error != nil { failed = true }
        lock.unlock()
        semaphore.signal()
    }

    func waitForData(timeout: DispatchTime) -> Data? {
        guard semaphore.wait(timeout: timeout) == .success else { return nil }
        lock.lock()
        defer { lock.unlock() }
        guard statusOK, !overflowed, !failed else { return nil }
        return buffer
    }
}

private final class LoopbackSessionDelegate: NSObject, URLSessionDataDelegate, @unchecked Sendable {
    private let lock = NSLock()
    private var states: [Int: TransferState] = [:]

    func register(_ state: TransferState, for taskIdentifier: Int) {
        lock.lock()
        states[taskIdentifier] = state
        lock.unlock()
    }

    private func state(for taskIdentifier: Int) -> TransferState? {
        lock.lock()
        defer { lock.unlock() }
        return states[taskIdentifier]
    }

    private func takeState(for taskIdentifier: Int) -> TransferState? {
        lock.lock()
        defer { lock.unlock() }
        return states.removeValue(forKey: taskIdentifier)
    }

    // Refuse redirects so the Bearer token can never leave 127.0.0.1.
    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        willPerformHTTPRedirection response: HTTPURLResponse,
        newRequest request: URLRequest,
        completionHandler: @escaping (URLRequest?) -> Void
    ) {
        completionHandler(nil)
    }

    func urlSession(
        _ session: URLSession,
        dataTask: URLSessionDataTask,
        didReceive response: URLResponse,
        completionHandler: @escaping (URLSession.ResponseDisposition) -> Void
    ) {
        guard let st = state(for: dataTask.taskIdentifier), st.acceptResponse(response) else {
            completionHandler(.cancel)
            return
        }
        completionHandler(.allow)
    }

    func urlSession(_ session: URLSession, dataTask: URLSessionDataTask, didReceive data: Data) {
        guard let st = state(for: dataTask.taskIdentifier), st.append(data) else {
            dataTask.cancel()
            return
        }
    }

    func urlSession(_ session: URLSession, task: URLSessionTask, didCompleteWithError error: Error?) {
        takeState(for: task.taskIdentifier)?.finish(error: error)
    }
}

/// Hardened synchronous loopback-only HTTP client for `POST http://127.0.0.1:<port>/check`.
final class LoopbackClient: @unchecked Sendable {
    static let defaultPort = 8377
    static let maxResponseBytes = 4 * 1024 * 1024
    static let requestTimeout: TimeInterval = 2.0

    private let sessionDelegate = LoopbackSessionDelegate()
    private let session: URLSession

    init() {
        let config = URLSessionConfiguration.ephemeral
        config.urlCache = nil
        config.httpCookieStorage = nil
        config.httpShouldSetCookies = false
        config.urlCredentialStorage = nil
        config.connectionProxyDictionary = [:]
        config.requestCachePolicy = .reloadIgnoringLocalAndRemoteCacheData
        config.timeoutIntervalForRequest = Self.requestTimeout
        config.timeoutIntervalForResource = Self.requestTimeout
        self.session = URLSession(configuration: config, delegate: sessionDelegate, delegateQueue: nil)
    }

    deinit {
        session.invalidateAndCancel()
    }

    static func resolvedPort(environment: [String: String] = ProcessInfo.processInfo.environment) -> Int {
        guard let raw = environment["PUNAKYNA_PORT"],
              let parsed = Int(raw.trimmingCharacters(in: .whitespaces)),
              (1...65535).contains(parsed) else {
            return defaultPort
        }
        return parsed
    }

    static func checkURL(port: Int) -> URL? {
        guard (1...65535).contains(port) else { return nil }
        return URL(string: "http://127.0.0.1:\(port)/check")
    }

    func check(
        text: String,
        useRules: Bool,
        useSpelling: Bool,
        useSuggest: Bool
    ) -> [PunakynaSuggestion]? {
        let port = Self.resolvedPort()
        guard let url = Self.checkURL(port: port),
              let token = TokenStore.readToken(at: TokenStore.tokenPath()) else {
            return nil
        }

        let payload = CheckRequest(
            text: text,
            use_rules: useRules,
            use_spelling: useSpelling,
            use_suggest: useSuggest
        )
        guard let body = try? JSONEncoder().encode(payload) else { return nil }

        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.httpBody = body
        request.timeoutInterval = Self.requestTimeout
        request.cachePolicy = .reloadIgnoringLocalAndRemoteCacheData
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")

        let state = TransferState(maxBytes: Self.maxResponseBytes)
        let task = session.dataTask(with: request)
        sessionDelegate.register(state, for: task.taskIdentifier)
        task.resume()

        guard let data = state.waitForData(timeout: .now() + Self.requestTimeout + 0.5) else {
            task.cancel()
            return nil
        }
        guard let decoded = try? JSONDecoder().decode(CheckResponse.self, from: data) else {
            return nil
        }
        return decoded.suggestions
    }
}

@objc(PunakynaSpellDelegate)
final class PunakynaSpellDelegate: NSObject, NSSpellServerDelegate {
    private let client = LoopbackClient()

    private static func isFinnish(_ language: String) -> Bool {
        switch language.lowercased() {
        case "fi", "fi_fi", "fi-fi", "finnish":
            return true
        default:
            return false
        }
    }

    // Only string checking over loopback HTTP — never interpret file paths
    // from requests (DirtyDict CVE 2025 class, see docs/macos-integration.md).
    func spellServer(
        _ sender: NSSpellServer,
        findMisspelledWordIn stringToCheck: String,
        language: String,
        wordCount: UnsafeMutablePointer<Int>,
        countOnly: Bool
    ) -> NSRange {
        wordCount.pointee = -1
        let notFound = NSRange(location: NSNotFound, length: 0)
        guard !countOnly, !stringToCheck.isEmpty, Self.isFinnish(language) else {
            return notFound
        }
        guard let suggestions = client.check(
            text: stringToCheck,
            useRules: false,
            useSpelling: true,
            useSuggest: false
        ) else {
            return notFound
        }
        for item in suggestions where item.rule == "SPELL" {
            if let range = OffsetMap.nsRange(
                in: stringToCheck,
                scalarStart: item.start,
                scalarEnd: item.end
            ) {
                return range
            }
        }
        return notFound
    }

    func spellServer(
        _ sender: NSSpellServer,
        suggestGuessesForWord word: String,
        inLanguage language: String
    ) -> [String]? {
        guard !word.isEmpty, Self.isFinnish(language) else {
            return nil
        }
        guard let suggestions = client.check(
            text: word,
            useRules: false,
            useSpelling: true,
            useSuggest: true
        ) else {
            return nil
        }
        for item in suggestions where item.rule == "SPELL" || item.rule == "SPELL_UNKNOWN" {
            guard !item.replacements.isEmpty else { continue }
            guard let range = OffsetMap.nsRange(in: word, scalarStart: item.start, scalarEnd: item.end) else {
                continue
            }
            if range.length > 0 {
                return item.replacements
            }
        }
        return nil
    }

    func spellServer(
        _ sender: NSSpellServer,
        checkGrammarIn stringToCheck: String,
        language: String?,
        details: AutoreleasingUnsafeMutablePointer<NSArray?>?
    ) -> NSRange {
        let notFound = NSRange(location: NSNotFound, length: 0)
        if let language = language, !Self.isFinnish(language) {
            return notFound
        }
        guard !stringToCheck.isEmpty else {
            return notFound
        }
        guard let suggestions = client.check(
            text: stringToCheck,
            useRules: true,
            useSpelling: false,
            useSuggest: true
        ) else {
            return notFound
        }

        var mapped: [(range: NSRange, item: PunakynaSuggestion)] = []
        for item in suggestions {
            if let range = OffsetMap.nsRange(
                in: stringToCheck,
                scalarStart: item.start,
                scalarEnd: item.end
            ), range.length > 0 {
                mapped.append((range: range, item: item))
            }
        }
        guard let first = mapped.first else {
            return notFound
        }

        let unitRange = first.range
        let unitEnd = unitRange.location + unitRange.length
        var detailDicts: [NSDictionary] = []
        for entry in mapped {
            let entryEnd = entry.range.location + entry.range.length
            // NSSpellServer.h requires NSGrammarRange to be a subrange relative to the returned range.
            guard entry.range.location >= unitRange.location && entryEnd <= unitEnd else {
                continue
            }
            let relative = NSRange(
                location: entry.range.location - unitRange.location,
                length: entry.range.length
            )
            var dict: [String: Any] = [
                NSGrammarRange: NSValue(range: relative),
                NSGrammarUserDescription: entry.item.message,
            ]
            if !entry.item.replacements.isEmpty {
                dict[NSGrammarCorrections] = entry.item.replacements
            }
            detailDicts.append(dict as NSDictionary)
        }
        details?.pointee = detailDicts as NSArray
        return unitRange
    }
}

@main
struct PunakynaServiceMain {
    static func main() {
        let server = NSSpellServer()
        if server.registerLanguage("Finnish", byVendor: "Punakynä") {
            let delegate = PunakynaSpellDelegate()
            // NSSpellServer.delegate on assign-omisteinen (ei pidä vahvaa viitettä).
            withExtendedLifetime(delegate) {
                server.delegate = delegate
                server.run()
            }
        }
    }
}
