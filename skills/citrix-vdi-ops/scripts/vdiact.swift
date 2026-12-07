import Cocoa
import CoreGraphics
import Foundation

// Injects keyboard/mouse events into the Citrix Viewer window.
// Requires: Accessibility permission for the calling terminal/agent.
// Usage:
//   vdiact type "<text>"        Unicode keyboard injection
//   vdiact key <code> [flags]   e.g. key 36; flags: cmd=0x100000 shift=0x20000 opt=0x80000 ctrl=0x40000
//   vdiact click <x> <y>        screen points
//   vdiact move <x> <y>

func frontmostName() -> String {
    return NSWorkspace.shared.frontmostApplication?.localizedName ?? "?"
}

func activateCitrix() {
    let p = Process()
    p.launchPath = "/usr/bin/osascript"
    p.arguments = ["-e", "tell application \"Citrix Viewer\" to activate"]
    try? p.run()
    p.waitUntilExit()
}

func ensureCitrix(_ timeoutMs: Int = 3000) -> Bool {
    if frontmostName() == "Citrix Viewer" { return true }
    activateCitrix()
    let deadline = Date().addingTimeInterval(Double(timeoutMs) / 1000.0)
    var ticks = 0
    while Date() < deadline {
        if frontmostName() == "Citrix Viewer" { return true }
        usleep(80000)
        ticks += 1
        if ticks % 6 == 0 { activateCitrix() }
    }
    return frontmostName() == "Citrix Viewer"
}

func post(_ e: CGEvent?) { e?.post(tap: .cghidEventTap) }

let args = CommandLine.arguments
guard args.count >= 2 else { print("usage: vdiact type|key|click|move ..."); exit(2) }

if !ensureCitrix() {
    print("ABORT: frontmost=\(frontmostName())")
    exit(1)
}
usleep(120000)

switch args[1] {
case "type":
    let text = args[2]
    let src = CGEventSource(stateID: .hidSystemState)
    var i = 0
    for ch in text.utf16 {
        if i % 6 == 0 && frontmostName() != "Citrix Viewer" {
            print("ABORT(mid-type): frontmost=\(frontmostName()) at char \(i)/\(text.utf16.count)")
            exit(1)
        }
        var c = ch
        if let down = CGEvent(keyboardEventSource: src, virtualKey: 0, keyDown: true) {
            down.keyboardSetUnicodeString(stringLength: 1, unicodeString: &c)
            post(down)
        }
        usleep(15000)
        if let up = CGEvent(keyboardEventSource: src, virtualKey: 0, keyDown: false) {
            up.keyboardSetUnicodeString(stringLength: 1, unicodeString: &c)
            post(up)
        }
        usleep(15000)
        i += 1
    }
    print("OK typed \(i)")
case "key":
    let code = CGKeyCode(UInt16(args[2])!)
    let flags = args.count > 3 ? CGEventFlags(rawValue: UInt64(args[3])!) : CGEventFlags(rawValue: 0)
    if frontmostName() != "Citrix Viewer" { print("ABORT: \(frontmostName())"); exit(1) }
    let src = CGEventSource(stateID: .hidSystemState)
    let down = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: true)
    down?.flags = flags
    post(down)
    usleep(40000)
    let up = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: false)
    up?.flags = flags
    post(up)
    print("OK key")
case "click":
    let x = Double(args[2])!, y = Double(args[3])!
    if frontmostName() != "Citrix Viewer" { print("ABORT: \(frontmostName())"); exit(1) }
    let pt = CGPoint(x: x, y: y)
    post(CGEvent(mouseEventSource: nil, mouseType: .mouseMoved, mouseCursorPosition: pt, mouseButton: .left))
    usleep(60000)
    post(CGEvent(mouseEventSource: nil, mouseType: .leftMouseDown, mouseCursorPosition: pt, mouseButton: .left))
    usleep(80000)
    post(CGEvent(mouseEventSource: nil, mouseType: .leftMouseUp, mouseCursorPosition: pt, mouseButton: .left))
    print("OK click")
case "move":
    let x = Double(args[2])!, y = Double(args[3])!
    post(CGEvent(mouseEventSource: nil, mouseType: .mouseMoved, mouseCursorPosition: CGPoint(x: x, y: y), mouseButton: .left))
    print("OK move")
default:
    print("unknown")
}
