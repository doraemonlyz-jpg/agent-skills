import CoreGraphics
import Foundation

// Prints the CGWindowID of the Citrix virtual-desktop window.
// Adjust OWNER/TITLE if your Citrix window is named differently.
let OWNER = "Citrix Viewer"
let TITLE = "开发桌面系统"

let list = CGWindowListCopyWindowInfo([.optionAll], kCGNullWindowID) as! [[String: Any]]
for w in list {
    let owner = w[kCGWindowOwnerName as String] as? String ?? ""
    let name = w[kCGWindowName as String] as? String ?? ""
    if owner == OWNER && name == TITLE,
       let num = w[kCGWindowNumber as String] as? Int,
       let layer = w[kCGWindowLayer as String] as? Int, layer == 0 {
        print(num)
        exit(0)
    }
}
exit(1)
