// Exhaust every legal sequence of per-beat delays on a small synthetic job.
// The last write varies fastest. Print one elapsed clock count per script.
#include "../src/stream.hpp"
#include <iostream>
#include <map>

using namespace arrayscope;

int main(int argc, char** argv) {
    Config cfg;
    cfg.trace = argc==2 && std::string(argv[1])=="--timeline";
    // Envelope mode bins all outcomes by total blocked clocks and elapsed time.
    bool envelope = argc==2 && std::string(argv[1])=="--envelope";
    bool custom = envelope || (argc==2 && std::string(argv[1])=="--path");
    if (argc>1 && !cfg.trace && !custom) return 2;
    int m,k,n,r,w;
    if (!(std::cin >> m >> k >> n >> cfg.size >> cfg.cache >> cfg.bandwidth
          >> cfg.stage >> cfg.stalls >> r >> w)) return 2;
    if (m<1 || k<1 || n<1 || m>16 || k>16 || n>16 || cfg.size<1 || cfg.size>16 ||
        cfg.cache<2 || cfg.cache>128 || cfg.bandwidth<1 || cfg.bandwidth>65536 ||
        cfg.stage<0 || cfg.stage>4096 || r<0 || r>63 || w<0 || w>63) return 2;
    if (custom) {
        cfg.order="custom";
        int rows=(m+cfg.size-1)/cfg.size, cols=(n+cfg.size-1)/cfg.size;
        std::vector<bool> used(rows*cols);
        cfg.path.resize(rows*cols);
        for (int& id : cfg.path) {
            if (!(std::cin >> id) || id<0 || id>=rows*cols || used[id]) return 2;
            used[id]=true;
        }
        std::string extra;
        if (std::cin >> extra) return 2;
    }
    Problem p{m,k,n,Matrix(m,std::vector<int>(k)),Matrix(k,std::vector<int>(n))};
    for (int i=0; i<m; ++i)
        for (int q=0; q<k; ++q) p.a[i][q]=(9*i+7*q+3*i*q+4)%17-8;
    for (int q=0; q<k; ++q)
        for (int j=0; j<n; ++j) p.b[q][j]=(5*q+11*j+q*j+3)%19-9;
    Matrix expected(m,std::vector<int>(n));
    for (int i=0; i<m; ++i)
        for (int j=0; j<n; ++j)
            for (int q=0; q<k; ++q) expected[i][j]+=p.a[i][q]*p.b[q][j];

    Config serial=cfg;
    serial.stage=0;
    const auto route=schedule(p,serial);
    cfg.scripted=cfg.resume=true;
    cfg.read_waits.resize(route.stats.load);
    cfg.write_waits.resize(route.stats.store);
    if (cfg.trace && (m!=1 || k!=3 || n!=4 || cfg.size!=1 || cfg.cache!=2 ||
                      cfg.bandwidth!=4 || cfg.stage!=3 || cfg.stalls || r!=3 || w!=1))
        return 2;
    int total=1;
    for (int i=0; i<route.stats.load+route.stats.store; ++i) {
        total *= 1+(i<route.stats.load ? r : w);
        if (total>(envelope ? 1000000 : 100000)) return 2;
    }
    std::map<std::pair<int,int>,int> bins;
    for (int code=0; code<total; ++code) {
        int rest=code, blocked=0;
        auto unpack = [&](std::vector<int>& delays, int limit) {
            for (auto it=delays.rbegin(); it!=delays.rend(); ++it) {
                *it=rest%(limit+1);
                rest/=limit+1;
                blocked+=*it;
            }
        };
        unpack(cfg.write_waits,w);
        unpack(cfg.read_waits,r);
        Stream stream(p,cfg,route);
        if (stream.run(nullptr)!=expected || stream.stats().blocked!=blocked) return 1;
        if (envelope) {
            if (stream.stats().read_bytes!=route.stats.read_bytes ||
                stream.stats().peak>cfg.stage) return 1;
            ++bins[{blocked,stream.stats().cycles}];
            continue;
        }
        if (cfg.trace) {
            // Four characters per clock for the browser fixture.
            for (const auto& f : stream.samples()) {
                const auto& b = f.beat;
                std::string phase(f.phase);
                char mesh = phase=="mac" ? char('0'+f.tile) : '-';
                char event = !b.valid() ? '-' : !f.ready ? 'w' : phase=="drain" ? 'd' :
                             b.panel=='C' ? 's' : 'r';
                std::cout << mesh << event << b.panel << (b.valid()?char('0'+b.tile):'-');
            }
        } else {
            std::cout << stream.stats().cycles;
        }
        std::cout << '\n';
    }
    if (envelope) {
        std::cout << route.stats.read_bytes << ' ' << total << '\n';
        for (auto [key,count] : bins)
            std::cout << key.first << ' ' << key.second << ' ' << count << '\n';
    }
}
