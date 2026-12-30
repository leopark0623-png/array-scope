// Offline minimax schedule compiler for the moving-latency example.
// Input is the two progress durations at each phase, in phase order.
#include <algorithm>
#include <array>
#include <iostream>
#include <limits>
#include <map>

namespace {
constexpr int period = 2112;
using Times = std::array<int, period>;
using Plan = std::array<int, 3>;
using Group = std::map<int, int>;  // first free phase -> nominal multiplicity
constexpr int inf = std::numeric_limits<int>::max();

struct Record {
    int peak = inf;
    long long total = std::numeric_limits<long long>::max();
    Plan plan{};
};

struct Compiler {
    std::array<Times, 64> run{};   // clocks for N consecutive warm jobs
    Times lower{};
    std::map<int, Group> buckets;
    Group reachable;

    bool read(int error) {
        for (int p = 0; p < period; ++p) {
            int delayed;
            if (!(std::cin >> run[1][p] >> delayed)) return false;
            for (int t : {run[1][p], delayed}) {
                if (t < 3 || t > 65533 || (p+t)%2) return false;
                int q = (p+t)%period;
                ++reachable[q];
                for (int bin = (t-error)/8; bin <= (t+error)/8; ++bin)
                    buckets[bin][q] += (bin == t/8);
            }
        }
        std::cin >> std::ws;
        if (!std::cin.eof()) return false;
        for (int n = 2; n <= 63; ++n)
            for (int p = 0; p < period; ++p) {
                int t = run[n-1][p];
                run[n][p] = t+run[1][(p+t)%period];
            }
        return true;
    }

    int suffix(int q, Plan s) const {
        auto [a,b,c] = s;
        int t = run[a-1][q]+2;
        t += run[b-a][(q+t)%period]+2;
        t += run[c-b][(q+t)%period]+2;
        return t+run[64-c][(q+t)%period];
    }

    template<class F> void enumerate(int first, F visit) const {
        for (int a = first; a <= 61; ++a)
            for (int b = a+1; b <= 62; ++b)
                for (int c = b+1; c <= 63; ++c) visit(Plan{a,b,c});
    }

    Record solve(const Group &group, int cap) const {
        Record best;
        enumerate(2, [&](Plan s) {
            int peak = 0;
            long long total = 0;
            for (auto [q, weight] : group) {
                int loss = suffix(q,s)-lower[q];
                peak = std::max(peak, loss);
                if (peak > cap) return;
                total += static_cast<long long>(weight)*loss;
            }
            if (cap == inf ? peak < best.peak : total < best.total)
                best = {peak,total,s};
        });
        return best;
    }

    void print() {
        lower.fill(inf);
        // The ideal scheduler may pause immediately after job one.
        enumerate(1, [&](Plan s) {
            for (const auto &entry : reachable) {
                int q = entry.first;
                lower[q] = std::min(lower[q], suffix(q,s));
            }
        });
        int cap = 0;
        for (const auto &entry : buckets)
            cap = std::max(cap, solve(entry.second,inf).peak);
        std::cout << cap << '\n';
        for (const auto &[bin,group] : buckets) {
            auto answer = solve(group,cap);
            std::cout << bin;
            for (int j : answer.plan) std::cout << ' ' << j;
            std::cout << '\n';
        }
    }
};
}

int main() {
    int error;
    Compiler compiler;
    if (!(std::cin >> error) || (error != 0 && error != 2) ||
        !compiler.read(error)) return 2;
    compiler.print();
}
