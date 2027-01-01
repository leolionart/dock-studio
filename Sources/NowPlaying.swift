import AppKit

/// Bài đang phát mà app nhạc báo cho macOS. Chạy một tiến trình phụ nhẹ, chỉ khi có app nhạc không có cách hỏi riêng (HA Music, TIDAL, IINA…).
final class NowPlaying {
    struct Item { var app = "", title = "", artist = "", album = "", duration = 0.0, position = 0.0, playing = false, stamp = Date(), art: NSImage? }
    private(set) var item = Item()
    var onChange: (() -> Void)?
    private var task: Process?, pipe: Pipe?, rest = Data(), failed = false

    func start() {
        guard task == nil, !failed, let lib = Bundle.main.url(forResource: "dang-phat", withExtension: "dylib") else { return }
        let p = Process(), i = Pipe(), o = Pipe()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/perl")
        p.arguments = ["-MDynaLoader", "-e", #"$l = DynaLoader::dl_load_file($ARGV[0], 0) or die DynaLoader::dl_error(); DynaLoader::dl_install_xsub("main::f", DynaLoader::dl_find_symbol($l, "dang_phat")); main::f()"#, lib.path]
        p.standardInput = i; p.standardOutput = o; p.standardError = FileHandle.nullDevice
        o.fileHandleForReading.readabilityHandler = { [weak self] h in
            let d = h.availableData; if d.isEmpty { h.readabilityHandler = nil }
            DispatchQueue.main.async { if let self, self.task === p { self.take(d) } }
        }
        let born = Date()
        p.terminationHandler = { [weak self] _ in DispatchQueue.main.async { if let self, self.task === p { self.task = nil; self.pipe = nil; self.item = Item(); if Date().timeIntervalSince(born) < 5 { self.failed = true } } } }      // macOS này không cho đọc thì thôi
        task = p; pipe = i; rest = Data()
        do { try p.run() } catch { task = nil; pipe = nil; failed = true }
    }
    func stop() { guard let p = task else { return }; task = nil; pipe = nil; item = Item(); p.terminate() }
    /// Gửi lệnh cho app đang giữ quyền phát. Trả về false nếu tiến trình phụ không chạy.
    func send(_ s: String) -> Bool { guard let pipe, task?.isRunning == true else { return false }; return (try? pipe.fileHandleForWriting.write(contentsOf: Data((s + "\n").utf8))) != nil }

    private func take(_ d: Data) {
        rest.append(d); var any = false
        while let e = rest.firstIndex(of: 10) { let l = rest[rest.startIndex..<e]; rest = Data(rest[(e + 1)...]); if read(Data(l)) { any = true } }
        if any { onChange?() }
    }
    func read(_ l: Data) -> Bool {
        guard let j = try? JSONSerialization.jsonObject(with: l) as? [String: Any], let app = j["app"] as? String, let title = j["title"] as? String else { return false }
        if let a = j["art"] as? String { guard app == item.app, title == item.title, let d = Data(base64Encoded: a) else { return false }; item.art = NSImage(data: d); return true }
        func num(_ k: String) -> Double { (j[k] as? NSNumber)?.doubleValue ?? 0 }
        let same = app == item.app && title == item.title
        item = Item(app: app, title: title, artist: j["artist"] as? String ?? "", album: j["album"] as? String ?? "", duration: num("duration"), position: num("position"), playing: j["playing"] as? Bool ?? false, art: same ? item.art : nil)
        return true
    }
}
