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

// Leave one cancelled sibling in the tag throughout a full serial wrap.
// At the deadline, the old offer and the next reservation share an edge.
static void pooled_wrap(int bound, int bits) {
    ReplySlots slots(2,bound,bits);
    check(slots.reserve(0,1,0,true)==0);
    check(slots.reserve(0,1,1,true)==1);
    slots.cancel();
    Reply original{0,0,{{0,-128}},0};
    check(!slots.discard_duplicate(original,true,2));
    check(slots.offer(original,true,2));
    for (int seq=1;seq<(1<<bits);++seq) {
        check(slots.reserve(0,1,1+seq,true)==0);
        check(slots.sequence(0,0)==seq);
        Reply live{0,0,{{0,seq}},seq};
        check(!slots.discard_duplicate(live,true,2+seq));
        check(!slots.offer(live,true,2+seq));
        slots.collect(0,0);
    }
    int d=2+bound;
    check(!slots.can_issue(0,d-1,true) && !slots.can_issue(0,d));
    ReplySlots late=slots;
    check(slots.discard_duplicate(original,false,d));
    for (auto r : {&slots,&late}) {
        check(r->reserve(0,1,d,true)==0);
        check(r->sequence(0,0)==0);
    }
    // Negative control. First observed one edge too late, the old
    // payload is indistinguishable from a fresh, correctly shaped reply.
    check(!late.discard_duplicate(original,true,d+1));
    check(!late.offer(original,true,d+1));
    Reply fresh{0,0,{{0,127}},0};
    check(rejected(late,fresh,d+2));

    auto saved=slots;
    saved.cancel();
    check(saved.discard_duplicate(original,true,d+2));
    check(saved.offer(fresh,true,d+3));
    check(slots.discard_duplicate(original,true,d+1));
    check(!slots.discard_duplicate(fresh,true,d+2));
    check(!slots.offer(fresh,true,d+2));
    slots.collect(0,0);
    for (auto r : {&slots,&saved}) {
        check(r->offer({0,1,{{0,4}}},true,d+4));
        check(r->used()==0);
    }
}

// Keep the sibling occupied to force a specific address. Each slot
// must use exactly its own alphabet, including after cancellation.
static void mixed_wrap(unsigned mask,int addr,int bound) {
    const int tag=addr/2, slot=addr%2;
    const int size=(mask & (1u<<addr)) ? 3 : 2;
    ReplySlots bank(2,bound,1,false,mask);
    check(bank.reserve(tag,1,0,true)==0);
    check(bank.reserve(tag,1,1,true)==1);
    bank.cancel();
    Reply oldest{tag,slot,{{0,-128}},0};
    for (int i=0;i<size;++i) {
        if (i) check(bank.reserve(tag,1,1+i,true)==slot);
        check(bank.sequence(tag,slot)==i);
        Reply r{tag,slot,{{0,i-128}},i};
        check(!bank.discard_duplicate(r,true,2+i));
        check(bank.offer(r,true,2+i)==(i==0));
        if (i) bank.collect(tag,slot);
    }
    bool invalid=false;
    try { bank.discard_duplicate({tag,slot,{{0,1}},size},true,2+size); }
    catch (const std::logic_error&) { invalid=true; }
    check(invalid);
    const int deadline=2+bound;
    check(!bank.can_issue(tag,deadline-1,true));
    check(bank.discard_duplicate(oldest,false,deadline));
    check(bank.reserve(tag,1,deadline,true)==slot);
    check(bank.sequence(tag,slot)==0);
    bank.cancel();
    check(bank.discard_duplicate(oldest,true,deadline+2));
    Reply fresh{tag,slot,{{0,127}},0};
    check(!bank.discard_duplicate(fresh,true,deadline+3));
    check(bank.offer(fresh,true,deadline+3));
    check(bank.offer({tag,1-slot,{{0,42}},0},true,deadline+4));
    check(bank.used()==0);
}

int main() {
    for (unsigned mask=0;mask<16;++mask)
        for (int addr=0;addr<4;++addr)
            for (int h=4;h<=64;++h) mixed_wrap(mask,addr,h);
    std::cout<<"3904 per-slot sequence wraps checked\n";

    for (int bits=0;bits<=3;++bits)
        for (int bound=8;bound<=64;++bound) pooled_wrap(bound,bits);
    std::cout << "228 pooled wraps with deadline holds, resets and late aliases checked\n";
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
