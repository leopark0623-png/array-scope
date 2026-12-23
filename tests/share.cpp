#include "../src/wire.hpp"
#include <iostream>
#include <sstream>

// Exercise the production grant predicate at an unlocked awake edge.
// Phase 0/1 selects the leading copy. Phase 2/3 leaves only A/B.
int main() {
    using namespace arrayscope;
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    std::string line;
    while (std::getline(std::cin,line)) {
        std::istringstream in(line);
        int gap,h,x,y,s,r,t,phase;
        if (!(in>>gap>>h>>x>>y>>s>>r>>t>>phase) || !(in>>std::ws).eof() ||
            gap<1 || gap>65 || h<1 || h>64 || x<1 || y<1 || x>h || y>h ||
            s<0 || s>64 || r<0 || r>64 || t<1 || t>65 || phase<0 || phase>3)
            return 2;
        PairReplay p;
        p.sharing=Sharing::greedy;
        p.count=2;
        p.first=phase%2;
        if (phase>=2) p.done[1-p.first]=true;
        p.accepted={0,gap};
        p.delay={x,y};
        p.stall_limit=s;
        p.reset_limit=r;
        std::cout<<p.grant_original(gap+t,h,true,false)<<'\n';
    }
}
