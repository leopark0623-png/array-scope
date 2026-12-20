// Drive the production Mesh directly. One reset edge starts each new tile.
// Input is the bounded integer stream produced by verify/edges.py.
#include "model.hpp"
#include <iostream>
using namespace arrayscope;

static int bounded(int lo, int hi) {
    int x;
    if (!(std::cin >> x) || x < lo || x > hi)
        throw std::invalid_argument("invalid probe input");
    return x;
}

static Matrix matrix(int rows, int cols) {
    Matrix v(rows, std::vector<int>(cols));
    for (auto& row : v)
        for (int& x : row) x = bounded(-128, 127);
    return v;
}

int main() try {
    std::ios::sync_with_stdio(false);
    const int d = bounded(1,16);
    const int epochs = bounded(1,256);
    Mesh mesh(d);
    int clock = 0;
    std::cout << "clock,row,col,e_valid,east,s_valid,south,sum\n";
    auto snapshot = [&] {
        if ((clock+1)*d*d > 200000) throw std::invalid_argument("probe too long");
        int pos = 0;
        for (const auto& pe : mesh.cells()) {
            std::cout << clock << ',' << pos/d << ',' << pos%d << ','
                      << (pe.east.q>=0) << ',' << pe.east.value << ','
                      << (pe.south.q>=0) << ',' << pe.south.value << ',' << pe.sum << '\n';
            ++pos;
        }
        ++clock;
    };
    for (int i=0; i<epochs; ++i) {
        int h=bounded(1,d), k=bounded(1,128), w=bounded(1,d);
        Problem p{h,k,w,matrix(h,k),matrix(k,w)};
        Tile t{};
        t.h=h;
        t.w=w;
        mesh.clear();
        snapshot();
        int step=0, length=bounded(0,200000);
        for (int j=0; j<length; ++j) {
            if (bounded(0,1)) {
                if (step>=h+k+w-2) throw std::invalid_argument("too many steps");
                mesh.tick(p,t,step++,Panels{});
            }
            snapshot();
        }
    }
    std::cin >> std::ws;
    if (!std::cin.eof()) throw std::invalid_argument("unexpected trailing input");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
