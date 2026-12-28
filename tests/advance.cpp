// Exercise the production Mesh with an intentionally movable global advance.
// Each line of output contains the observed parity (including reset) and sums.
#include "model.hpp"
#include <iostream>
using namespace arrayscope;

static int sample(const Mesh& mesh, int n) {
    const auto& cells = mesh.cells();
    auto bit = [&](int i) { return static_cast<unsigned>(cells.at(i).sum) & 1u; };
    unsigned value = bit(0);
    if (n >= 2) value ^= bit(n*n-1);
    if (n >= 3) value ^= bit(n-1);
    return static_cast<int>(value);
}

int main() try {
    int n, calibrated, shift;
    if (!(std::cin >> n >> calibrated >> shift) || n < 1 || n > 16 ||
        (calibrated != 0 && calibrated != 1) || shift < -1 || shift >= 255)
        throw std::invalid_argument("bad setup");
    Matrix a(n,std::vector<int>(n)), b=a;
    for (int i=0; i<n; ++i) for (int j=0; j<n; ++j) {
        a[i][j] = (i+j)%2 ? -3 : 127;
        b[i][j] = (i+j)%2 ? 5 : -1;
    }
    if (calibrated && n>=3) a[0][n-1]=-128;
    Problem problem{n,n,n,a,b};
    Tile tile{};
    tile.h=tile.w=n;
    Mesh mesh(n);
    std::string control;
    int runs=0;
    while (std::cin >> control) {
        if (++runs>4096 || control.size()>256 || control.find_first_not_of("01")!=std::string::npos ||
            std::count(control.begin(),control.end(),'1') != 3*n-2)
            throw std::invalid_argument("expected a full tile");
        if (shift>=0) {
            if (shift+1>=int(control.size()) || control.substr(shift,2)!="10")
                throw std::invalid_argument("expected advance then hold");
            std::swap(control[shift],control[shift+1]);
        }
        mesh.clear();
        std::string capture(1, char('0'+sample(mesh,n)));
        int step=0;
        for (char go : control) {
            if (go=='1') mesh.tick(problem,tile,step++,Panels{});
            capture.push_back(char('0'+sample(mesh,n)));
        }
        Matrix out(n,std::vector<int>(n));
        mesh.retire(tile,out,n);
        std::cout << capture;
        for (const auto& row : out) for (int x : row) std::cout << ' ' << x;
        std::cout << '\n';
    }
    if (!runs) throw std::invalid_argument("empty experiment");
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
