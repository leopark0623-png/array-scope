// Drive the streaming controller, including absent, out-of-range and mistimed inputs.
#include "../src/pause_history.hpp"
#include <iostream>
#include <sstream>
#include <string>

using namespace arrayscope;

template<class F> void rejects(F f) {
    try { f(); }
    catch (const std::invalid_argument &) { return; }
    throw std::logic_error("accepted invalid input");
}

int main(int argc,char **argv) {
    int job=argc==2 ? std::stoi(argv[1]) : 6;
    HistoryPolicy p;
    rejects([&]{ p.validate(); });
    p.entries[{-1,-1}]={18,20,21};
    rejects([&]{ p.validate(); });
    p.entries[{-1,-1}]={19,20,63};
    p.encoder[55]=2;
    rejects([&]{ p.validate(); });
    p.encoder[55]=1;
    for (int n : {2,18}) {
        p.first_job=n;
        rejects([&]{ p.validate(); });
    }
    p.first_job=job;
    PauseHistory guard(p);
    for (int j=3; j<=64; ++j) {
        if (j==job || j==18) {
            for (int n : {-2,0,65536}) rejects([&]{ guard.commit(n); });
        } else rejects([&]{ guard.commit(930); });
        if (guard.commit()!=2*(j==19 || j==20 || j==63)) return 1;
    }
    try { guard.commit(); return 1; } catch (const std::logic_error &) {}

    std::string line;
    while (std::getline(std::cin,line)) {
        HistoryPolicy policy;
        policy.first_job=job;
        std::istringstream row(line);
        int cap,n,a,b,x,y,z;
        if (!(row>>cap>>n)) return 2;
        for (int i=0; i<n; ++i) {
            if (!(row>>a>>b)) return 2;
            policy.encoder[a]=b;
        }
        for (int i=0; i<8; ++i) if (!(row>>x)) return 2;
        while (row>>a>>b>>x>>y>>z) policy.entries[{a,b}]={x,y,z};
        PauseHistory initial(policy);
        // Exercise both sides of every reachable boundary and unknown bins.
        const int readings[]={-1,1,879,880,895,896,911,912,927,928,943,944,959,960,975,976,65535};
        for (int u : readings) for (int v : readings) {
            auto control=initial;
            std::cout<<u<<' '<<v;
            for (int j=3; j<=64; ++j) {
                int gap=control.commit(j==job ? u : j==18 ? v : -1);
                if (gap==2) std::cout<<' '<<j;
                else if (gap) return 1;
            }
            std::cout<<'\n';
        }
    }
}
