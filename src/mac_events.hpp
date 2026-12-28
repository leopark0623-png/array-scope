#pragma once
#include "model.hpp"

namespace arrayscope {
// Each PE toggles its count LSB on a completed MAC, including a zero product.
// XOR is linear, so a single previous nine-bit sample suffices for differencing.
class MacEvents {
    unsigned previous = 0;
public:
    void clear() { previous = 0; }

    unsigned sample(const Mesh& mesh) {
        unsigned state = 0, index = 0;
        for (const auto& pe : mesh.cells()) {
            if (pe.count & 1) state ^= 256u | index;
            ++index;
        }
        const unsigned changes = previous ^ state;
        previous = state;
        return changes;
    }
};
} // namespace arrayscope
