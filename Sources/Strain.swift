import Foundation

/// Việc thú làm khi máy quá tải.
enum Strain: String, Codable, CaseIterable { case sleep, hide, none
    var title: String { switch self { case .sleep: "Cho thú đi ngủ"; case .hide: "Ẩn thú"; case .none: "Không làm gì" } }
}

/// Nhận biết máy quá tải: CPU cả máy bận lâu, máy nóng, hoặc sắp hết bộ nhớ.
/// Vào chậm, ra còn chậm hơn, để thú không thức ngủ liên tục lúc máy bận chập chờn.
struct Load {
    static let gap = 5.0                    // giây giữa hai lần xem
    private(set) var heavy = false
    private var hits = 0, prev: (busy: Double, total: Double)?

    /// Trả về true khi vừa đổi trạng thái. Cần bận 3 lần liền (15 giây) mới tính là quá tải, rảnh 6 lần liền (30 giây) mới thôi.
    mutating func feed(cpu: Double, hot: Bool, full: Bool) -> Bool {
        let over = hot || full || cpu > (heavy ? 0.65 : 0.85)
        hits = over != heavy ? hits + 1 : 0
        guard hits >= (heavy ? 6 : 3) else { return false }
        heavy = over; hits = 0; return true
    }
    mutating func tick() -> Bool {
        var i = host_cpu_load_info(), n = mach_msg_type_number_t(MemoryLayout<host_cpu_load_info>.size / MemoryLayout<integer_t>.size), cpu = 0.0
        let host = mach_host_self(); defer { mach_port_deallocate(mach_task_self_, host) }
        let r = withUnsafeMutablePointer(to: &i) { $0.withMemoryRebound(to: integer_t.self, capacity: Int(n)) { host_statistics(host, HOST_CPU_LOAD_INFO, $0, &n) } }
        if r == KERN_SUCCESS {
            let t = i.cpu_ticks, busy = Double(t.0) + Double(t.1) + Double(t.3), total = busy + Double(t.2)      // thứ tự: user, system, idle, nice
            if let p = prev, total > p.total { cpu = ((busy - p.busy) / (total - p.total)).clamped(0, 1) }
            prev = (busy, total)
        }
        var level: Int32 = 1, size = MemoryLayout<Int32>.size; sysctlbyname("kern.memorystatus_vm_pressure_level", &level, &size, nil, 0)      // 1 ổn, 2 cảnh báo, 4 nguy cấp
        let heat = ProcessInfo.processInfo.thermalState
        return feed(cpu: cpu, hot: heat == .serious || heat == .critical, full: level >= 4)
    }
}
