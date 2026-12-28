// Exercise the state sampler on every supported active rectangle and depth.
#include "../src/mesh_taps.hpp"
#include <iostream>

#include <string_view>

int main(int argc, char** argv) {
    using namespace arrayscope;
    constexpr int side = 16;
    if (argc==2 && std::string_view(argv[1])=="--plans") {
        for (int p=1; p<=side; ++p) {
            std::cout << p << " 0 0";
            for (int offset : fixed_taps(p)) std::cout << ' ' << offset;
            std::cout << '\n';
        }
        for (int h=1; h<=side; ++h) for (int w=1; w<=side; ++w)
            for (int k=1; k<=128; ++k) {
                std::cout << h << ' ' << w << ' ' << k;
                for (int offset : tile_taps(side,h,w,k)) std::cout << ' ' << offset;
                std::cout << '\n';
            }
        return 0;
    }
    if (argc!=1) return 4;
    Mesh mesh(side,true);
    TapActivity fixed(side,true), planned(side,false);
    const std::vector<Token> idle(2*side);
    int peak = 0;
    int total = 0;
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
            fixed.clear();
            planned.clear();
            int gap = 0;
            if (mesh_phase(mesh,tile,side)!=0) return 1;
            for (int s=0; s<depth+h+w-2; ++s) {
                mesh.tick_cached(depth,tile,s,zeros);
                ++advances;
                for (TapActivity* observer : {&fixed,&planned}) {
                    if (!observer->sample(mesh,tile,mesh.boundary()) ||
                        observer->sample(mesh,tile,idle)) {
                        std::cerr << "pulse error at " << h << ' ' << w << ' ' << depth
                                  << ' ' << s+1 << '\n';
                        return 5;
                    }
                }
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
            if (planned.taps()!=tile_taps(side,h,w,depth)) return 6;
            peak = std::max(peak,int(planned.taps().size()));
            total += int(planned.taps().size());
            blind_shapes += gap>0;
            missed += gap;
        }
    }
    std::cout << fixed.taps().size() << " fixed, " << peak << " peak planned, "
              << total << " total planned across shapes, zero misses or false holds\n";
    std::cout << blind_shapes << " shapes with gaps, " << missed << " silent advances" << '\n';
    std::cout << shapes << " shapes, " << advances << " advances\n";
    return 0;
}
