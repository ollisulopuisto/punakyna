// Punakynä NSSpellServer-delegaatti.
// Tyyppitarkistuu puhtaasti: swiftc -parse-as-library -typecheck PunakynaSpellServer.swift
// TODO(Mac): Interaktiivinen macOS Spelling-paneelin ajonaikainen testaus ja
// checkGrammar-delegaatin toimivuus nyky-macOS:lla ovat vielä vahvistamatta.
import Foundation

@objc(PunakynaSpellDelegate)
final class PunakynaSpellDelegate: NSObject, NSSpellServerDelegate {
    // TODO(Mac): kutsu paikallista rajapintaa http://127.0.0.1:8377/check
    // bearer-tunnuksella (~/.config/punakyna/token). Positiot: NSSpellServer
    // käyttää UTF-16-NSRangeja - sama muunnos kuin LO-sovittimen offsets.py.

    func spellServer(_ sender: NSSpellServer,
                     findMisspelledWordIn stringToCheck: String,
                     language: String,
                     wordCount: UnsafeMutablePointer<Int>,
                     countOnly: Bool) -> NSRange {
        // TODO(Mac): toteuta. Älä koskaan tulkitse tiedostopolkuja pyynnöistä
        // (DirtyDict CVE 2025 -luokka, ks. docs/macos-integration.md).
        wordCount.pointee = -1
        return NSRange(location: NSNotFound, length: 0)
    }

    func spellServer(_ sender: NSSpellServer,
                     suggestGuessesForWord word: String,
                     inLanguage language: String) -> [String]? {
        return nil  // TODO(Mac): palauta korjausehdotukset Punakynä-rajapinnasta.
    }

    // TODO(Mac): AVOIN — vahvista checkGrammar-delegaatin tuki nyky-macOS:lla.
    // Historiallisesti kaatanut VoikkoSpellServicen.
    func spellServer(_ sender: NSSpellServer,
                     checkGrammarIn stringToCheck: String,
                     language: String?,
                     details: AutoreleasingUnsafeMutablePointer<NSArray?>?) -> NSRange {
        return NSRange(location: NSNotFound, length: 0)  // TODO(Mac)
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
