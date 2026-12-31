// Read moving and stationary (warm, delayed) durations, in phase order.
// The boundary counts completed jobs. No bank or port phase restarts there.
#include "../src/paired_pause.hpp"
#include <algorithm>
#include <array>
#include <iostream>

namespace {
using Control = arrayscope::PairedPause;
using Input = Control::Input;
constexpr int period = 2112, jobs = 64, inf = 100000000;
using Times = std::array<std::array<int,2>,period>;
using Layer = std::array<std::array<int,4>,period>;
using Calendars = std::array<Times,2>;

struct Batch {
    const Calendars &tables;
    int initial, cut;

    const Times &at(int job) const {
        return tables[initial ^ (job >= cut)];
    }

    // State after a commit, before the next optional two-clock pause.
    Layer reverse() const {
        Layer cost{}, next{};
        for (auto &r : cost) r = {0,inf,inf,inf};
        for (int j = jobs-1; j >= 1; --j) {
            const auto &rows = at(j);
            for (int q = 0; q < period; ++q) {
                int t = rows[q][0], u = 2+rows[(q+2)%period][0];
                for (int k = 0; k <= 3; ++k) {
                    int value = t+cost[(q+t)%period][k];
                    if (k) value = std::min(value,u+cost[(q+u)%period][k-1]);
                    next[q][k] = std::min(value,inf);
                }
            }
            cost.swap(next);
        }
        return cost;
    }

    int fixed(int now) const {
        for (int j = 2; j < jobs; ++j) {
            if (j == 17 || j == 32 || j == 51) now += 2;
            now += at(j)[now%period][0];
        }
        return now;
    }

    int replay(int now, Control control) const {
        for (int j = 2; j < jobs; ++j) {
            now += at(j)[now%period][0];
            now += control.commit();
        }
        return now;
    }
};

struct Stats {
    long long clean = 0;
    int peak = -1, over = 0, worse = 0, count = 0;
    std::array<int,4> witness{};
    void add(int loss, int relative, int p, int d, int e, int f, int weight, bool nominal) {
        count += weight;
        if (nominal) clean += loss;
        if (loss > 1248) over += weight;
        if (relative > 0) worse += weight;
        if (loss > peak) {
            peak = loss;
            witness = {p,d,e,f};
        }
    }
};

void audit(const Batch &batch) {
    const auto lower = batch.reverse();
    std::array<Stats,3> stats{};
    for (int p = 0; p < period; ++p) {
        for (int d : {0,1}) {
            int t = batch.at(0)[p][d], q = (p+t)%period;
            int u = batch.at(1)[q][0], now = p+t+u;
            int ideal = p+t+lower[q][3], fixed = batch.fixed(now);
            // Both tables ignore low bits. Partition [-2,2] exactly at bin edges.
            for (int e = -2; e <= 2;) {
                int end = std::min(2,e+63-(t+e)%64);
                for (int f = -2; f <= 2;) {
                    int last = std::min(2,f+15-(u+f)%16);
                    int weight = (end-e+1)*(last-f+1);
                    bool nominal = e <= 0 && end >= 0 && f <= 0 && last >= 0;
                    std::array<int,3> elapsed{
                        batch.replay(now,Control(Input::compact,t+e,u+f)),
                        batch.replay(now,Control(Input::guarded,t+e,u+f)),fixed};
                    for (int i = 0; i < 3; ++i) {
                        if (elapsed[i] < ideal) throw std::logic_error("invalid lower bound");
                        stats[i].add(elapsed[i]-ideal,elapsed[i]-fixed,p,d,e,f,weight,nominal);
                    }
                    f = last+1;
                }
                e = end+1;
            }
        }
    }
    for (int i = 0; i < 3; ++i) {
        const auto &s = stats[i];
        if (s.count != period*2*25) throw std::logic_error("missing cases");
        std::cout << batch.initial << ',' << batch.cut << ',' << i << ',' << s.clean
                  << ',' << s.peak << ',' << s.over << ',' << s.worse;
        for (int v : s.witness) std::cout << ',' << v;
        std::cout << '\n';
    }
}
}

int main() {
    Calendars tables{};
    for (auto &calendar : tables)
        for (int p = 0; p < period; ++p)
            for (int &v : calendar[p])
                if (!(std::cin >> v) || v < 3 || v > 65533 || (p+v)%2) return 2;
    std::cin >> std::ws;
    if (!std::cin.eof()) return 2;
    std::cout << "initial,cut,policy,clean_sum,peak,above_1248,slower_than_fixed,phase,delayed,e,f\n";
    for (int initial : {0,1})
        for (int cut = 1; cut <= jobs; ++cut)
            audit({tables,initial,cut});
}
