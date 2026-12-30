#pragma once
#include <cstdint>

namespace arrayscope {
// Separate tag generators for alternative links. Each end indexes
// its local schedule from zero, independent of the other end's counter.
enum class Code { Toggle, Mod4, SquareFree, AlwaysReady, Joint, Samples, Identity };

constexpr unsigned marker(Code code, unsigned index) {
    if (code == Code::Toggle) return index % 2;
    if (code == Code::Mod4) return index % 4;
    if (code == Code::AlwaysReady) return "010201202103132"[index] - '0';
    if (code == Code::Joint) return "010210120230212"[index] - '0';
    if (code == Code::Samples) return "012342523262372"[index] - '0';
    if (code == Code::Identity) return index;
    return "010201202101201"[index] - '0';
}

struct RetryEvent {
    unsigned tag;
    unsigned residue;
};

class RetryIntegrity {
    const Code code;
    unsigned count = 0;
    std::uint32_t payload = 0;
    bool mismatch = false;

public:
    explicit RetryIntegrity(Code c) : code(c) {}

    void receive(RetryEvent event) {
        if (count == 15 || event.residue > 63) {
            mismatch = true;
            return;
        }
        if (event.tag != marker(code,count)) mismatch = true;
        if ((8275u >> count) & 1u) // slots 1, 2, 5, 7, 14
            payload = (payload << 6) | event.residue;
        ++count;
    }

    bool rejected() const { return mismatch || count != 15; }
    std::uint32_t samples() const { return payload; }
};
} // namespace arrayscope
