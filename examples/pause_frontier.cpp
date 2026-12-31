// Trade window regret against full-period regret with one or two noisy observations.
#include "../src/pause_history.hpp"
#include <iostream>
#include <string>
#include <set>
#include <tuple>
#include <vector>

namespace {
using Control = arrayscope::PauseRevision;
using Plan = Control::Plan;
constexpr int period = 2112, inf = 100000000;
using Row = std::array<int,period>;
using Tables = std::array<Row,2>;
struct Loss {
    int window = 0, full = 0;
    void include(Loss other) {
        window = std::max(window,other.window);
        full = std::max(full,other.full);
    }
};
using Scores = std::vector<Loss>;

struct World {
    int phase, cut, ideal;
    bool local;
};

// Remaining clocks before job j, indexed by absolute phase and gaps left.
// The common reference may pause after job 3, independent of our sample time.
Row reference(const Tables &warm, int cut, std::vector<Row> &tail) {
    std::array<Row,4> cost{}, next{};
    for (int b = 1; b <= 3; ++b) cost[b].fill(inf);
    for (int j = 64; j >= 3; --j) {
        for (int p = 0; p < period; ++p) {
            int t = warm[j<=cut][p], q = (p+t)%period;
            for (int b = 0; b <= 3; ++b) {
                int rest = cost[b][q];
                if (j < 64 && b) rest = std::min(rest,2+cost[b-1][(q+2)%period]);
                next[b][p] = t+rest;
            }
        }
        cost.swap(next);
        tail[j] = cost[0];
    }
    return cost[3];
}

struct Compiler {
    const Tables &warm;
    int sample;
    std::vector<Plan> plans;
    std::vector<World> worlds;
    std::map<std::pair<int,int>,Scores> byTime;
    Scores fixed;

    Compiler(const Tables &w, const Row &first, int m, int firstJob=0) : warm(w), sample(m) {
        for (int a=m+1; a<=61; ++a)
            for (int b=a+1; b<=62; ++b)
                for (int c=b+1; c<=63; ++c) plans.push_back({a,b,c});
        fixed.resize(plans.size());
        std::map<int,bool> phases;
        for (int p=0; p<period; ++p) {
            int q = p+first[p];
            q = (q+warm[1][q%period])%period;
            phases[q] |= (2015<=p && p<=2017);
        }
        std::vector<Row> tail(65);
        for (int cut=2; cut<=64; ++cut) {
            Row ideal = reference(warm,cut,tail);
            // Identical readings and next phase imply identical suffix choices.
            // Within this cut retain the worst offset separately for each scope.
            std::map<std::tuple<int,int,int>,Loss> offsets;
            for (auto [q,local] : phases) {
                worlds.push_back({q,cut,ideal[q],local});
                int now=q, t=0, early=0;
                for (int j=3; j<=m; ++j) {
                    t=warm[j<=cut][now%period];
                    if (j==firstJob) early=t;
                    now+=t;
                }
                int delta=now-q-ideal[q];
                auto it=offsets.try_emplace({early,t,now%period},Loss{-inf,-inf}).first;
                it->second.include({local ? delta : -inf,delta});
            }
            for (auto [key,delta] : offsets) {
                auto [early,duration,start]=key;
                auto &scores=byTime.try_emplace({early,duration},plans.size()).first->second;
                // Extend uninterrupted segments incrementally in triple order.
                size_t i=0;
                int x=start;
                for (int a=m+1; a<=61; ++a) {
                    x+=warm[a<=cut][x%period];
                    int y=x+2;
                    for (int b=a+1; b<=62; ++b) {
                        y+=warm[b<=cut][y%period];
                        int z=y+2;
                        for (int c=b+1; c<=63; ++c) {
                            z+=warm[c<=cut][z%period];
                            int rest=z+2-start+tail[c+1][(z+2)%period];
                            scores[i++].include({delta.window+rest,delta.full+rest});
                        }
                    }
                }
            }
        }
        for (const auto &entry : byTime)
            for (size_t i=0; i<plans.size(); ++i) fixed[i].include(entry.second[i]);
    }

