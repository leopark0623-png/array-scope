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
    int done=0, first=-1;
    Plan plan{20,0,0};
public:
    explicit Feedback(const Table &t):table(t) {}
    int commit(int report=-1) {
        int job=done+1;
        if(job>64) throw std::logic_error("batch complete");
        if(job!=33 && job!=39 && report!=-1) throw std::invalid_argument("wrong job");
        if(job==33) first=bin(report);
        if(job==39) {
            auto it=table.find({first,bin(report)});
            if(it==table.end()) it=table.find({-1,-1});
            plan=it->second.second;
        }
        done=job;
        return std::find(plan.begin(),plan.end(),job)!=plan.end() ? 2 : 0;
    }
};

void print(Choice v) {
    std::cout<<' '<<v.first;
    for(int j:v.second) std::cout<<' '<<j;
}
}

int main(int argc,char **argv) {
    bool replay=argc==2 && std::string(argv[1])=="--replay";
    if(argc>1 && !replay) return 2;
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
            if(!replay) std::cout<<"case "<<a<<' '<<b<<' '<<w.ideal<<' '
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
    if(replay) {
        int d,e;
        while(!(std::cin>>std::ws).eof()) {
            if(!(std::cin>>d>>e)) return 2;
            Feedback controller(table);
            try {
                Plan result{};
                int n=0;
                for(int j=1;j<=64;++j)
                    if(controller.commit(j==33 ? d : j==39 ? e : -1)==2) result.at(n++)=j;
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
