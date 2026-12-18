import Cocoa
import CoreGraphics
import Foundation

// Injects keyboard/mouse events into the Citrix Viewer window.
// Requires: Accessibility permission for the calling terminal/agent.
// Usage:
//   vdiact type "<text>"        Unicode keyboard injection
//   vdiact key <code> [flags]   e.g. key 36; flags: cmd=0x100000 shift=0x20000 opt=0x80000 ctrl=0x40000
//   vdiact click|rclick <x> <y>        screen points
//   vdiact move <x> <y>

func frontmostName() -> String {
    return NSWorkspace.shared.frontmostApplication?.localizedName ?? "?"
}

func activateCitrix() {
    let p = Process()
    p.launchPath = "/usr/bin/osascript"
    p.arguments = ["-e", "tell application \"Citrix Viewer\" to activate"]
    do {
        try p.run()
        p.waitUntilExit()
    } catch {
        print("ABORT: cannot activate Citrix Viewer")
        exit(1)
    }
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

enum Action {
    case typeText(String)
    case key(CGKeyCode, CGEventFlags)
    case pointer(String, CGPoint)
}

func parseAction(_ args: [String]) -> Action? {
    guard args.count >= 3 else { return nil }
    switch args[1] {
    case "type" where args.count == 3:
        return .typeText(args[2])
    case "key":
        guard args.count <= 4, let key = UInt16(args[2]),
              let flags = UInt64(args.count == 4 ? args[3] : "0") else { return nil }
        return .key(key, CGEventFlags(rawValue: flags))
    case "click", "rclick", "move":
        guard args.count == 4, let x = Double(args[2]), let y = Double(args[3]),
              x.isFinite, y.isFinite else { return nil }
        return .pointer(args[1], CGPoint(x: x, y: y))
    default:
        return nil
    }
}

// Reject bad arguments before activating an application or sending input.
guard let action = parseAction(CommandLine.arguments) else {
    print("usage: vdiact type <text> | key <code> [flags] | click|rclick|move <x> <y>")
    exit(2)
}

func requireFocus() {
    let name = frontmostName()
    if name != "Citrix Viewer" { print("ABORT: frontmost=\(name)"); exit(1) }
}

if !ensureCitrix() {
    print("ABORT: frontmost=\(frontmostName())")
    exit(1)
}
usleep(120000)

requireFocus()
switch action {
case let .typeText(text):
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
case let .key(code, flags):
    let src = CGEventSource(stateID: .hidSystemState)
    let down = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: true)
    down?.flags = flags
    post(down)
    usleep(40000)
    let up = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: false)
    up?.flags = flags
    post(up)
    print("OK key")
case let .pointer(command, point):
    let right = command == "rclick"
    let button: CGMouseButton = right ? .right : .left
    post(CGEvent(mouseEventSource: nil, mouseType: .mouseMoved,
                 mouseCursorPosition: point, mouseButton: button))
    if command != "move" {
        usleep(60000)
        requireFocus()
        post(CGEvent(mouseEventSource: nil, mouseType: right ? .rightMouseDown : .leftMouseDown,
                     mouseCursorPosition: point, mouseButton: button))
        usleep(80000)
        post(CGEvent(mouseEventSource: nil, mouseType: right ? .rightMouseUp : .leftMouseUp,
                     mouseCursorPosition: point, mouseButton: button))
    }
    print("OK \(command)")
}