    Loss replay(const Control::Policy &policy, bool missing) const {
        Loss measured;
        Control initial(policy);
        for (auto w : worlds) {
            for (int e=-2; e<=(missing ? -2 : 2); ++e) {
                auto control=initial;
                int now=w.phase;
                for (int j=3; j<=64; ++j) {
                    int t=warm[j<=w.cut][now%period];
                    now+=t+control.commit(!missing && j==sample ? t+e : -1);
                }
                int loss=now-w.phase-w.ideal;
                measured.include({w.local ? loss : 0,loss});
            }
        }
        return measured;
    }

    static size_t choose(const Scores &scores,int cap) {
        size_t best=scores.size();
        for (size_t i=0; i<scores.size(); ++i) {
            if (scores[i].window > cap) continue;
            if (best==scores.size() || std::tie(scores[i].full,scores[i].window) <
                std::tie(scores[best].full,scores[best].window)) best=i;
        }
        return best;
    }

    // Combine exact duration pairs into all reachable joint and marginal bins.
    using Policy = arrayscope::HistoryPolicy;
    using Grid = std::map<Policy::Key,Scores>;
    static void merge(Scores &dst,const Scores &src) {
        if (dst.empty()) dst=src;
        else for (size_t i=0; i<src.size(); ++i) dst[i].include(src[i]);
    }

    void history(int jointJob=0) const {
        Grid raw;
        std::set<int> alphabet;
        auto bins=[](int t) {
            std::set<int> out{-1};
            for (int e=-2; e<=2; ++e) out.insert((t+e)/16);
            return out;
        };
        for (auto &[times,row] : byTime)
            for (int a : bins(times.first)) {
                if (a>=0) alphabet.insert(a);
                for (int b : bins(times.second)) merge(raw[{a,b}],row);
            }
        // Fix the smallest bin at zero to remove bit-complement symmetry.
        for (unsigned mask=0; mask<(1u<<(alphabet.size()-1)); ++mask) {
            Policy p;
            unsigned bits=mask*2;
            for (int a : alphabet) {
                p.encoder[a]=bits&1;
                bits>>=1;
            }
            Grid compact;
            for (auto &[k,row] : raw)
                merge(compact[{k.first<0 ? -1 : p.encoder.at(k.first),k.second}],row);
            emitGrid(compact,p,jointJob);
        }
        emitGrid(raw,{},jointJob);
    }

    // A missing input must not disqualify a feasible two-report policy.
    // Find a separate minimax window limit for each availability pattern.
    static int availability(Policy::Key k) {
        return (k.first<0)+2*(k.second<0);
    }

    void emitGrid(const Grid &grid,Policy p,int jointJob) const {
        if (!jointJob) {
            for (int cap : {572,588}) emitHistory(grid,p,cap,{cap,cap,inf,inf});
            return;
        }
        p.first_job=jointJob;
        std::array<int,4> limits{};
        for (auto &[k,row] : grid) {
            int best=inf;
            for (Loss v : row) best=std::min(best,v.window);
            int d=availability(k);
            limits[d]=std::max(limits[d],best);
        }
        // Zero requests the minimum local loss. Positive caps apply to
        // valid pairs only. Keep the fallback plans fixed across trials.
        for (int cap : {0,588,612,750}) {
            if (cap && cap<limits[0]) continue;
            auto trial=limits;
            if (cap) trial[0]=cap;
            emitHistory(grid,p,cap,trial);
        }
    }

    void emitHistory(const Grid &grid,Policy p,int cap,const std::array<int,4> &limits) const {
        std::array<Loss,4> peaks{};
        for (auto &[k,row] : grid) {
            size_t i=choose(row,limits[availability(k)]);
            if (i==row.size()) return;
            peaks[availability(k)].include(row[i]);
            p.entries[k]=plans[i];
        }
        p.validate();
        std::cout << cap << ' ' << p.encoder.size();
        for (auto [bin,bit] : p.encoder) std::cout << ' ' << bin << ' ' << bit;
        for (auto peak : peaks) std::cout << ' ' << peak.window << ' ' << peak.full;
        for (auto &[k,plan] : p.entries)
            std::cout << ' ' << k.first << ' ' << k.second << ' '
                      << plan[0] << ' ' << plan[1] << ' ' << plan[2];
        std::cout << '\n';
    }

