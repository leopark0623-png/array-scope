// Compiled against a temporary copy of model.hpp with only additions gated.
#include <array>
#include <iostream>
#include <string>
static std::array<bool,256> omit{};
static constexpr bool sum_only = true;
#include "sum_moments.hpp"
using namespace arrayscope;

void sample(const Mesh& mesh, bool detail) {
    const auto m = sum_moments(mesh,true);
    std::cout << m.total << ' ' << m.weighted << ' ' << m.squared;
    if (detail) {
        for (int i=0;i<4;++i) std::cout << ' ' << mesh.cells()[i].sum;
    }
    std::cout << '\n';
}

int main() try {
    std::ios::sync_with_stdio(false);
    int p;
    if (!(std::cin>>p) || (p!=4 && p!=16)) throw std::invalid_argument("bad size");
    const bool detail = p==4;
    const int h = detail ? 1 : p;
    const int k = h+p-1;
    Problem job{h,k,p,Matrix(h,std::vector<int>(k,1)),Matrix(k,std::vector<int>(p))};
    Tile tile{};
    tile.h=h;
    tile.w=p;
    // At advance K the product at (r,c) uses term K-1-r-c.
    for (int i=0;i<h*p;++i) {
        int x;
        if (!(std::cin>>x) || x < -128 || x > 127) throw std::invalid_argument("bad value");
        job.b[k-1-i/p-i%p][i%p]=x;
    }
    Mesh before(p);
    if (detail) {
        // Keep a complete trace across reset, two holds and retirement.
        for (int mask=0;mask<16;++mask) {
            Mesh mesh(p);
            int step=0;
            for (char action : std::string("R110110111")) {
                if (action=='1') {
                    if (step==k-1)
                        for (int i=0;i<4;++i) omit[i]=(mask>>i)&1;
                    mesh.tick(job,tile,step++,Panels{});
                    omit.fill(false);
                }
                sample(mesh,true);
            }
            Matrix result(h,std::vector<int>(p));
            mesh.retire(tile,result,k);
        }
    } else {
        for (int q=0;q<k-1;++q) before.tick(job,tile,q,Panels{});
        const auto advance = [&](Mesh& mesh) {
            if (mesh.tick(job,tile,k-1,Panels{})!=p*p)
                throw std::logic_error("incomplete wave");
        };
        Mesh clean=before;
        advance(clean);
        sample(clean,false);
        for (int i=0;i<p*p;++i) for (int j=i+1;j<p*p;++j) {
            Mesh mesh=before;
            omit[i]=omit[j]=true;
            advance(mesh);
            omit.fill(false);
            for (int z=0;z<p*p;++z) {
                const auto& pe=mesh.cells()[z];
                const auto& expected=(z==i || z==j) ? before : clean;
                if (pe.sum!=expected.cells()[z].sum || pe.count!=clean.cells()[z].count)
                    throw std::logic_error("fault mismatch");
            }
            sample(mesh,false);
        }
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
