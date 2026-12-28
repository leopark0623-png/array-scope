#pragma once
#include "model.hpp"
#include <array>
#include <cstdint>

namespace arrayscope {
// Four 9-bit fields, degree zero first in the least significant bits.
// Reduce signed values before multiplying, keeping each term below 65537.
inline std::uint64_t compact_sample(const Mesh& mesh) {
    std::array<unsigned,4> totals{};
    unsigned index = 0;
    for (const auto& pe : mesh.cells()) {
        unsigned term = (pe.sum % 257 + 257) % 257;
        for (auto& total : totals) {
            total += term;
            term = term * index % 257;
        }
        ++index;
    }
    std::uint64_t word = 0;
    for (int degree=3; degree>=0; --degree)
        word = (word << 9) | (totals[degree] % 257);
    return word;
}
} // namespace arrayscope
