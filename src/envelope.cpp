// Fixed 24x16x24 INT8 job, snake order, two resident panels, 2 B/clock.
// Compose periodic tile transitions. This timing model does no arithmetic on MACs.
#include <algorithm>
#include <array>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
constexpr int period = 64;
struct Mask {
    int a, b; // -1 denotes an absent closure
    int count() const { return (a >= 0) + (b >= 0); }
    int finish(int clock, int beats) const {
        while (beats) {
            int phase = clock++ % period;
            if (phase != a && phase != b) --beats;
        }
        return clock;
    }
};

struct Transition {
    int elapsed;
    int next;
};
struct Table {
    // State 0 is a cold load. States 1..3 encode 0..2 missed prefetches.
    Transition active[period][4];
    int final_tile[period][4];
    int store[period];
};

Table compile(Mask mask, int side, int capacity) {
    Table t{};
    int panel = 8 * side;
    for (int start = 0; start < period; ++start) {
        t.store[start] = mask.finish(start, 2 * side * side) - start;
        for (int state = 0; state <= 3; ++state) {
            int demand = state ? panel - capacity + state - 1 : 2 * panel;
            int clock = mask.finish(start, demand);
            int stop = clock + 16 + 2 * side - 2;
            t.final_tile[start][state] = stop - start;
            int issued = 0;
            while (clock < stop && issued < capacity) {
                clock = mask.finish(clock, 1); // a held offer may cross stop
                ++issued;
            }
            int next = 1 + capacity - issued;
            if (next > 3) throw std::logic_error("prefetch state outside bound");
            t.active[start][state] = {std::max(stop, clock) - start, next};
        }
    }
    return t;
}

int run(const Table& read, const Table& write, int tiles) {
    int clock = 0, state = 0;
    for (int tile = 1; tile < tiles; ++tile) {
        auto step = read.active[clock % period][state];
        clock += step.elapsed;
        state = step.next;
        clock += write.store[clock % period];
    }
    clock += read.final_tile[clock % period][state];
    return clock + write.store[clock % period];
}

struct Summary {
    int wins = 0, ties = 0, losses = 0, low = 100000, high = -100000;
    Mask read{}, write{};
    int small = 0, large = 0;
    void record(Mask r, Mask w, int six, int eight) {
        int lead = six - eight;
        wins += lead > 0;
        ties += lead == 0;
        losses += lead < 0;
        high = std::max(high, lead);
        if (lead < low) {
            low = lead;
            read = r;
            write = w;
            small = six;
            large = eight;
        }
    }
};
}

int main(int argc, char** argv) {
    std::ios::sync_with_stdio(false);
    bool times = argc == 2 && std::string(argv[1]) == "--times";
    if (argc != 1 && !times) {
        std::cerr << "usage: envelope [--times]\n";
        return 2;
    }
    std::vector<Mask> masks{{-1,-1}};
    for (int b = 0; b < period; ++b) masks.push_back({-1,b});
    for (int a = 0; a < period; ++a)
        for (int b = a+1; b < period; ++b) masks.push_back({a,b});

    std::array<std::vector<Table>,4> tables;
    for (auto& group : tables) group.reserve(masks.size());
    for (Mask m : masks) {
        tables[0].push_back(compile(m,6,26));
        for (int k = 1; k <= 3; ++k) tables[k].push_back(compile(m,8,7+k));
    }
    Summary summary[3][3][3];
    for (std::size_t i = 0; i < masks.size(); ++i) {
        for (std::size_t j = 0; j < masks.size(); ++j) {
            int six = run(tables[0][i],tables[0][j],16);
            if (times) std::cout << six;
            for (int k = 1; k <= 3; ++k) {
                // All three large designs have identical store lengths.
                int eight = run(tables[k][i],tables[1][j],9);
                if (times) std::cout << ' ' << eight;
                summary[k-1][masks[i].count()][masks[j].count()].record(masks[i],masks[j],six,eight);
            }
            if (times) std::cout << '\n';
        }
    }
    if (times) return 0;
    std::cout << "stage8,reads_closed,writes_closed,wins8,ties,wins6,min_lead8,max_lead8,r0,r1,w0,w1,time6,time8\n";
    for (int k = 0; k < 3; ++k)
        for (int r = 0; r < 3; ++r)
            for (int w = 0; w < 3; ++w) {
                auto x = summary[k][r][w];
                std::cout << 16+2*k << ',' << r << ',' << w << ',' << x.wins << ','
                          << x.ties << ',' << x.losses << ',' << x.low << ',' << x.high
                          << ',' << x.read.a << ',' << x.read.b << ',' << x.write.a << ','
                          << x.write.b << ',' << x.small << ',' << x.large << '\n';
            }
}
