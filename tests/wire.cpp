#include "../src/wire.hpp"
#include <string>
using namespace arrayscope;

void check(bool ok) {
    if (!ok) throw std::runtime_error("unexpected receiver state");
}

template<class F> void rejects(const char* msg, F f) {
    try { f(); }
    catch (const std::logic_error& e) { check(msg==std::string(e.what())); return; }
    throw std::runtime_error("invalid transition accepted");
}

int main() {
    ReplySlots r(2);
    const Reply a{0,0,{{0,-128},{31,127}}}, b{0,1,{{1,1}}};
    rejects("invalid reply address",[&]{r.offer({2,0,{}},true);});
    rejects("invalid reply address",[&]{r.offer({0,-1,{}},true);});
    rejects("reply to free slot",[&]{r.offer(a,true);});
    check(r.reserve(0,0x80000001u)==0);
    check(r.reserve(0,2)==1);
    rejects("no free reply slot",[&]{r.reserve(0,1);});
    rejects("empty reply slot",[&]{r.collect(0,0);});
    rejects("reply lane mask mismatch",[&]{r.offer({0,1,a.lanes},true);});
    for (Reply p : {Reply{0,0,{{0,128}}},Reply{0,0,{{0,-129}}},Reply{0,0,{{32,0}}},
                    Reply{0,0,{{-1,1}}},Reply{0,0,{{0,2},{0,1}}},Reply{0,0,{{31,2},{0,1}}}})
        rejects("invalid reply lane",[&]{r.offer(p,true);});
    check(!r.offer(b,true));
    rejects("duplicate buffered reply",[&]{r.offer(b,true);});
    check(!r.offer(a,false));
    r.cancel();
    r.cancel();
    check(r.used()==1 && r.draining(0));
    rejects("invalid reservation",[&]{r.reserve(0,2);});
    rejects("changed held reply",[&]{r.offer(b,true);});
    rejects("changed held reply",[&]{r.offer({0,0,{{0,1},{31,127}}},true);});
    check(r.offer(a,false) && r.offer(a,true));
    check(!r.draining(0) && r.used()==0);
    rejects("reply to free slot",[&]{r.offer(a,true);});
    check(r.reserve(0,0x80000001u)==0);
    check(!r.offer(a,true));  // Same bits after reuse are indistinguishable.
    r.collect(0,0);
    check(r.used()==0);
}
