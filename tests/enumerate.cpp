// Exercise the actual mesh, byte port and output sink for every permutation.
// Input is a whitespace-delimited list of small configurations from test_phase.py.
#include "../src/stream.hpp"
#include <iostream>
#include <numeric>

using namespace arrayscope;

int main() {
    std::ios::sync_with_stdio(false);
    int m, k, n;
    Config cfg;
    while (std::cin >> m >> k >> n >> cfg.size >> cfg.cache >> cfg.bandwidth
                    >> cfg.stage >> cfg.stalls >> cfg.read_ready >> cfg.write_ready) {
        if (m<1 || m>128 || n<1 || n>128 || k<1 || k>128 ||
            cfg.size<1 || cfg.size>16 || cfg.cache<2 || cfg.cache>128 ||
            cfg.bandwidth<1 || cfg.bandwidth>65536 || cfg.stage<0 || cfg.stage>4096)
            return 2;
        for (const auto& mask : {cfg.read_ready,cfg.write_ready})
            if (mask.size()>64 || mask.find_first_not_of("01")!=std::string::npos ||
                mask.find('1')==std::string::npos) return 2;
        int total = ((m+cfg.size-1)/cfg.size)*((n+cfg.size-1)/cfg.size);
        if (total>8) return 2;
        Problem p{m,k,n,Matrix(m,std::vector<int>(k)),Matrix(k,std::vector<int>(n))};
        for (int i=0; i<m; ++i)
            for (int q=0; q<k; ++q) p.a[i][q]=(9*i+7*q+3*i*q+4)%17-8;
        for (int q=0; q<k; ++q)
            for (int j=0; j<n; ++j) p.b[q][j]=(5*q+11*j+q*j+3)%19-9;
        Matrix reference(m,std::vector<int>(n));
        for (int i=0; i<m; ++i)
            for (int j=0; j<n; ++j)
                for (int q=0; q<k; ++q) reference[i][j]+=p.a[i][q]*p.b[q][j];

        Config route=cfg;
        route.order="custom";
        route.stage=0;
        route.path.resize(total);
        std::iota(route.path.begin(),route.path.end(),0);
        do {
            Stream stream(p,cfg,schedule(p,route));
            if (stream.run(nullptr)!=reference) return 1;
            std::cout << stream.stats().cycles << ' ' << stream.stats().read_bytes << '\n';
        } while (std::next_permutation(route.path.begin(),route.path.end()));
    }
    return std::cin.eof() ? 0 : 2;
}
