// Explore legal traffic a clock at a time using the production arbiter.
// Each age counts completed clocks for which VALID was held without a grant.
#include "../src/stream_pins.hpp"
#include <array>
#include <iostream>
#include <numeric>
#include <set>
#include <vector>

using Pair = std::array<int, 2>;
using States = std::set<std::array<int, 3>>;

int main() {
    std::string read, write;
    while (std::cin >> read >> write) {
        const int period = std::lcm(read.size(), write.size());
        std::vector<Pair> cold(period), steady(period);
        States layer{{0, 0, 0}};
        States boundary;
        for (int t = 0; ; ++t) {
            if (t % period == 0) {
                // An empty period can precede every path, so layers grow
                // monotonically. Identical boundary sets imply a fixed point.
                if (layer == boundary && t >= 3 * period) break;
                boundary = layer;
            }
            const bool rs = read[t % read.size()] == '1';
            const bool ws = write[t % write.size()] == '1';
            States next;
            for (auto [owed, a, b] : layer) {
                for (int rv = a != 0; rv <= 1; ++rv) {
                    for (int wv = b != 0; wv <= 1; ++wv) {
                        arrayscope::FairBus bus{bool(owed)};
                        const bool wg = bus.grant_write(rs, wv && ws);
                        const bool rg = rv && rs && !wg;
                        bus.advance(rv && rs, wg);
                        auto age = [&](int i, int old, bool valid, bool grant) {
                            if (!valid) return 0;
                            if (old >= 2 * period) throw std::logic_error("starvation");
                            if (!grant) return old + 1;
                            const int launch = t - old;
                            auto &peak = steady[launch % period][i];
                            peak = std::max(peak, old + 1);
                            if (launch < period) {
                                auto &first = cold[launch][i];
                                first = std::max(first, old + 1);
                            }
                            return 0;
                        };
                        next.insert({bus.owed, age(0, a, rv, rg), age(1, b, wv, wg)});
                    }
                }
            }
            layer.swap(next);
        }
        for (int i = 0; i < period; ++i)
            std::cout << cold[i][0] << ' ' << cold[i][1] << ' '
                      << steady[i][0] << ' ' << steady[i][1] << ' ';
        std::cout << '\n';
    }
}
