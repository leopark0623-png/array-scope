// Exact minimax search over the 990 late, two-switch futures of one launch.
#include "../src/registered_timer.hpp"
#include <algorithm>
#include <array>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

namespace {
constexpr int period=2112, phase=2017, inf=10000000;
using Row=std::array<int,period>;
using Plan=std::array<int,3>;
using Choice=std::pair<int,Plan>;
Row moving, cold, stationary;

struct Future {
    int cut, back, ideal=inf, delayed=inf;
    int duration=0, elapsed=0;
    std::vector<int> loss;

    Future(int a,int b) : cut(a),back(b) {
        // Tail after the final gap. No choice remains, so cache by clock phase.
        std::vector<Row> tail(66);
        auto time=[&](int job,int clock) {
            return (job>cut && job<=back ? stationary : moving)[clock%period];
        };
        for(int j=64;j>=4;--j)
            for(int p=0;p<period;++p) {
                int d=time(j,p);
                tail[j][p]=d+tail[j+1][(p+d)%period];
            }
        int first=phase+cold[phase];
        first+=time(2,first);
        for(int x=3;x<=61;++x) {
            first+=time(x,first);
            int second=first+2;
            for(int y=x+1;y<=62;++y) {
                int d=time(y,second);
                if(x==20 && y==33) duration=d;
                if(x==20 && y==39) elapsed=second+d-phase;
                second+=d;
                int third=second+2;
                for(int z=y+1;z<=63;++z) {
                    third+=time(z,third);
                    int total=third+2+tail[z+1][(third+2)%period]-phase;
                    ideal=std::min(ideal,total);
                    if(x>=19) {
                        delayed=std::min(delayed,total);
                        loss.push_back(total);
                    }
                }
            }
        }
        for(int &v:loss) v-=ideal;
    }
};

using Key=std::pair<int,int>;
using Table=std::map<Key,Choice>;

int bin(int report) {
    if(report< -1 || report==0 || report>65535)
        throw std::invalid_argument("expected a positive 16-bit clock count or -1");
    return report==-1 ? -1 : report/16;
}

// Misses whose old continuation exceeds the late-grid bound on early switches.
bool window_key(int d,int e) {
    return (d==57 && ((2241<=e && e<=2243) || (2246<=e && e<=2249) || e==2253))
        || (d==60 && 2249<=e && e<=2251);
}

bool in_window(int report) {
    return 26840<=report && report<26872;
}

// All report differences may now have four clocks of error. Decode the
// interval at job 35, so no raw timestamps are needed at the decision.
enum class Band { other, short_span, long_span, high_duration };

Band classify(int first,int span) {
    if(first==60 && 29612<=span && span<=29630) return Band::high_duration;
    if(first==57 || first==58) {
        if(29564<=span && span<=29572) return Band::short_span;
        if(29576<=span && span<=29644) return Band::long_span;
    }
    return Band::other;
}

// No calendar or start phase enters the runtime interface. Reports arrive
// after the indicated completion. The next job absorbs the lookup latency.
class Feedback {
    const Table &table;
    bool enabled, guard, windowed, timestamps, wide, match=false;
    Band band=Band::other;
    int done=0, first=-1, sample=0, start=-1;
    Plan plan{20,0,0};
    bool resolved=false;
    void resolve(int value) {
        bin(value);
        if(value<=10861) plan[2]=59;
        resolved=true;
    }
public:
    explicit Feedback(const Table &t,bool adapt=false,bool protect=false,bool watch=false,bool stamps=false,bool noisy=false)
        :table(t),enabled(adapt),guard(protect),windowed(watch),timestamps(stamps),wide(noisy) {}
    void accept51(int value) {
        if(sample!=51 || done<51 || done>=55 || resolved || value==-1)
            throw std::invalid_argument("unexpected response");
        resolve(value);
    }
    int request() const { return sample; }
    int commit(int report=-1) {
        int job=done+1;
        if(job>64) throw std::logic_error("batch complete");
        if(timestamps && (job==3 || job==35)) {
            // Raw counter samples can be zero. A missing endpoint disables the bit.
            if(report< -1 || report>65535) throw std::invalid_argument("invalid timestamp");
            if(job==3) start=report;
            else if(start!=-1 && report!=-1) {
                int elapsed=(report-start+65536)%65536;
                if(wide) band=classify(first,elapsed);
                match=29575<=elapsed && elapsed<=29645;
            }
        } else if(job==35 && windowed) {
            bin(report);
            match=in_window(report);
        } else if(job!=33 && job!=39 && job!=sample && report!=-1) throw std::invalid_argument("wrong job");
        if(job==33) first=bin(report);
        if(job==39) {
            int second=bin(report);
            auto it=table.find({first,second});
            if(enabled && it!=table.end()) {
                if(first==57 && (second==2196 || second==2197)) sample=47;
                if(first==57 && second==2199) sample=48;
                if(first==55 && second==2207) sample=55;
            }
            plan=(it==table.end() ? table.at({-1,-1}) : it->second).second;
            // A valid but unfamiliar measurement is different from a lost one.
            if(guard && it==table.end() && first>=0 && second>=0) {
                if(first==57 && (second==2252 || (2254<=second && second<=2257))) plan={20,47,55};
                if(first==60 && 2237<=second && second<=2248) plan={20,41,43};
                if(match && window_key(first,second)) plan={20,43,57};
                if(band==Band::high_duration && window_key(first,second)) plan={20,42,46};
                if(band==Band::long_span && (window_key(first,second) ||
                        (first==58 && 2241<=second && second<=2254))) plan={20,43,57};
                if(band==Band::short_span && 2251<=second && second<=2257) {
                    plan={20,47,55};
                    sample=51;
                }
            }
        }
        // Only the last boundary may change. Missing data retains the old plan.
        if(job==sample && report!=-1) {
            bin(report);
            if(job==47) plan[2]=(928<=report && report<960) ? 50 : 62;
            if(job==48) plan[2]=report<887 ? 54 : 59;
            // The 51 report covers jobs 40..51 including the pause after 47.
            if(job==51) resolve(report);
            if(job==55) plan[2]=report<887 ? 62 : 60;
        }
        done=job;
        return std::find(plan.begin(),plan.end(),job)!=plan.end() ? 2 : 0;
    }
};

// Audit the frozen table. Reference costs are solved backward at each phase.
// The first job includes setup. A reference pause can follow jobs 3..63.
Row reference(int a,int b) {
    std::array<Row,4> cost{},next{};
    for(int k=1;k<=3;++k) cost[k].fill(inf);
    for(int j=64;j>=1;--j) {
        const Row &row=j==1 ? cold : (a<j && j<=b ? stationary : moving);
        for(int p=0;p<period;++p) {
            int d=row[p],q=(p+d)%period;
            for(int k=0;k<=3;++k) {
                int rest=cost[k][q];
                if(k && j>=3 && j<64) rest=std::min(rest,2+cost[k-1][(q+2)%period]);
                next[k][p]=d+rest;
            }
        }
        cost.swap(next);
    }
    return cost[3];
}

// Offline only. Compare all 24 choose 2 continuations on every unseen key.
// A batch may contribute to multiple keys. The separate audit counts it once.
struct Score {
    int peak=0, penalty=0;
    long long total=0;
};
using Scores=std::array<Score,276>;

void search_fallback(const Table &table) {
    std::vector<Plan> plans;
    for(int y=40;y<=62;++y)
        for(int z=y+1;z<=63;++z) plans.push_back({20,y,z});
    auto baseline=table.at({-1,-1}).second;
    auto index=std::find(plans.begin(),plans.end(),baseline)-plans.begin();
    if(index==int(plans.size())) throw std::logic_error("invalid default");
    std::map<Key,Scores> scores;
    std::vector<Row> suffix(66);
    for(int a=19;a<=62;++a) for(int b=a+1;b<=63;++b) {
        auto ideal=reference(a,b);
        auto time=[&](int j,int now) {
            return (a<j && j<=b ? stationary : moving)[now%period];
        };
        for(int j=64;j>=41;--j) for(int p=0;p<period;++p) {
            int t=time(j,p);
            suffix[j][p]=t+suffix[j+1][(p+t)%period];
        }
        for(int p=0;p<period;++p) {
            int clock=p+cold[p],d=0;
            for(int j=2;j<=39;++j) {
                int t=time(j,clock);
                if(j==33) d=t;
                clock+=t+(j==20 ? 2 : 0);
            }
            int e=clock-p;
            // Each five-clock uncertainty interval intersects at most two bins.
            std::array<Scores*,4> rows{};
            int n=0;
            for(int u=bin(d-2);u<=bin(d+2);++u)
                for(int v=bin(e-2);v<=bin(e+2);++v)
                    if(!table.count({u,v})) rows[n++]=&scores[{u,v}];
            if(!n) continue;
            std::array<int,276> loss;
            int i=0,second=clock;
            for(int y=40;y<=62;++y) {
                second+=time(y,second);
                int third=second+2;
                for(int z=y+1;z<=63;++z) {
                    third+=time(z,third);
                    loss[i++]=third+2+suffix[z+1][(third+2)%period]-p-ideal[p];
                }
            }
            for(int k=0;k<n;++k) for(int j=0;j<i;++j) {
                Score &s=(*rows[k])[j];
                s.peak=std::max(s.peak,loss[j]);
                s.penalty=std::max(s.penalty,loss[j]-loss[index]);
                s.total+=loss[j];
            }
        }
    }
    int cap=0;
    std::array<int,276> common{};
    for(const auto &entry:scores) {
        int best=inf;
        for(unsigned i=0;i<plans.size();++i) {
            int peak=entry.second[i].peak;
            best=std::min(best,peak);
            common[i]=std::max(common[i],peak);
        }
        cap=std::max(cap,best);
    }
    auto it=std::min_element(common.begin(),common.end());
    auto only=plans[it-common.begin()];
    std::cout<<"unseen "<<scores.size()<<" cap "<<cap<<" common "<<*it
             <<' '<<only[1]<<' '<<only[2]<<'\n';
    // Keep the default wherever feasible. Share one replacement per duration
    // bin and minimize the largest increase, then the sum over key exposures.
    std::map<int,Scores> groups;
    for(const auto &[key,row]:scores) {
        if(row[index].peak<=cap) continue;
        std::cout<<"required "<<key.first<<' '<<key.second<<' '<<row[index].peak<<'\n';
        auto &group=groups[key.first];
        for(unsigned i=0;i<plans.size();++i) {
            group[i].peak=std::max(group[i].peak,row[i].peak);
            group[i].penalty=std::max(group[i].penalty,row[i].penalty);
            group[i].total+=row[i].total;
        }
    }
    for(const auto &[d,group]:groups) {
        std::tuple<int,long long,Plan> best{inf,0,{}};
        for(unsigned i=0;i<plans.size();++i)
            if(group[i].peak<=cap)
                best=std::min(best,std::make_tuple(group[i].penalty,group[i].total,plans[i]));
        auto [penalty,total,plan]=best;
        if(penalty==inf) throw std::logic_error("split this duration group");
        std::cout<<"replace "<<d<<' '<<plan[1]<<' '<<plan[2]<<' '
                 <<penalty<<' '<<total-group[index].total<<'\n';
    }
}

struct Distribution {
    long long sum=0;
    std::vector<int> values;
    void add(int n) {
        sum+=n;
        values.push_back(n);
    }
    void print() {
        auto rank=(99*values.size()+99)/100;
        auto it=values.begin()+(rank-1);
        std::nth_element(values.begin(),it,values.end());
        std::cout<<' '<<sum<<' '<<*it;
    }
};

struct Audit {
    int count=0,wins=0,ties=0,losses=0,unseen=0;
    std::array<int,4> baseline{},adaptive{};
    Distribution old_cost,new_cost;
    std::array<int,4> penalty{};
    void record(int p,int a,int b,int before,int after,bool unknown) {
        ++count;
        old_cost.add(before);
        new_cost.add(after);
        if(after-before>penalty[0]) penalty={after-before,p,a,b};
        if(before>after) ++wins;
        else if(before==after) ++ties;
        else ++losses;
        unseen+=unknown;
        if(before>baseline[0]) baseline={before,p,a,b};
        if(after>adaptive[0]) adaptive={after,p,a,b};
    }
    void print_row(const char *label,bool detail) {
        std::cout<<label<<' '<<count<<' '<<wins<<' '<<ties<<' '<<losses<<' '<<unseen;
        for(auto v:{baseline,adaptive}) for(int n:v) std::cout<<' '<<n;
        if(detail) {
            old_cost.print();
            new_cost.print();
            for(int v:penalty) std::cout<<' '<<v;
        }
        std::cout<<'\n';
    }
};

// Offline fit for a single replacement shared by all possible matches.
// Count a batch once even when several sensor readings can activate it.
struct WindowFit {
    int batches=0;
    std::array<int,276> peaks{}, penalties{};
    template<class Duration>
    void observe(int clock,int reference_end,int old,Duration time) {
        ++batches;
        int i=0;
        for(int y=40;y<=62;++y) for(int z=y+1;z<=63;++z,++i) {
            int end=clock;
            for(int j=40;j<=64;++j)
                end+=time(j,end)+((j==y || j==z) ? 2 : 0);
            int excess=end-reference_end;
            peaks[i]=std::max(peaks[i],excess);
            penalties[i]=std::max(penalties[i],excess-old);
        }
    }
    void print() const {
        int i=0,feasible=0;
        Choice best{inf,{}};
        for(int y=40;y<=62;++y) for(int z=y+1;z<=63;++z,++i)
            if(!penalties[i] && peaks[i]<=1570) {
                ++feasible;
                best=std::min(best,Choice{peaks[i],{20,y,z}});
            }
        std::cout<<"fit "<<batches<<' '<<feasible;
        if(feasible) std::cout<<' '<<best.first<<' '<<best.second[1]<<' '<<best.second[2];
        std::cout<<'\n';
    }
};

void audit(const Table &table,bool compare_guard,bool windowed,bool stamps,bool wide) {
    int radius=wide ? 4 : 2;
    int possible=0, required=0, crossings=0;
    std::array<int,4> fixed_penalty{};
    std::array<Audit,4> margins;
    std::array<int,4> regressions{},early_peak{};
    WindowFit fit;
    Audit design,other,early,rest;
    int active=0, improved=0, harmed=0, known_peak=0, miss_peak=0;
    int low=inf,high=0;
    std::map<Key,int> violations;
    for(int a=2;a<=62;++a) for(int b=a+1;b<=63;++b) {
        auto oracle=reference(a,b);
        for(int p=0;p<period;++p) {
            if(!windowed && a<19 && p!=phase) continue;
            auto time=[&](int j,int now) {
                return (a<j && j<=b ? stationary : moving)[now%period];
            };
            int clock=p+cold[p],d=0,span=0,start=0,stop=0;
            for(int j=2;j<=39;++j) {
                int t=time(j,clock);
                if(j==33) d=t;
                clock+=t+(j==20 ? 2 : 0);
                if(stamps && j==3) start=(clock+50000)%65536;
                if(stamps && j==35) stop=(clock+50000)%65536;
                if(j==6) span=clock;
                if(j==35) span=clock-span;
            }
            int e=clock-p, before=0,after=0;
            bool unknown=false, fitted=false;
            bool any=false, all=true, extra=false;
            std::array<int,4> worst{};
            for(int u=bin(d-radius);u<=bin(d+radius);++u)
                for(int v=bin(e-radius);v<=bin(e+radius);++v) {
                    bool miss=!table.count({u,v});
                    unknown|=miss;
                    // Walk the controller itself, branching only at a requested read.
                    auto run=[&](bool adapt,bool guard,int report=-1,int begin=-1,bool noisy=false,bool skip=false) {
                        Feedback controller(table,adapt,guard,report!=-1 && begin==-1,begin!=-1,noisy);
                        for(int j=1;j<=39;++j)
                            controller.commit(j==3 ? begin : j==33 ? u*16 : j==35 ? report : j==39 ? v*16 : -1);
                        if(noisy && !skip) {
                            any|=controller.request()==51;
                            all&=controller.request()==51;
                        }
                        if(wide && controller.request()!=0 && controller.request()!=51 &&
                           (u<bin(d-2) || u>bin(d+2) || v<bin(e-2) || v>bin(e+2))) extra=true;
                        int now=clock;
                        for(int j=40;j<=64;++j) {
                            int t=time(j,now);
                            if(j==controller.request() && !(skip && j==51)) {
                                int worst=0;
                                int reading=j==51 ? now+t-clock : t;
                                for(int error=-radius;error<=radius;++error) {
                                    Feedback branch=controller;
                                    int end=now+t+branch.commit(reading+error);
                                    for(int k=j+1;k<=64;++k) end+=time(k,end)+branch.commit();
                                    worst=std::max(worst,end);
                                }
                                return worst-p-oracle[p];
                            }
                            now+=t+controller.commit();
                        }
                        return now-p-oracle[p];
                    };
                    // Compare successive policies at the same readings.
                    int current=run(true,windowed);
                    int left=compare_guard ? current : run(false,false);
                    int right=current;
                    if(!windowed && compare_guard && miss) right=run(true,true);
                    if(wide) {
                        // Other keys use the same controller regardless of the
                        // interval. Grouping by bin is exact for d and e.
                        int prior=left, held=left, revised=left;
                        if(miss && ((57<=u && u<=58 && 2241<=v && v<=2257) ||
                                    (u==60 && 2249<=v && v<=2251))) {
                            prior=held=revised=0;
                            for(int err=-radius;err<=radius;++err) {
                                int end=(stop+err+65536)%65536;
                                prior=std::max(prior,run(true,true,end,start));
                                held=std::max(held,run(true,true,end,start,true,true));
                                revised=std::max(revised,run(true,true,end,start,true));
                            }
                        } else all=false;
                        if(revised-left>fixed_penalty[0]) fixed_penalty={revised-left,p,a,b};
                        regressions[0]+=prior>left;
                        regressions[1]+=revised>left;
                        regressions[2]+=revised>held;
                        worst[0]=std::max(worst[0],prior);
                        worst[1]=std::max(worst[1],held);
                        worst[2]=std::max(worst[2],revised);
                    } else if(stamps) {
                        // All other keys ignore the timer. For a fixed key, only
                        // the difference of the endpoint errors can affect cost.
                        std::array<int,4> costs{};
                        if(miss && window_key(u,v)) {
                            ++active;
                            for(int err=-6;err<=6;++err) {
                                int cost=run(true,true,(stop+err+65536)%65536,start);
                                for(int k=1;k<=3;++k)
                                    if(-3-k<=err && err<=3+k) costs[k]=std::max(costs[k],cost);
                                if(-4<=err && err<=4)
                                    costs[0]=std::max(costs[0],run(true,true,span+err));
                            }
                        } else costs.fill(left);
                        for(int k=0;k<4;++k) {
                            regressions[k]+=costs[k]>left;
                            worst[k]=std::max(worst[k],costs[k]);
                        }
                    } else if(windowed) {
                        int &peak=miss ? miss_peak : known_peak;
                        peak=std::max(peak,left);
                        if(left>1570) {
                            ++violations[{u,v}];
                            low=std::min(low,span);
                            high=std::max(high,span);
                        }
                        if(miss && window_key(u,v)) {
                            ++active;
                            right=0;
                            for(int error=-2;error<=2;++error) {
                                if(!fitted && in_window(span+error)) {
                                    fit.observe(clock,p+oracle[p],left,time);
                                    fitted=true;
                                }
                                int cost=run(true,true,span+error);
                                improved+=cost<left;
                                harmed+=cost>left;
                                right=std::max(right,cost);
                            }
                        }
                    }
                    before=std::max(before,left);
                    after=std::max(after,right);
                }
            if(wide) {
                possible+=any;
                required+=all;
                crossings+=extra;
                margins[0].record(p,a,b,before,worst[0],unknown);
                margins[1].record(p,a,b,before,worst[2],unknown);
                margins[2].record(p,a,b,worst[1],worst[2],unknown);
                margins[3].record(p,a,b,worst[0],worst[2],unknown);
                continue;
            }
            if(stamps) {
                for(int k=0;k<4;++k) {
                    margins[k].record(p,a,b,before,worst[k],unknown);
                    if(a<19) early_peak[k]=std::max(early_peak[k],worst[k]);
                }
                continue;
            }
            (a<19 ? (p==phase ? early : rest) : p==phase ? design : other).record(p,a,b,before,after,unknown);
        }
    }
    if(wide) {
        margins[0].print_row("guard_to_prior",true);
        margins[1].print_row("guard_to_wide",true);
        margins[2].print_row("missing_to_present",true);
        margins[3].print_row("prior_to_wide",true);
        std::cout<<"requests "<<possible<<' '<<required<<' '<<crossings<<'\n';
        std::cout<<"key_losses "<<regressions[0]<<' '<<regressions[1]<<' '<<regressions[2];
        for(int n:fixed_penalty) std::cout<<' '<<n;
        std::cout<<'\n';
        return;
    }
    if(stamps) {
        const char *names[]={"interval4","stamp4","stamp5","stamp6"};
        for(int k=0;k<4;++k) {
            margins[k].print_row(names[k],true);
            std::cout<<"keys "<<active<<' '<<regressions[k]<<" early "<<early_peak[k]<<'\n';
        }
        return;
    }
    design.print_row("design",compare_guard);
    other.print_row("other",compare_guard);
    early.print_row("early",compare_guard);
    if(windowed) {
        rest.print_row("rest",true);
        fit.print();
        std::cout<<"peaks "<<known_peak<<' '<<miss_peak<<" span "<<low<<' '<<high<<'\n';
        std::cout<<"paths "<<active<<' '<<improved<<' '<<harmed<<'\n';
        for(auto [k,n]:violations)
            std::cout<<"violations "<<k.first<<' '<<k.second<<' '<<n<<'\n';
    }
}

// Completion 51 samples the interval. Only the final pause is still mutable.
// A response accepted on completion 55 wins the tie with the default pause.
struct ReadPort {
    int valid_at, ready_at, payload;
    bool consumed=false;

