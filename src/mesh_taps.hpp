#pragma once
#include "mesh_phase.hpp"

namespace arrayscope {

// Offsets within a p-by-p mesh. On diagonal d, the cells with both
// coordinates positive form a path. Its odd-indexed vertices cover
// every adjacent pair with a minimum number of taps.
inline std::vector<int> fixed_taps(int p) {
    if (p<1 || p>16) throw std::invalid_argument("invalid mesh side");
    std::vector<int> result;
    for (int d=2; d<=2*p-2; ++d) {
        const int first = std::max(1,d-p+1);
        const int last = std::min(p-1,d-1);
        for (int r=first+1; r<=last; r+=2)
            result.push_back(r*p+(d-r));
    }
    return result;
}

// Cover each block of K unobserved advances from its first clock.
// The bottom cell and its upper-right neighbor lie on that diagonal.
// Pick the one already present in the fixed pool.
inline std::vector<int> tile_taps(int p, int h, int w, int k) {
    if (p<1 || p>16 || h<1 || h>p || w<1 || w>p || k<1 || k>128)
        throw std::invalid_argument("invalid tap geometry");
    std::vector<int> result;
    for (int c=std::max(h,w)+k-h; c<w-1; c+=k) {
        const int r = h-1;
        const int first = std::max(1,r+c-p+1);
        const int up = (r-first)%2==0;
        result.push_back((r-up)*p+c+up);
    }
    return result;
}

// Observe activity on a validated packed wavefront. No step counter,
// requested enable or advance flag is supplied to this sampler.
class TapActivity {
    const int side;
    const bool fixed;
    MeshActivity endpoints;
    std::vector<int> offsets;
    std::vector<int> previous;
    int depth = 0;
    bool planned = false;

public:
    TapActivity(int p, bool universal) : side(p), fixed(universal) {
        if (fixed) offsets = fixed_taps(side);
        clear();
    }
    void clear() {
        endpoints.clear();
        depth = 0;
        planned = false;
        if (!fixed) offsets.clear();
        previous.assign(offsets.size(),0);
    }
    const std::vector<int>& taps() const { return offsets; }

    bool sample(const Mesh& mesh, const Tile& t, const std::vector<Token>& lanes) {
        if (!fixed && !planned) {
            if (lanes[0].q>=0) ++depth;
            // Empty lanes may mean a hold. The first nonempty transfer
            // without west lane zero reveals K. Every tile needing extra
            // taps has such a transfer, before those cells receive data.
            else if (std::any_of(lanes.begin(),lanes.end(),
                                 [](const Token& x){ return x.q>=0; })) {
                offsets = tile_taps(side,t.h,t.w,depth);
                previous.assign(offsets.size(),0);
                planned = true;
            }
        }
        bool pulse = endpoints.sample(mesh,t,side,lanes);
        // Update every selected bit even when a different tap has fired.
        for (std::size_t i=0; i<offsets.size(); ++i) {
            const int now = mesh.cells()[offsets[i]].count & 1;
            pulse |= now != previous[i];
            previous[i] = now;
        }
        return pulse;
    }
};
} // namespace arrayscope
