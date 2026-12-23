#include "../src/wire.hpp"
#include <iostream>

using namespace arrayscope;

static void check(bool ok) {
    if (!ok) throw std::runtime_error("pair schedule mismatch");
}

int main() {
    int checked=0, impossible=0, reverse=0;
    for (int bound=1;bound<=6;++bound)
    for (int gap=1;gap<=6;++gap)
    for (int a=1;a<=bound;++a)
    for (int b=1;b<=bound;++b)
    for (int word=1;word<16;++word)
    for (int cut=0;cut<16;++cut) {
        std::string mask;
        std::vector<int> resets;
        for (int k=0;k<4;++k) {
            mask+=word&(1<<k) ? '1' : '0';
            if (cut&(1<<k)) resets.push_back(gap+1+k);
        }
        // Enumerate all candidate first-offer pairs, including schedules
        // with intentional idle time. No release-order assumption.
        int valid=0;
        for (int i=gap+1;i<=bound;++i)
        for (int j=gap+1;j<=gap+bound;++j) {
            auto reset=[&](int t) { return cut&(1<<(t-gap-1)); };
            if (i<a || j<gap+b || reset(i) || reset(j)) continue;
            for (int t=std::min(i,j);t<std::max(i,j);++t)
                if (!reset(t) && mask[t%4]=='1') {
                    valid|=i<j ? 1 : 2;
                    break;
                }
        }
        PairReplay pair;
        pair.accepted={0,gap};
        pair.delay={a,b};
        try {
            pair.admit(bound,mask,resets);
            check(valid!=0);
        } catch (const PairConflict&) {
            check(!valid);
            ++impossible;
        }
        // Drive the causal selector even on impossible inputs. It must
        // meet both deadlines if and only if the exhaustive set is nonempty.
        pair.count=2;
        int first[2]={-1,-1}, held=-1;
        for (int t=gap+1;pair.pending() && t<=gap+bound+12;++t) {
            if (std::find(resets.begin(),resets.end(),t)!=resets.end()) continue;
            bool ready=mask[t%4]=='1';
            int w=pair.step(t,ready);
            if (held>=0) check(w==held);
            if (w<0) continue;
            if (first[w]<0) first[w]=t;
            held=ready ? -1 : w;
        }
        check(!pair.pending() && first[0]>=a && first[1]>=gap+b);
        check(bool(valid)==(first[0]<=bound && first[1]<=gap+bound));
        if (valid) check(valid & (first[0]<first[1] ? 1 : 2));
        if (a>gap+b && valid==1) ++reverse;
        ++checked;
    }
    check(reverse>0 && impossible>0);
    std::cout<<checked<<" panels, "<<impossible<<" impossible, "<<reverse<<" require reversal\n";
}
