// Offline minimax compiler for a calibrated batch. The running controller
// receives neither the starting phase nor the time of the memory change.
#include "../src/pause_revision.hpp"
#include <iostream>
#include <limits>
#include <utility>
#include <vector>

namespace {
using Control = arrayscope::PauseRevision;
using Plan = Control::Plan;
using Policy = Control::Policy;
constexpr int period = 2112, infinity = std::numeric_limits<int>::max();
using Times = std::array<std::array<std::array<int,2>,period>,2>;

struct Model {
    Times times{};
    int phase, initial, delayed;

    int duration(int job, int cut, int now) const {
        return times[initial ^ (job > cut)][now%period][job == 1 && delayed];
    }
    int read(const Plan &plan, int cut, int sample) const {
        int now = phase;
        for (int j = 1; j < sample; ++j) {
            now += duration(j,cut,now);
            if (std::binary_search(plan.begin(),plan.end(),j)) now += 2;
        }
        return duration(sample,cut,now);
    }
    int simulate(Policy const &policy, int cut, int error) const {
        Control control(policy);
        int now = phase;
        for (int j = 1; j <= 64; ++j) {
            int t = duration(j,cut,now);
            now += t;
            if (j >= 3) now += control.commit(j == policy.sample ? t+error : -1);
        }
        return now-phase;
    }
};

struct Answer {
    int loss = infinity;
    Plan plan{};
    void offer(int value, Plan p) {
        if (value < loss) *this = {value,p};
    }
};

Plan prefix(Plan plan, int locked) {
    for (auto &x : plan) if (x > locked) x = 0;
    return plan;
}

struct Study {
    const Model &model;
    std::vector<int> cuts;
    std::vector<Plan> plans;
    std::vector<int> scores, ideal;

    Study(const Model &m, bool pair) : model(m) {
        for (int c = 2; c <= 64; ++c)
            if (!pair || c == 2 || c == 64) cuts.push_back(c);
        ideal.assign(cuts.size(),infinity);
        for (int a = 3; a <= 61; ++a)
            for (int b = a+1; b <= 62; ++b)
                for (int c = b+1; c <= 63; ++c) {
                    plans.push_back({a,b,c});
                    for (size_t k = 0; k < cuts.size(); ++k) {
                        int now = m.phase;
                        for (int j = 1; j <= 64; ++j) {
                            now += m.duration(j,cuts[k],now);
                            if (j == a || j == b || j == c) now += 2;
                        }
                        scores.push_back(now-m.phase);
                        ideal[k] = std::min(ideal[k],scores.back());
                    }
                }
        for (size_t i = 0; i < scores.size(); ++i) scores[i] -= ideal[i%cuts.size()];
    }

    void solve(int sample, int locked, int width, bool wait) const {
        int best = infinity;
        Answer frozen;
        Policy winner{sample,locked,width,{},{}};
        // Lexicographic order makes every immutable prefix contiguous.
        for (size_t begin = 0, end; begin < plans.size(); begin = end) {
            Plan key = prefix(plans[begin],locked);
            end = begin+1;
            while (end < plans.size() && prefix(plans[end],locked) == key) ++end;
            if (wait && key[0]) continue;
            if (end == begin+1) {
                // No suffix choice remains. Skip dominated deterministic plans.
                auto row = scores.begin()+begin*cuts.size();
                int loss = *std::max_element(row,row+cuts.size());
                frozen.offer(loss,plans[begin]);
                if (loss >= best) continue;
            }
            std::map<int,std::vector<size_t>> possible;
            for (size_t k = 0; k < cuts.size(); ++k) {
                int t = model.read(plans[begin],cuts[k],sample);
                for (int bin = (t-2)/width; bin <= (t+2)/width; ++bin)
                    possible[bin].push_back(k);
            }
            Answer common;
            for (size_t i = begin; i < end; ++i) {
                auto row = scores.begin()+i*cuts.size();
                common.offer(*std::max_element(row,row+cuts.size()),plans[i]);
            }
            frozen.offer(common.loss,common.plan);
            Policy candidate{sample,locked,width,common.plan,{}};
            int worst = 0;
            for (const auto &[bin,indices] : possible) {
                Answer branch;
                for (size_t i = begin; i < end; ++i) {
                    int loss = 0;
                    for (size_t k : indices) loss = std::max(loss,scores[i*cuts.size()+k]);
                    branch.offer(loss,plans[i]);
                }
                candidate.branches[bin] = branch.plan;
                worst = std::max(worst,branch.loss);
            }
            if (worst < best) {
                best = worst;
                winner = std::move(candidate);
            }
        }
        int measured = 0;
        for (size_t k = 0; k < cuts.size(); ++k)
            for (int e = -2; e <= 2; ++e)
                measured = std::max(measured,model.simulate(winner,cuts[k],e)-ideal[k]);
        if (best != measured || best > frozen.loss) throw std::logic_error("replay mismatch");
        auto emit = [](Plan p) { for (int j : p) std::cout << ' ' << j; };
        std::cout << frozen.loss << ' ' << best;
        emit(frozen.plan);
        emit(winner.fallback);
        for (const auto &[bin,plan] : winner.branches) {
            std::cout << ' ' << bin;
            emit(plan);
        }
        std::cout << '\n';
    }
};
}

int main() {
    Model m;
    int pair;
    if (!(std::cin >> m.phase >> m.initial >> m.delayed >> pair) ||
        m.phase < 0 || m.phase >= period || (m.initial & ~1) ||
        (m.delayed & ~1) || (pair & ~1)) return 2;
    for (auto &calendar : m.times)
        for (auto &row : calendar)
            for (auto &t : row)
                if (!(std::cin >> t) || t < 3 || t > 65533) return 2;
    Study study(m,pair);
    for (int t : study.ideal) std::cout << t << ' ';
    std::cout << '\n';
    int sample, locked, width, wait;
    while (std::cin >> std::ws && !std::cin.eof()) {
        if (!(std::cin >> sample >> locked >> width >> wait) ||
            sample < 3 || sample > locked || locked > 63 || width < 1 ||
            width > 65535 || (wait & ~1) || (wait && locked > 60)) return 2;
        study.solve(sample,locked,width,wait);
    }
}