    ReadPort(int latency,int backpressure,int value)
        :valid_at(latency),ready_at(latency+backpressure),payload(value) {}

    // Jump over cycles with no decision. The producer holds the same sample
    // from valid_at until the handshake, even if the array continues running.
    void advance(int age,Feedback &controller) {
        if(!consumed && age>=ready_at) {
            controller.accept51(payload);
            consumed=true;
        }
    }
};

struct Prefix {
    int d=0, start=0, stop=0, through39=0;
};

struct Batch {
    int phase,a,b;
    int duration(int job,int now) const {
        const auto &row=job==1 ? cold : (a<job && job<=b ? stationary : moving);
        return row[now%period];
    }
    Prefix measure() const {
        Prefix m;
        int now=phase;
        for(int j=1;j<=39;++j) {
            int t=duration(j,now);
            now+=t+(j==20 ? 2 : 0);
            if(j==3) m.start=now-phase;
            if(j==33) m.d=t;
            if(j==35) m.stop=now-phase;
        }
        m.through39=now-phase;
        return m;
    }
};

int counter(int ticks) { return (ticks+65536)%65536; }

// Couple the registered response to the live controller. The port advances
// on each clock including idle alignment, reset, and programmed pause edges.
int registered_runs(const Table &table) {
    auto valid=[](Batch x) {
        return 0<=x.phase && x.phase<period && 2<=x.a && x.a<x.b && x.b<=63;
    };
    while(!(std::cin>>std::ws).eof()) {
        int depth,move,resets,opening,stride;
        Batch current,old;
        if(!(std::cin>>depth>>move>>resets>>opening>>stride
              >>current.phase>>current.a>>current.b>>old.phase>>old.a>>old.b)
           || depth<1 || depth>4 || move<0 || move>1 || resets<0 || resets>4
           || opening<0 || opening>5000 || stride<1 || stride>8
           || !valid(current) || !valid(old)) return 2;
        arrayscope::RegisteredTimer port(depth,move);
        int clock=0;
        for(int attempt=0;attempt<=resets;++attempt) {
            const bool final=attempt==resets;
            auto batch=final ? current : old;
            while(clock%period!=batch.phase) {
                port.tick(false,false,-1,false);
                ++clock;
            }
            Feedback controller(table,true,true,false,true,true);
            int start=clock, stamp=0, issue=-1, sample=-1, due=-1, last=0;
            int admitted=0, applied=-1, value=-1, discarded=0, pending=0;
            for(int j=1;j<=64;++j) {
                const int duration=batch.duration(j,clock);
                const int end=clock+duration;
                auto step=[&](int capture,bool deadline) {
                    ++clock;
                    int age=clock-issue;
                    bool ready=final && issue>=0 && age>=opening && (age-opening)%stride==0;
                    auto e=port.tick(false,ready,capture,deadline);
                    if(e.apply) {
                        controller.accept51(e.value);
                        applied=age;
                        value=e.value;
                    } else if(e.take) ++discarded;
                    if(e.stored) ++admitted;
                    pending=e.occupancy;
                };
                while(clock+1<end) step(-1,false);
                int elapsed=end-start,report=-1;
                if(j==3 || j==35) report=counter(end);
                if(j==33) report=duration;
                if(j==39) {
                    stamp=counter(end);
                    report=counter(stamp-counter(start));
                }
                if(j==51) {
                    if(controller.request()!=51) return 2;
                    issue=end;
                    sample=counter(counter(end)-stamp);
                }
                step(j==51 ? sample : -1,j==55);
                if(j==55) due=end-issue;
                int gap=controller.commit(report);
                if(j==51 && !final) {
                    port.tick(true,true,-1,false);
                    ++clock;
                    break;
                }
                if(gap) last=j;
                for(int k=0;k<gap;++k) step(-1,false);
                if(j==64) {
                    std::cout<<sample<<' '<<admitted<<' '<<due<<' '<<applied<<' '
                             <<value<<' '<<discarded<<' '<<last<<' '<<elapsed<<' '
                             <<pending<<'\n';
                }
            }
        }
    }
    return 0;
}

struct ReadTrial {
    int block=0, latency=0, busy=0, origin=0;
    int d_error=0, span_error=0, zero_error=0, mid_error=0, end_error=0;
};

struct ReadResult {
    int sample=0, slack=0, last=0, elapsed=0;
    bool accepted=false;
};

ReadResult simulate_read(const Table &table,Batch batch,ReadTrial trial,bool trace=false) {
    Feedback controller(table,true,true,false,true,true);
    int now=batch.phase, start39=0, start51=0;
    ReadResult result;
    ReadPort port(trial.latency,trial.busy,0);
    for(int j=1;j<=64;++j) {
        int start=now, t=batch.duration(j,now);
        now+=t;
        int ticks=now-batch.phase;
        int report=-1;
        if(j==3) report=counter(trial.origin+ticks);
        if(j==33) report=t+trial.d_error;
        if(j==35) report=counter(trial.origin+ticks+trial.span_error);
        if(j==39) {
            start39=counter(trial.origin+ticks+trial.mid_error);
            report=counter(start39-counter(trial.origin+trial.zero_error));
        }
        if(j==51) {
            if(controller.request()!=51) throw std::invalid_argument("no job 51 read");
            start51=now;
            result.sample=counter(counter(trial.origin+ticks+trial.end_error)-start39);
            port.payload=result.sample;
        }
        if(j>=52 && j<=55) {
            port.advance(now-start51,controller);
            if(j==55) result.slack=now-start51;
        }
        int gap=controller.commit(report);
        if(gap) result.last=j;
        int stall=j==51 && trial.block ? port.ready_at : 0;
        now+=gap+stall;
        if(j==51) port.advance(stall,controller);
        if(trace) std::cout<<"job "<<j<<' '<<start<<' '<<t<<' '<<gap<<' '<<stall<<'\n';
    }
    result.accepted=port.consumed;
    result.elapsed=now-batch.phase;
    return result;
}

int read_trace(const Table &table) {
    while(!(std::cin>>std::ws).eof()) {
        Batch x;
        ReadTrial q;
        if(!(std::cin>>x.phase>>x.a>>x.b>>q.block>>q.latency>>q.busy>>q.origin
             >>q.d_error>>q.span_error>>q.zero_error>>q.mid_error>>q.end_error)) return 2;
        if(x.phase<0 || x.phase>=period || x.a<2 || x.b>63 || x.a>=x.b ||
           q.block<0 || q.block>1) return 2;
        for(int v:{q.latency,q.busy,q.origin}) if(v<0 || v>65535) return 2;
        for(int v:{q.d_error,q.span_error}) if(v< -4 || v>4) return 2;
        for(int v:{q.zero_error,q.mid_error,q.end_error}) if(v< -2 || v>2) return 2;
        try {
            // Validate the request before emitting any part of this trace.
            auto r=simulate_read(table,x,q);
            std::cout<<"read "<<r.sample<<' '<<q.latency<<' '<<q.latency+q.busy<<' '
                     <<r.slack<<' '<<r.accepted<<' '<<r.last<<' '<<r.elapsed<<'\n';
            simulate_read(table,x,q,true);
        } catch(const std::invalid_argument &) { return 2; }
    }
    return 0;
}

// The request depends only on two bins and the short band. Check that all
// permissible readings agree on membership before using a common cohort.
bool requested(const Table &table,Prefix m) {
    bool any=false,all=true;
    for(int u=bin(m.d-4);u<=bin(m.d+4);++u)
        for(int v=bin(m.through39-4);v<=bin(m.through39+4);++v) {
            if((u!=57 && u!=58) || v<2251 || v>2257) {
                all=false;
                continue;
            }
            for(int h=-4;h<=4;++h) {
                bool hit=classify(u,m.stop-m.start+h)==Band::short_span && !table.count({u,v});
                any|=hit;
                all&=hit;
            }
        }
    if(any!=all) throw std::invalid_argument("ambiguous read cohort");
    return any;
}

void read_cost(const Table &table) {
    std::array<Audit,9> stalls;
    std::map<int,std::pair<int,int>> steps;
    int minimum=inf,maximum=0;
    for(int a=2;a<=62;++a) for(int b=a+1;b<=63;++b) {
        auto ideal=reference(a,b);
        for(int p=0;p<period;++p) {
            Batch x{p,a,b};
            if(!requested(table,x.measure())) continue;
            ReadTrial absent;
            absent.latency=65535; // always expires before it can affect job 55
            auto fallback=simulate_read(table,x,absent);
            int base=fallback.elapsed-ideal[p];
            minimum=std::min(minimum,fallback.slack);
            maximum=std::max(maximum,fallback.slack);
            for(int delay=0;delay<=8;++delay) {
                int worst=0;
                // Every late difference error is reachable. The shared middle
                // timestamp shifts the earlier report too, within the same cohort.
                for(int error=-4;error<=4;++error) {
                    ReadTrial q;
                    q.block=1;
                    q.busy=delay;
                    q.mid_error=-(error/2);
                    q.end_error=error+q.mid_error;
                    auto r=simulate_read(table,x,q);
                    worst=std::max(worst,r.elapsed-ideal[p]);
                    if(delay==0) {
                        q.block=0;
                        q.latency=fallback.slack;
                        auto tie=simulate_read(table,x,q);
                        ++q.busy;
                        auto expired=simulate_read(table,x,q);
                        if(!tie.accepted || tie.elapsed!=r.elapsed || expired.accepted ||
                           expired.elapsed!=fallback.elapsed)
                            throw std::logic_error("deadline mismatch");
                    }
                }
                stalls[delay].record(p,a,b,base,worst,false);
                if(delay==0 && worst!=base) {
                    auto &step=steps[fallback.slack];
                    ++step.first;
                    step.second+=base-worst;
                }
            }
        }
    }
    std::cout<<"deadlines "<<stalls[0].count<<' '<<minimum<<' '<<maximum<<'\n';
    for(auto [age,s]:steps) std::cout<<"step "<<age<<' '<<s.first<<' '<<s.second<<'\n';
    for(unsigned i=0;i<stalls.size();++i) {
        auto &v=stalls[i];
        std::cout<<"stall "<<i<<' '<<v.wins<<' '<<v.ties<<' '<<v.losses<<' '
                 <<v.adaptive[0]<<' '<<v.new_cost.sum-v.old_cost.sum;
        for(int n:v.penalty) std::cout<<' '<<n;
        std::cout<<'\n';
    }
}

void print(Choice v) {
    std::cout<<' '<<v.first;
    for(int j:v.second) std::cout<<' '<<j;
}
}

