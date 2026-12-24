// Explore the production arbiter under adversarial original demand, READY
// and reset. Absolute time starts at the first original transfer (clock 0).
#include "../src/wire.hpp"
#include <iostream>
#include <set>
#include <tuple>

namespace {
using namespace arrayscope;
constexpr int idle=-1, original=2;

struct Search {
    using State=std::tuple<int,int,int,int,int,int,bool>;
    int h;
    bool force_loan;
    std::set<State> seen;
    int max_age=0;

    bool visit(PairReplay p,int t,int lock=idle) {
        if (!p.pending()) {
            if (p.count==2) return p.done[0] && p.done[1];
            // A has drained. Any later B starts the same isolated window.
            // No reset is charged while no copies are pending.
            if (!p.done[0] || lock!=idle) return false;
            p.accepted[1]=t;
            p.count=2;
            return visit(p,t+1);
        }
        // Only first offers have deadlines. Held copies keep their port.
        for (int i=0;i<p.count;++i)
            if (!p.done[i] && lock!=i && t-p.accepted[i]>h) return false;
        if (!seen.emplace(t,p.count,p.accepted[1],p.resets,p.stalls,lock,p.done[0]).second)
            return true;

        if (p.resets<p.reset_limit) {
            auto cut=p;
            cut.interrupt();
            if (!visit(cut,t+1,lock)) return false;
        }
        for (bool due : {false,true}) {
            if (lock==original && !due) continue;
            bool lend=p.grant_original(t,h,due,lock==original);
            // Negative control strips the deadline gate on unlocked turns.
            if (force_loan && due && lock==idle) lend=true;
            int winner=lend ? original : p.offer(t);
            if (lock!=idle && winner!=lock) return false;
            if (winner==idle) {
                if (!visit(p,t+1)) return false;
                continue;
            }
            if (winner!=original && lock==idle) {
                if (winner>=p.count || p.done[winner] || (winner==1 && !p.done[0])) return false;
                int age=t-p.accepted[winner];
                if (age<p.delay[winner] || age>h) return false;
                max_age=std::max(max_age,age);
            }
            for (bool ready : {true,false}) {
                if (!ready && p.stalls==p.stall_limit) continue;
                auto q=p;
                if (winner==original) {
                    q.sample_original(ready);
                    if (ready && q.count==1) {
                        q.accepted[1]=t;
                        q.count=2;
                    }
                } else q.sample(winner,ready);
                if (!visit(q,t+1,ready ? idle : winner)) return false;
            }
        }
        return true;
    }
};

std::size_t explore(int h,int a,int b,int s,int r,bool control=false) {
    if (!rolling_fits(h,a,b,s,r)) throw std::logic_error("invalid test contract");
    PairReplay p;
    p.sharing=Sharing::lend;
    p.count=1;
    p.delay={a,b};
    p.stall_limit=s;
    p.reset_limit=r;
    Search run{h,control,{}};
    if (run.visit(p,1)==control) throw std::logic_error("unexpected deadline verdict");
    if (!control && run.max_age!=h) throw std::logic_error("deadline boundary not reached");
    return run.seen.size();
}
}

int main() {
    std::size_t states=0;
    int contracts=0;
    for (int a : {1,2,5,11}) for (int b : {1,3,12})
        for (int s : {0,1,3}) for (int r : {0,2}) {
            int minimum=1;
            while (minimum<=20 && !arrayscope::rolling_fits(minimum,a,b,s,r)) ++minimum;
            if (minimum>20) return 1;
            for (int h : {minimum,20}) {
                states+=explore(h,a,b,s,r);
                ++contracts;
            }
        }
    explore(20,11,1,1,2,true);
    std::cout<<contracts<<" contracts, "<<states<<" pending states, unsafe control rejected\n";
}
