// Compiled against a temporary copy of model.hpp with only additions gated.
#include <array>
#include <iostream>
#include <string>
static std::array<bool,256> omit{};
static constexpr bool sum_only = true;
#include "sum_moments.hpp"
#include "compact.hpp"
using namespace arrayscope;

void sample(const Mesh& mesh, int width, bool compact) {
    const auto m = sum_moments(mesh,true);
    std::cout << m.total << ' ' << m.weighted << ' ' << m.squared;
    if (compact) std::cout << ' ' << compact_sample(mesh);
    if (width) {
        for (int i=0;i<width;++i) std::cout << ' ' << mesh.cells()[i].sum;
    }
    std::cout << '\n';
}

int main(int argc, char** argv) try {
    std::ios::sync_with_stdio(false);
    const bool compact = argc==2 && std::string(argv[1])=="--compact";
    int p, left=1;
    if (compact && (!(std::cin>>left) || left < -128 || left > 127))
        throw std::invalid_argument("bad scale");
    if (!(std::cin>>p) || (p!=(compact ? 5 : 4) && p!=16)) throw std::invalid_argument("bad size");
    const bool detail = p!=16;
    const int h = detail ? 1 : p;
    const int k = h+p-1;
    Problem job{h,k,p,Matrix(h,std::vector<int>(k,left)),Matrix(k,std::vector<int>(p))};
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
        const std::string controls = p==5 ? "R11011101111" : "R110110111";
        for (int mask=0;mask<(1<<p);++mask) {
            Mesh mesh(p);
            int step=0;
            for (char action : controls) {
                if (action=='1') {
                    if (step==k-1)
                        for (int i=0;i<p;++i) omit[i]=(mask>>i)&1;
                    mesh.tick(job,tile,step++,Panels{});
                    omit.fill(false);
                }
                sample(mesh,p,compact);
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
        sample(clean,0,compact);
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
            if (compact) {
                // Independent one-bit probes on the actual edge, for replay controls.
                for (int z=0;z<p*p;++z)
                    if (mesh.cells()[z].sum==before.cells()[z].sum) std::cout << z << ' ';
            }
            sample(mesh,0,compact);
        }
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