int main(int argc,char **argv) {
    std::string mode=argc==2 ? argv[1] : "";
    bool wide=mode=="--wide" || mode=="--wide-audit";
    bool pairs=mode=="--timestamps" || mode=="--wide";
    bool stamps=mode=="--timestamp-audit" || mode=="--wide-audit";
    bool watch=mode=="--windowed", sweep=stamps || mode=="--window-audit";
    bool guard=pairs || watch || mode=="--guarded", adapt=guard || mode=="--adaptive";
    bool replay=adapt || mode=="--replay", compare=sweep || mode=="--fallback-audit";
    bool trace=mode=="--read-trace", cost=mode=="--read-cost";
    bool registered=mode=="--registered";
    if(argc>1 && !registered && !trace && !cost && !replay && !compare && mode!="--audit" && mode!="--fallback-search") return 2;
    for(int p=0;p<period;++p)
        for(int *v:{&moving[p],&cold[p],&stationary[p]})
            if(!(std::cin>>*v) || *v<880 || *v>975) return 2;
    if(!registered && !trace && !replay && !(std::cin>>std::ws).eof()) return 2;
    std::vector<Future> worlds;
    std::map<Key,std::vector<int>> groups;
    auto bins=[](int d) {
        std::vector<int> result{-1};
        for(int b=bin(d-2);b<=bin(d+2);++b) result.push_back(b);
        return result;
    };
    for(int a=19;a<=62;++a)
        for(int b=a+1;b<=63;++b) {
            worlds.emplace_back(a,b);
            const auto &w=worlds.back();
            if(argc==1) std::cout<<"case "<<a<<' '<<b<<' '<<w.ideal<<' '
                                 <<w.delayed-w.ideal<<' '<<w.duration<<' '<<w.elapsed<<'\n';
            for(int d:bins(w.duration))
                for(int e:bins(w.elapsed)) groups[{d,e}].push_back(int(worlds.size())-1);
        }
    Choice fixed{inf,{}};
    Table table;
    for(auto &g:groups) table[g.first]={inf,{}};
    int i=0;
    for(int x=19;x<=61;++x)
        for(int y=x+1;y<=62;++y)
            for(int z=y+1;z<=63;++z,++i) {
                int worst=0;
                for(auto &w:worlds) worst=std::max(worst,w.loss[i]);
                fixed=std::min(fixed,Choice{worst,{x,y,z}});
                if(x!=20 || y<=39) continue;
                for(auto &[key,indices]:groups) {
                    int peak=0;
                    for(int m:indices) peak=std::max(peak,worlds[m].loss[i]);
                    auto &entry=table.at(key);
                    entry=std::min(entry,Choice{peak,{x,y,z}});
                }
            }
    if(registered) return registered_runs(table);
    if(trace) return read_trace(table);
    if(cost) {
        try { read_cost(table); }
        catch(const std::invalid_argument &) { return 2; }
        return 0;
    }
    if(mode=="--fallback-search") search_fallback(table);
    else if(mode=="--audit" || compare) audit(table,compare,sweep,stamps,wide);
    else if(replay) {
        int d,e;
        while(!(std::cin>>std::ws).eof()) {
            if(!(std::cin>>d>>e)) return 2;
            int sample=0,report=-1,span=-1,start=-1;
            if(pairs && !(std::cin>>start>>span)) return 2;
            if(watch && !(std::cin>>span)) return 2;
            if(adapt && (!(std::cin>>sample>>report) || sample<0 || sample>64 ||
                         (!sample && report!=-1))) return 2;
            Feedback controller(table,adapt,guard,watch,pairs,wide);
            try {
                Plan result{};
                int n=0;
                for(int j=1;j<=64;++j) {
                    if(j==40 && sample!=controller.request()) return 2;
                    int value=j==3 ? start : j==33 ? d : j==35 ? span : j==39 ? e : j==sample ? report : -1;
                    if(controller.commit(value)==2) result.at(n++)=j;
                }
                if(n!=3) return 1;
                for(int gap:result) std::cout<<gap<<' ';
                std::cout<<'\n';
            } catch(const std::invalid_argument &) { return 2; }
        }
    } else {
        std::cout<<"fixed"; print(fixed); std::cout<<'\n';
        for(auto &[key,v]:table) {
            std::cout<<"row "<<key.first<<' '<<key.second;
            print(v); std::cout<<'\n';
        }
    }
}
