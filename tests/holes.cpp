// Batch-drive the production stream. Every row starts with a cold two-slot cache.
#include "../src/stream.hpp"
#include <iostream>
using namespace arrayscope;

int main() try {
    int m,k,n;
    if (!(std::cin>>m>>k>>n) || m!=24 || k!=16 || n!=24)
        throw std::invalid_argument("expected 24 16 24");
    Problem job{m,k,n,Matrix(m,std::vector<int>(k)),Matrix(k,std::vector<int>(n))};
    for (Matrix* panel : {&job.a,&job.b})
        for (auto& row : *panel) for (int& x : row)
            if (!(std::cin>>x) || x< -128 || x>127)
                throw std::invalid_argument("invalid INT8");
    std::cin >> std::ws;
    if (!std::cin.eof()) throw std::invalid_argument("extra input");
    Matrix expected(m,std::vector<int>(n));
    for (int r=0;r<m;++r)
        for (int c=0;c<n;++c)
            for (int q=0;q<k;++q) expected[r][c]+=job.a[r][q]*job.b[q][c];

    // -1,-1 = clean. -1,b = one missing slot. a,b = an unordered pair.
    Config cfg;
    cfg.order="snake";
    cfg.resume=true;
    cfg.cache=2;
    cfg.bandwidth=2;
    for (int a=-1;a<63;++a) for (int b=a<0 ? -1 : a+1;b<64;++b) {
        cfg.read_ready.assign(64,'1');
        if (a>=0) cfg.read_ready[a]='0';
        if (b>=0) cfg.read_ready[b]='0';
        for (int p : {6,8}) {
            cfg.size=p;
            cfg.stage=0;
            auto route=schedule(job,cfg);
            for (int s=0;s<=(p==6 ? 52 : 18);s+=2) {
                cfg.stage=s;
                Stream model(job,cfg,route);
                if (model.run(nullptr)!=expected) throw std::logic_error("wrong product");
                const auto& stats=model.stats();
                if (stats.read_bytes!=(p==6 ? 1632 : 1280) || stats.write_bytes!=2304)
                    throw std::logic_error("unexpected traffic");
                std::cout << a << ' ' << b << ' ' << p << ' ' << s << ' '
                          << stats.cycles << ' ' << stats.blocked << ' '
                          << stats.drain << ' ' << stats.prefetched << '\n';
            }
        }
    }
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
