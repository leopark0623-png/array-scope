#pragma once
#include <cstdint>

namespace arrayscope {
enum class Isolation { Direct, Clamp, Hold };

struct MultiplierInputs {
    std::int8_t left = 0, right = 0;
    bool add = false;

    // Called only on an advance. Links and token accounting live in Mesh.
    void drive(Isolation mode, bool valid, int a, int b) {
        const bool useful = valid && a != 0 && b != 0;
        add = valid && (mode != Isolation::Hold || useful);
        if (mode == Isolation::Hold && !useful) return;
        const bool pass = mode == Isolation::Direct ? valid : useful;
        left = pass ? a : 0;
        right = pass ? b : 0;
    }
};
} // namespace arrayscope
