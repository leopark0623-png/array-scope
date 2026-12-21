// Batch-drive the production stream. Every row starts with a cold two-slot cache.
#include "../src/stream.hpp"
#include <iostream>
#include <charconv>
using namespace arrayscope;

int main(int argc, char** argv) try {
    // Without a shift, retain the original read-only sweep and row format.
    int shift=-1;
    if (argc!=1) {
        if (argc!=3 || std::string(argv[1])!="--shift")
            throw std::invalid_argument("usage: holes [--shift 0..63]");
        std::string value=argv[2];
        const char* end=value.data()+value.size();
        auto parsed=std::from_chars(value.data(),end,shift);
        if (parsed.ec!=std::errc{} || parsed.ptr!=end || shift<0 || shift>=64)
            throw std::invalid_argument("expected a write shift in 0..63");
    }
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
    for (int a=(shift<0 ? -1 : 0);a<63;++a) for (int b=a<0 ? -1 : a+1;b<64;++b) {
        cfg.read_ready.assign(64,'1');
        if (a>=0) cfg.read_ready[a]='0';
        if (b>=0) cfg.read_ready[b]='0';
        if (shift>=0) {
            cfg.write_ready.assign(64,'1');
            cfg.write_ready[(a+shift)%64]='0';
            cfg.write_ready[(b+shift)%64]='0';
        }
        for (int p : {6,8}) {
            cfg.size=p;
            cfg.stage=0;
            auto route=schedule(job,cfg);
            const int first=shift<0 ? 0 : (p==6 ? 52 : 14);
            for (int s=first;s<=(p==6 ? 52 : 18);s+=2) {
                cfg.stage=s;
                Stream model(job,cfg,route);
                if (model.run(nullptr)!=expected) throw std::logic_error("wrong product");
                const auto& stats=model.stats();
                if (stats.read_bytes!=(p==6 ? 1632 : 1280) || stats.write_bytes!=2304)
                    throw std::logic_error("unexpected traffic");
                std::cout << a << ' ' << b << ' ' << p << ' ' << s << ' '
                          << stats.cycles << ' ' << stats.blocked << ' '
                          << stats.drain << ' ' << stats.prefetched;
                if (shift>=0) std::cout << ' ' << stats.store_waits;
                std::cout << '\n';
            }
        }
    }
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
