// Exercise the state sampler on every supported active rectangle and depth.
#include "../src/mesh_phase.hpp"
#include <iostream>

int main() {
    using namespace arrayscope;
    constexpr int side = 16;
    Mesh mesh(side,true);
    MeshActivity activity;
    int blind_shapes = 0, missed = 0;
    Panels zeros;
    zeros.a.resize(side*128);
    zeros.b.resize(side*128);
    int shapes = 0, advances = 0;
    for (int h=1; h<=side; ++h) for (int w=1; w<=side; ++w) {
        Tile tile{};
        tile.h=h;
        tile.w=w;
        for (int depth=1; depth<=128; ++depth) {
            ++shapes;
            mesh.clear();
            activity.clear();
            int gap = 0;
            if (mesh_phase(mesh,tile,side)!=0) return 1;
            for (int s=0; s<depth+h+w-2; ++s) {
                mesh.tick_cached(depth,tile,s,zeros);
                ++advances;
                const bool detected = activity.sample(mesh,tile,side,mesh.boundary());
                // Zero-based advance s. Check both ends of the uncovered interval.
                const bool blind = s >= depth+std::max(h,w)-1 && s < h+w-2;
                if (detected==blind) return 2;
                gap += !detected;
                if (mesh_phase(mesh,tile,side)!=((s+1)&1)) {
                    std::cerr << "phase mismatch at H W K step " << h << ' '
                              << w << ' ' << depth << ' ' << s+1 << '\n';
                    return 1;
                }
            }
            if (gap!=std::max(0,std::min(h,w)-depth-1)) return 3;
            blind_shapes += gap>0;
            missed += gap;
        }
    }
    std::cout << blind_shapes << " shapes with gaps, " << missed << " silent advances" << '\n';
    std::cout << shapes << " shapes, " << advances << " advances\n";
    return 0;
}
