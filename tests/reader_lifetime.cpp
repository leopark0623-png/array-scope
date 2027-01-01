// Drive the actual two-bank allocation guard on every edge, including
// the last transfer. The top-level example has only two publications.
#include "../src/sink.hpp"
#include <iostream>
#include <sstream>
using namespace arrayscope;

static void require(bool ok) {
    if (!ok) throw std::logic_error("reader lifetime mismatch");
}

int main() {
    Tile tile{};
    tile.h = 1;
    tile.w = 2;
    int trials = 0;
    for (int pattern=1; pattern<256; ++pattern) {
        for (int swap=1; swap<=12; ++swap) {
            for (int width : {1,2,3}) {
                Config cfg;
                cfg.reader_start = 0;
                cfg.reader_width = width;
                cfg.reader_ready = "00000000";
                for (int i=0;i<8;++i)
                    if (pattern & (1<<i)) cfg.reader_ready[i]='1';
                OutputSink sink;
                sink.begin(0,1,2,{tile});
                sink.accept(0,0,0,{0,0,0,128,255,255,255,127});
                sink.commit(0);
                sink.begin(1,1,2,{tile});
                sink.accept(1,0,0,{1,0,0,0,2,0,0,0});
                int remaining = 2;
                bool free = false;
                for (int t=0;t<16;++t) {
                    if (t==swap) sink.commit(1);
                    sink.read_edge(t,cfg);
                    if (pattern & (1<<(t%8))) remaining -= width;
                    if (t<swap) continue;
                    require(sink.snapshot()==Matrix{{1,2}});
                    try {
                        sink.begin(2,1,2,{tile});
                        free = true;
                    } catch (const std::logic_error& e) {
                        require(std::string(e.what())=="old output bank still in use");
                    }
                    require(free==(remaining<=0));
                    if (free) break;
                }
                require(free);
                std::ostringstream log;
                sink.report_reader(log,cfg);
                require(log.str().find("-2147483648")!=std::string::npos);
                require(log.str().find("2147483647")!=std::string::npos);
                ++trials;
            }
        }
    }
    std::cout << trials << " allocation and release checks passed\n";
}
