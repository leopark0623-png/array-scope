// Perturb physical PE registers after a dense MAC. Clone the clean prefix
// before each trial so that every recorder sees the same first 30 advances.
#include "flight.hpp"
#include <iostream>
using namespace arrayscope;

int main() {
    constexpr int d=16, k=31;
    const Problem p{d,k,d,Matrix(d,std::vector<int>(k,-128)),
                          Matrix(k,std::vector<int>(d,127))};
    Tile tile{};
    tile.h = tile.w = d;
    Mesh mesh(d);
    Flight base, narrow(13), wide(263);
    Panels inputs{};
    for (int step=0; step<k; ++step) {
        int active = mesh.tick(p,tile,step,inputs);
        if (step==k-1) {
            if (active!=d*d) return 1;
            break;
        }
        for (auto* f : {&base,&narrow,&wide}) {
            f->sample(mesh,p,tile,d,step,0,0,true);
            if (f->first_clock()!=-1) return 2;
        }
    }
    auto trial = [&](int i,int j,int delta) {
        // mesh is mutable. Only the test writes through the inspection view.
        auto& a = const_cast<PE&>(mesh.cells().at(i));
        auto& b = const_cast<PE&>(mesh.cells().at(j<0 ? i : j));
        a.sum += delta;
        if (j>=0) b.sum -= delta;
        std::cout << i << ' ' << j << ' ' << delta;
        for (auto* before : {&base,&narrow,&wide}) {
            Flight f = *before;
            f.sample(mesh,p,tile,d,k-1,0,0,true);
            std::cout << ' ' << f.last_word() << ' ' << f.first_clock();
        }
        std::cout << '\n';
        if (j>=0) b.sum += delta;
        a.sum -= delta;
    };
    for (int delta : {-514,-257,257,514}) {
        for (int i=0; i<d*d; ++i) {
            trial(i,-1,delta);
            for (int j=i+1; j<d*d; ++j) trial(i,j,delta);
        }
    }
}
