// Exact minimax search over the 990 late, two-switch futures of one launch.
#include <algorithm>
#include <array>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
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

// No calendar or start phase enters the runtime interface. Reports arrive
// after the indicated completion. The next job absorbs the lookup latency.
class Feedback {
    const Table &table;
    bool enabled;
    int done=0, first=-1, sample=0;
    Plan plan{20,0,0};
public:
    explicit Feedback(const Table &t,bool adapt=false):table(t),enabled(adapt) {}
    int request() const { return sample; }
    int commit(int report=-1) {
        int job=done+1;
        if(job>64) throw std::logic_error("batch complete");
        if(job!=33 && job!=39 && job!=sample && report!=-1) throw std::invalid_argument("wrong job");
        if(job==33) first=bin(report);
        if(job==39) {
            int second=bin(report);
            auto it=table.find({first,second});
            if(enabled && it!=table.end()) {
                if(first==57 && (second==2196 || second==2197)) sample=47;
                if(first==57 && second==2199) sample=48;
                if(first==55 && second==2207) sample=55;
            }
            if(it==table.end()) it=table.find({-1,-1});
            plan=it->second.second;
        }
        // Only the last boundary may change. Missing data retains the old plan.
        if(job==sample && report!=-1) {
            bin(report);
            if(job==47) plan[2]=(928<=report && report<960) ? 50 : 62;
            if(job==48) plan[2]=report<887 ? 54 : 59;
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

struct Audit {
    int count=0,wins=0,ties=0,losses=0,unseen=0;
    std::array<int,4> baseline{},adaptive{};
    void record(int p,int a,int b,int before,int after,bool unknown) {
        ++count;
        if(before>after) ++wins;
        else if(before==after) ++ties;
        else ++losses;
        unseen+=unknown;
        if(before>baseline[0]) baseline={before,p,a,b};
        if(after>adaptive[0]) adaptive={after,p,a,b};
    }
    void print_row(const char *label) const {
        std::cout<<label<<' '<<count<<' '<<wins<<' '<<ties<<' '<<losses<<' '<<unseen;
        for(auto v:{baseline,adaptive}) for(int n:v) std::cout<<' '<<n;
        std::cout<<'\n';
    }
};

void audit(const Table &table) {
    Audit design,other,early;
    for(int a=2;a<=62;++a) for(int b=a+1;b<=63;++b) {
        auto oracle=reference(a,b);
        for(int p=0;p<period;++p) {
            if(a<19 && p!=phase) continue;
            auto time=[&](int j,int now) {
                return (a<j && j<=b ? stationary : moving)[now%period];
            };
            int clock=p+cold[p],d=0;
            for(int j=2;j<=39;++j) {
                int t=time(j,clock);
                if(j==33) d=t;
                clock+=t+(j==20 ? 2 : 0);
            }
            int e=clock-p, before=0,after=0;
            bool unknown=false;
            for(int u=bin(d-2);u<=bin(d+2);++u)
                for(int v=bin(e-2);v<=bin(e+2);++v) {
                    unknown|=!table.count({u,v});
                    Feedback base(table), revised(table,true);
                    for(int j=1;j<=39;++j) {
                        int report=j==33 ? u*16 : j==39 ? v*16 : -1;
                        base.commit(report);
                        revised.commit(report);
                    }
                    // Until the optional observation both plans are identical.
                    int now=clock, sample=revised.request();
                    for(int j=40;j<=64;++j) {
                        int t=time(j,now);
                        if(j==sample) {
                            for(int error=-2;error<=2;++error) {
                                Feedback branch=revised;
                                int end=now+t+branch.commit(t+error);
                                for(int k=j+1;k<=64;++k) end+=time(k,end)+branch.commit();
                                after=std::max(after,end-p-oracle[p]);
                            }
                        } else if(j<sample) revised.commit();
                        now+=t+base.commit();
                    }
                    before=std::max(before,now-p-oracle[p]);
                    if(!sample) after=std::max(after,now-p-oracle[p]);
                }
            (a<19 ? early : p==phase ? design : other).record(p,a,b,before,after,unknown);
        }
    }
    design.print_row("design");
    other.print_row("other");
    early.print_row("early");
}

void print(Choice v) {
    std::cout<<' '<<v.first;
    for(int j:v.second) std::cout<<' '<<j;
}
}

int main(int argc,char **argv) {
    std::string mode=argc==2 ? argv[1] : "";
    bool adapt=mode=="--adaptive", replay=adapt || mode=="--replay";
    if(argc>1 && !replay && mode!="--audit") return 2;
    for(int p=0;p<period;++p)
        for(int *v:{&moving[p],&cold[p],&stationary[p]})
            if(!(std::cin>>*v) || *v<880 || *v>975) return 2;
    if(!replay && !(std::cin>>std::ws).eof()) return 2;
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
    if(mode=="--audit") audit(table);
    else if(replay) {
        int d,e;
        while(!(std::cin>>std::ws).eof()) {
            if(!(std::cin>>d>>e)) return 2;
            int sample=0,report=-1;
            if(adapt && (!(std::cin>>sample>>report) || sample<0 || sample>64 ||
                         (!sample && report!=-1))) return 2;
            Feedback controller(table,adapt);
            try {
                Plan result{};
                int n=0;
                for(int j=1;j<=64;++j) {
                    if(j==40 && sample!=controller.request()) return 2;
                    int value=j==33 ? d : j==39 ? e : j==sample ? report : -1;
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
