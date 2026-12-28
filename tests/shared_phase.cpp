// Exercise the selector directly. Each attempt accepts one largest tile
// and three clipped tiles. Only the predicted lane gets a correct address
// in one copy. In the other copy, only that lane gets a wrong address.
#include "address_watch.hpp"
#include <iostream>
#include <sstream>
#include <set>

using namespace arrayscope;

static void check(const AddressWatch& watch, int count, int errors) {
    std::ostringstream out;
    watch.report(out);
    const auto expected = "\"compared\":" + std::to_string(count)
                        + ",\"mismatches\":" + std::to_string(errors) + ",";
    if (out.str().find(expected)==std::string::npos)
        throw std::logic_error(out.str());
}

static int sweep(int d, int width) {
    Config cfg;
    cfg.size = d;
    cfg.bandwidth = width;
    cfg.watch_address = 7;
    const int n = d+1, size = 4*d*d;
    const int period = std::min(width,size);
    AddressWatch clean(cfg), bad(cfg);
    std::vector<bool> seen(size);
    int transfers = 0;
    for (int gen=0; gen<period; ++gen) {
        clean.begin(gen,n,n);
        bad.begin(gen,n,n);
        int rank = gen * (d==1 ? 4 : 1);  // At d=1 all tiles have maximum area.
        for (int y=0; y<n; y+=d) {
            for (int x=0; x<n; x+=d) {
                const int w = std::min(n-x,d);
                const int bytes = 4*w*std::min(n-y,d);
                for (int base=0; base<bytes; base+=width) {
                    const int len = std::min(width,bytes-base);
                    const int pick = (rank%period)%len;
                    for (int lane=0; lane<len; ++lane) {
                        const int off = base+lane, word = off/4;
                        const int address = 4*((y+word/w)*n+x+word%w)+off%4;
                        if (lane==pick && bytes==size) seen[off] = true;
                        clean.observe(transfers,lane==0,address^(lane!=pick),len);
                        bad.observe(transfers,lane==0,address^(lane==pick),len);
                    }
                    ++transfers;
                }
                if (bytes==size) ++rank;
            }
        }
    }
    check(clean,transfers,0);
    check(bad,transfers,transfers);
    if (std::find(seen.begin(),seen.end(),false)!=seen.end())
        throw std::logic_error("missing byte");
    return transfers;
}

int main() {
    int cases = 0, transfers = 0;
    for (int d=1; d<=16; ++d) {
        std::set<int> widths{4*d*d-1,4*d*d,65536};
        for (int w=1; w<=32; ++w) widths.insert(w);
        for (int w : widths) {
            transfers += sweep(d,w);
            ++cases;
        }
    }
    std::cout << cases << " geometries, " << transfers << " accepted transfers per copy\n";
}
