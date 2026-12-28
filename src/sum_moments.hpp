#pragma once
#include "model.hpp"
#include <cstdint>

namespace arrayscope {
struct SumMoments {
    std::int64_t total = 0;
    std::int64_t weighted = 0;
    std::int64_t squared = 0;
};

// Sample all physical registers after the edge, including completed cells.
inline SumMoments sum_moments(const Mesh& mesh, bool square_index = false) {
    SumMoments result;
    std::int64_t index = 0;
    for (const auto& pe : mesh.cells()) {
        result.total += pe.sum;
        result.weighted += index * pe.sum;
        if (square_index) result.squared += index * index * pe.sum;
        ++index;
    }
    return result;
}
} // namespace arrayscope
