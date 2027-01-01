// Explore the reachable product of the real controller and two monitors.
// Per channel 0 = free, 1 = held, 2 = held after a denied opportunity.
#include "../src/stream_pins.hpp"
#include <array>
#include <iostream>
#include <set>
#include <vector>

using State = std::array<int,3>;
using arrayscope::FairBus;

int main() {
    std::vector<State> queue{{0,0,0}};
    std::set<State> seen{queue.front()};
    int edges = 0;
    for (std::size_t i = 0; i < queue.size(); ++i) {
        const auto [owed, read, write] = queue[i];
        if (owed != (read == 2)) throw std::logic_error("wrong owner");
        for (int mask = 0; mask < 16; ++mask) {
            const bool rv = mask & 1, wv = mask & 2;
            if ((read && !rv) || (write && !wv)) continue; // stable valid
            const bool rs = mask & 4, ws = mask & 8;
            FairBus dut{bool(owed)};
            const bool w = dut.grant_write(rs, wv && ws);
            const bool r = rv && rs && !w;
            if (int(w)+int(r) != int((rv && rs) || (wv && ws)) ||
                (w && !(wv && ws))) throw std::logic_error("illegal grant");
            dut.advance(rv && rs,w);
            auto monitor = [](int old, bool valid, bool slot, bool won) {
                if (!valid || won) return 0;
                if (slot && old == 2) throw std::logic_error("second loss");
                return slot ? 2 : std::max(old,1);
            };
            State next{dut.owed, monitor(read,rv,rs,r), monitor(write,wv,ws,w)};
            if (seen.insert(next).second) queue.push_back(next);
            ++edges;
        }
    }
    std::cout << seen.size() << " reachable states, " << edges
              << " legal transitions checked\n";
}
