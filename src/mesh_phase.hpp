#pragma once
#include "model.hpp"

namespace arrayscope {
// Sample only post-edge mesh state. Walk the top row, then the right
// column, visiting each active anti-diagonal once. Before drain the
// origin has counted every step. During drain each empty leading
// diagonal contributes one more step. A clear leaves count zero.
inline int mesh_phase(const Mesh& mesh, const Tile& tile, int p) {
    const auto& cells = mesh.cells();
    const int origin = cells.front().count & 1;
    for (int d=0; d<tile.h+tile.w-1; ++d) {
        const int col = std::min(d,tile.w-1);
        const int row = d-col;
        if (cells[row*p+col].east.q >= 0) return origin ^ (d & 1);
    }
    return origin;
}

// Sample once per non-reset edge. Pass current lane tokens (all invalid
// during a hold), never the previous contents of the boundary registers.
class MeshActivity {
    int last = 0;
public:
    void clear() { last = 0; }

    bool sample(const Mesh& mesh, const Tile& t, int p, const std::vector<Token>& lanes) {
        const int bit = mesh.cells()[(t.h-1)*p+t.w-1].count & 1;
        const bool product = bit != last;
        last = bit;
        return product || std::any_of(lanes.begin(), lanes.end(),
                                     [](const Token& x) { return x.q >= 0; });
    }
};
} // namespace arrayscope
