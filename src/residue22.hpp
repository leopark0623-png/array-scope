#pragma once
#include <cstdint>

namespace arrayscope {
// A dot product starts at zero and takes at most 128 signed INT8 products.
// Only the low bits feed the next addition. Decode at observation or retirement.
class Residue22 {
    static constexpr std::uint32_t modulus = 1u << 22;
    std::uint32_t bits = 0;
public:
    void operator+=(std::int32_t product) {
        bits = (bits + static_cast<std::uint32_t>(product)) & (modulus - 1);
    }
    std::uint32_t raw() const { return bits; }
    operator std::int32_t() const {
        // 0x200000 can mean +2097152. The negative endpoint is unreachable.
        const auto value = static_cast<std::int32_t>(bits);
        return bits > modulus/2 ? value - static_cast<std::int32_t>(modulus) : value;
    }
};
} // namespace arrayscope
