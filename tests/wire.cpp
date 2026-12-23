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
    // A cancelled slot can share its tag with a new read. It cannot
    // itself be reused, even while its offer is held through reset.
    ReplySlots mixed(2);
    Reply old{0,0,{{0,12}}}, fresh{0,1,{{0,-12}}};
    check(mixed.reserve(0,1)==0);
    check(!mixed.offer(old,false));
    mixed.cancel();
    check(!mixed.can_issue(0,1) && mixed.can_issue(0,1,true));
    check(mixed.reserve(0,1,1,true)==1);
    rejects("no free reply slot",[&]{ mixed.reserve(0,1,2,true); });
    check(mixed.offer(old,true,3));
    check(!mixed.offer(fresh,true,4));
    mixed.collect(0,1);
    check(mixed.used()==0);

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
