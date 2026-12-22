#include "../src/wire.hpp"
#include <deque>
#include <iostream>
#include <string>

using namespace arrayscope;

void check(bool ok) {
    if (!ok) throw std::runtime_error("duplicate window invariant failed");
}

// Probe a separate copy before service. Include edges with no real offer.
// The fault has its own transfer opportunity, and the reference stays intact.
bool rejected(ReplySlots copy, const Reply& r, int t) {
    try { copy.offer(r,true,t); }
    catch (const std::logic_error& e) {
        const std::string reason=e.what();
        check(reason=="reply to free slot" || reason=="wrong reply sequence" ||
              reason=="duplicate buffered reply" || reason=="changed held reply");
        return true;
    }
    return false;
}

int main() {
    int probes=0;
    for (int bound=1;bound<=64;++bound) {
        for (int bits=0;bits<=3;++bits) {
          for (bool rotate : {false,true}) {
            ReplySlots r(1,bound,bits,rotate);
            std::deque<std::pair<int,Reply>> past;
            Reply current{};
            bool pending=false;
            for (int t=0;t<200;++t) {
                while (!past.empty() && t-past.front().first>bound) past.pop_front();
                for (const auto& p : past) {
                    check(rejected(r,p.second,t));
                    ++probes;
                }
                if (pending) {
                    check(!r.offer(current,true,t));
                    past.emplace_back(t,current);
                    r.collect(0,current.slot);
                }
                pending=r.can_issue(0,t);
                if (pending) {
                    int s=r.reserve(0,1,t);
                    current={0,s,{{0,t-100}},r.sequence(0,s)};
                }
            }
          }
        }
    }
    // A held reply spans a reset. Its lifetime starts on acceptance.
    ReplySlots r(1,4,0);
    Reply a{0,0,{{0,5}}};
    check(r.reserve(0,1,0)==0);
    check(!r.offer(a,false,1));
    r.cancel();
    check(r.offer(a,true,6));
    check(r.reserve(0,1,6)==1);
    check(!r.offer({0,1,{{0,7}}},true,7));
    r.cancel(); // Flush that buffered reply without erasing history.
    check(!r.can_issue(0,9));
    check(rejected(r,a,10));
    check(r.reserve(0,1,10)==0);
    check(!rejected(r,a,11)); // One edge too late for the guarantee.
    std::cout << probes << " in-window duplicate probes rejected, age 5 alias reproduced\n";
}
