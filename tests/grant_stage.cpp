#include "../src/grant_stage.hpp"
#include <algorithm>
#include <iostream>
using arrayscope::GrantStage;

static void check(bool ok) {
    if (!ok) throw std::logic_error("staged grant invariant");
}

static int exercise(const std::string& bits) {
    const int n=int(bits.size());
    for (int prefix=0;prefix<=n;++prefix) {
        GrantStage g;
        check(g.prime(bits,prefix)==prefix);
        int reads=0;
        const int ones=g.complete(bits,[&](){ ++reads; });
        check(ones==std::count(bits.begin(),bits.end(),'1') && reads==n-prefix);
        int writes=0;
        g.build(bits,[&](){ ++writes; });
        check(writes==2*n && g.built());
        g.build(bits,[](){ check(false); });
        for (int t=3*n;t<4*n;++t) {
            int expected=t;
            while (bits[expected%n]=='0') ++expected;
            check(g.next_grant(t)==expected);
        }
    }
    return n*(n+1);
}

struct Cut {};
static void interrupt(const std::string& bits) {
    int n=int(bits.size());
    for (int cap=0;cap<3*n;++cap) {
        GrantStage g;
        int left=cap;
        auto probe=[&](){ if (!left) throw Cut{}; --left; };
        try {
            g.complete(bits,probe);
            g.build(bits,probe);
            check(false);
        } catch (const Cut&) {}
        check(!g.built() && !left);
        bool refused=false;
        try { g.next_grant(0); }
        catch (const std::logic_error&) { refused=true; }
        check(refused);
    }
}

int main() {
    for (const auto& bits : {std::string(),std::string(65,'1'),std::string(64,'0')}) {
        GrantStage stage;
        try { stage.complete(bits,[](){}); return 1; }
        catch (const std::invalid_argument&) {}
    }
    int queries=0;
    for (int n=1;n<=10;++n) {
        for (int mask=1;mask<(1<<n);++mask) {
            std::string bits(n,'0');
            for (int i=0;i<n;++i) if (mask&(1<<i)) bits[i]='1';
            queries+=exercise(bits);
        }
    }
    for (int i=0;i<64;++i) {
        std::string bits(64,'0');
        bits[i]='1';
        queries+=exercise(bits);
        interrupt(bits);
    }
    queries+=exercise(std::string(64,'1'));
    std::cout << queries << " next-grant checks and 12288 interrupted builds passed\n";
}