    void solve(int width) const {
        std::map<int,Scores> bins;
        for (auto &[times,row] : byTime) {
            int t=times.second;
            for (int b=(t-2)/width; b<=(t+2)/width; ++b) {
                auto &scores=bins.try_emplace(b,plans.size()).first->second;
                for (size_t i=0; i<plans.size(); ++i) scores[i].include(row[i]);
            }
        }
        // Each branch is independent once the local ceiling is fixed.
        // A branch can improve only at one of its attainable local losses.
        std::set<int> ceilings;
        for (auto &entry : bins)
            for (Loss v : entry.second) ceilings.insert(v.window);
        size_t fallback=choose(fixed,inf);
        Control::Policy policy{sample,sample,width,plans[fallback],{}};
        Loss absent=replay(policy,true);
        if (absent.full!=fixed[fallback].full || absent.window!=fixed[fallback].window)
            throw std::logic_error("fallback mismatch");
        int prior=inf;
        for (int cap : ceilings) {
            Loss peak;
            policy.branches.clear();
            for (const auto &[bin,row] : bins) {
                size_t i=choose(row,cap);
                if (i==row.size()) break;
                peak.include(row[i]);
                policy.branches.emplace(bin,plans[i]);
            }
            if (policy.branches.size()!=bins.size() || peak.full>=prior) continue;
            Loss actual=replay(policy,false);
            if (actual.window!=cap || actual.full!=peak.full)
                throw std::logic_error("frontier mismatch");
            prior=peak.full;
            auto emit=[](Plan p){ for (int j:p) std::cout << ' ' << j; };
            std::cout << sample << ' ' << width << ' ' << cap << ' ' << prior << ' '
                      << absent.window << ' ' << absent.full;
            emit(policy.fallback);
            for (auto &[b,p] : policy.branches) {
                std::cout << ' ' << b;
                emit(p);
            }
            std::cout << '\n';
        }
    }
};
}

int main(int argc,char **argv) {
    const bool joint=argc==2 && std::string(argv[1])=="--joint";
    if (argc>2 || (argc==2 && !joint && std::string(argv[1])!="--history")) return 2;
    Tables warm{};
    Row first{};
    for (int p=0; p<period; ++p) {
        if (!(std::cin >> warm[0][p] >> warm[1][p] >> first[p])) return 2;
        for (int t : {warm[0][p],warm[1][p],first[p]})
            if (t<3 || t>65533) return 2;
    }
    if (argc==2) {
        // Bound the exhaustive partition search to this experiment's alphabet.
        for (auto &row : warm)
            for (int t : row) if (t<881 || t>964) return 2;
        if (joint) {
            Row moving{};
            for (int &t : moving)
                if (!(std::cin>>t) || t<3 || t>65533) return 2;
            int job;
            if (!(std::cin>>job) || job<3 || job>=18 || !(std::cin>>std::ws).eof()) return 2;
            Tables swapped{warm[1],warm[0]};
            Compiler both(warm,first,18,job), reverse(swapped,moving,18,job);
            for (auto &[key,row] : reverse.byTime)
                Compiler::merge(both.byTime[key],row);
            both.history(job);
        } else {
            if (!(std::cin >> std::ws).eof()) return 2;
            Compiler(warm,first,18,6).history();
        }
        return 0;
    }
    int sample;
    if (!(std::cin >> sample) || sample<3 || sample>60) return 2;
    std::set<int> widths;
    while (std::cin >> std::ws && !std::cin.eof()) {
        int w;
        if (!(std::cin >> w) || w<1 || w>65535 || !widths.insert(w).second) return 2;
    }
    if (widths.empty()) return 2;
    Compiler compiler(warm,first,sample);
    for (int w : widths) compiler.solve(w);
}
