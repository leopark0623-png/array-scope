#include "../src/wire.hpp"
#include <string>
#include <iostream>
using namespace arrayscope;

void check(bool ok) {
    if (!ok) throw std::runtime_error("unexpected duplicate handling");
}

int main() {
    // Both copies of the receiver observe the same original at edge 18.
    ReplySlots first(1,1,0);
    Reply a{0,0,{{0,-128},{1,127}}};
    check(first.reserve(0,3,17)==0);
    check(!first.discard_duplicate(a,true,18));
    check(!first.offer(a,true,18));
    first.collect(0,0);
    check(first.reserve(0,3,18)==1);
    ReplySlots late=first;

    check(first.discard_duplicate(a,false,19));
    check(first.reserve(0,3,19)==0);
    check(late.reserve(0,3,19)==0);
    auto changed=a;
    changed.lanes[0].second++;
    try {
        first.discard_duplicate(changed,false,20);
        throw std::runtime_error("changed copy escaped hold check");
    } catch (const std::logic_error& e) {
        check(std::string(e.what())=="changed held duplicate");
    }
    check(first.discard_duplicate(a,false,20));
    check(first.discard_duplicate(a,false,21));
    check(first.discard_duplicate(a,true,22));

    // Negative control only examines the bus on ready. The old address
    // looks live again, so it takes the copy in place of the third reply.
    check(!late.discard_duplicate(a,true,22));
    check(!late.offer(a,true,22));
    Reply third{0,0,{{0,-54},{1,89}}};
    for (auto r : {&first,&late}) {
        Reply second{0,1,{{0,-91},{1,108}}};
        check(!r->discard_duplicate(second,true,26));
        check(!r->offer(second,true,26));
        r->collect(0,1);
    }
    check(!first.discard_duplicate(third,true,30));
    check(!first.offer(third,true,30));
    first.collect(0,0);
    check(first.used()==0);
    try {
        late.offer(third,true,30);
        throw std::runtime_error("alias missed");
    } catch (const std::logic_error& e) {
        check(std::string(e.what())=="duplicate buffered reply");
    }
    std::cout << "Clock 22: first-offer filter discarded the copy, ready-only control accepted it\n";
}
