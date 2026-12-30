// Reverse cost-to-go oracle. Bit 62 is the first boundary. On a tie,
// the larger mask places the first differing pause earlier.
#include <algorithm>
#include <array>
#include <string>
#include <cstdint>
#include <iostream>
#include <limits>
#include <vector>

namespace {
constexpr int period = 2112;
struct Answer {
    int clocks = std::numeric_limits<int>::max();
    std::uint64_t ways = 0;
    std::uint64_t mask = 0;
};
}

// Independent minimax check for the 64-job example. Use every initial
// phase and policy, step one job at a time and stop a candidate only when
// its current lower bound is strictly worse than the second best score.
void robust(const int *warm, const int *delayed, const std::vector<Answer> &suffix) {
    struct Scenario { int p, lower; };
    std::vector<Scenario> scenarios;
    for (int p = 0; p < period; ++p) {
        for (int t : {warm[p], delayed[p]}) {
            int q = (p+t)%period;
            scenarios.push_back({q, suffix[3*period+q].clocks});
        }
    }
    using Score = std::array<int, 4>;
    Score best{100000000, 0, 0, 0}, second = best;
    int uniform = 0;
    for (int a = 1; a <= 61; ++a)
        for (int b = a+1; b <= 62; ++b)
            for (int c = b+1; c <= 63; ++c) {
                bool baseline = a == 16 && b == 32 && c == 48;
                int worst = 0;
                for (auto scenario : scenarios) {
                    int t = 0;
                    for (int j = 1; j < 64; ++j) {
                        if (j == a || j == b || j == c) t += 2;
                        t += warm[(scenario.p+t)%period];
                    }
                    worst = std::max(worst, t-scenario.lower);
                    if (!baseline && worst > second[0]) break;
                }
                if (baseline) uniform = worst;
                Score item{worst, a, b, c};
                if (item < best) { second = best; best = item; }
                else if (item < second) second = item;
            }
    for (auto score : {best, second})
        for (auto value : score) std::cout << value << ' ';
    std::cout << uniform << '\n';
}

int main(int argc, char **argv) {
    if (argc > 2 || (argc == 2 && std::string(argv[1]) != "--robust")) return 2;
    int jobs, budget, width;
    if (!(std::cin >> jobs >> budget >> width) || jobs < 1 || jobs > 64 ||
        budget < 0 || budget >= jobs || width < 1 || width > 65535) return 2;
    int warm[period], delayed[period];
    for (int p = 0; p < period; ++p) {
        if (!(std::cin >> warm[p] >> delayed[p])) return 2;
        for (int t : {warm[p], delayed[p]})
            if (t < 1 || t > 1000000 || (p + t) % 2) return 2;
    }
    std::cin >> std::ws;
    if (!std::cin.eof()) return 2;

    std::vector<Answer> suffix((budget+1)*period);
    std::fill_n(suffix.begin(), period, Answer{0, 1, 0});
    for (int j = jobs-1; j >= 1; --j) {
        std::vector<Answer> layer(suffix.size());
        for (int left = 0; left <= std::min(budget, jobs-j); ++left) {
            for (int p = 0; p < period; ++p) {
                auto &out = layer[left*period+p];
                for (int use = 0; use <= std::min(left, 1); ++use) {
                    int wait = use*width;
                    int cost = wait + warm[(p+wait)%period];
                    auto tail = suffix[(left-use)*period+(p+cost)%period];
                    if (!tail.ways) continue;
                    tail.clocks += cost;
                    tail.mask |= std::uint64_t(use) << (63-j);
                    if (tail.clocks < out.clocks) out = tail;
                    else if (tail.clocks == out.clocks) {
                        // At most C(63,31) schedules, which fits in uint64_t.
                        out.ways += tail.ways;
                        out.mask = std::max(out.mask, tail.mask);
                    }
                }
            }
        }
        suffix.swap(layer);
    }
    if (argc == 2) {
        if (jobs != 64 || budget != 3 || width != 2) return 2;
        robust(warm, delayed, suffix);
        return 0;
    }
    for (int p = 0; p < period; ++p) {
        for (int t : {warm[p], delayed[p]}) {
            auto a = suffix[budget*period+(p+t)%period];
            std::cout << t+a.clocks << ' ' << a.ways << ' ' << a.mask << '\n';
        }
    }
}
