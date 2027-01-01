// Exercise the production gate and the two output banks together.
// Start with a visible value. Cancel after each possible blocked prefix.
#include "../src/stream_pins.hpp"
#include "../src/sink.hpp"
#include <iostream>
using namespace arrayscope;

static void require(bool ok) {
    if (!ok) throw std::logic_error("permission or visible bank mismatch");
}

int main() {
    int trials = 0;
    for (bool observed : {false,true}) {
        for (int pattern=0; pattern<256; ++pattern) {
            for (int reset=0; reset<=8; ++reset) {
                OutputSink sink;
                CommitGate gate;
                Tile tile{};
                tile.h = tile.w = 1;
                auto prepare = [&](int generation,int value) {
                    sink.begin(generation,1,1,{tile});
                    sink.accept(generation,0,0,{value,0,0,0});
                };
                prepare(0,7);
                sink.commit(0);
                prepare(1,42);
                int generation=1, offered=0, visible=7;
                for (int t=0; t<=10; ++t) {
                    require(sink.snapshot()==Matrix{{visible}});
                    if (t==reset) {
                        require(sink.abort(generation)==4);
                        gate.cancel();
                        require(!gate.armed && sink.snapshot()==Matrix{{7}});
                        prepare(++generation,99);
                        offered=t+1;
                        continue;
                    }
                    // Force opportunities after the eight arbitrary bits.
                    const bool slot = t>=8 || ((pattern>>t)&1);
                    const bool fire = gate.fire(slot,observed);
                    require(fire==(slot && (!observed || t>offered)));
                    gate.sample(fire,observed);
                    if (fire) {
                        sink.commit(generation);
                        visible=generation==1 ? 42 : 99;
                        break;
                    }
                    require(sink.buffered()==4 && sink.visible()==0);
                }
                require(!gate.armed && visible!=7 && sink.visible()==generation);
                require(sink.snapshot()==Matrix{{visible}});
                ++trials;
            }
        }
    }
    std::cout << trials << " gate and retained-bank scenarios passed\n";
}
