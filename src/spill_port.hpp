#pragma once
#include "posted.hpp"

namespace arrayscope {

// One external transaction at a time. A controller reset cannot revoke it.
// Use absolute output indices for the backing store, including a possible odd tail.
class SpillPort {
    struct Beat {
        char op=0;
        int base=0, pos=0, size=0, due=0;
        std::array<int,2> data{};
    };
    Beat current, abandoned;
    std::array<int,256> memory{};
    QueueConfig service;
    unsigned sequence=0;
    bool eager=false;
    int retired=-1;

    bool available(const Beat& b, int t) const {
        return b.op && t>=b.due && service.ready[t%service.ready.size()]=='1';
    }

    void commit(const Beat& b) {
        if (b.op=='W') std::copy_n(b.data.begin(),b.size,memory.begin()+b.pos);
    }

public:
    Posted posted;
    void configure(std::string policy, const char* delays, const char* ready) {
        if (policy!="drain" && policy!="fence")
            throw std::invalid_argument("expected drain or fence");
        eager=policy=="fence";
        service.parse("1",delays,ready);
    }

    bool enabled() const { return posted.bytes() || !service.delays.empty(); }
    int stale_completion() const { return retired; }

    void tick(int t) {
        posted.tick(t);
        if (available(abandoned,t)) {
            commit(abandoned);
            retired=t;
            abandoned={};
        }
    }

    template<class Timer>
    void fence(Timer& clk) {
        while (abandoned.op) {
            clk.check_reset();
            bool done=available(abandoned,clk.cycle);
            clk.log('F',abandoned.base,abandoned.pos,4*abandoned.size,done,0,0);
            if (!done) ++clk.waits;
        }
    }

    void restart() {
        // Another reset can arrive before the previous request retires.
        // In that case the empty current slot must not erase the fence.
        if (!current.op) return;
        if (abandoned.op) throw std::logic_error("two blocking requests");
        abandoned=current;
        current={};
    }

    template<class Timer>
    void begin(Timer& clk) {
        if (!eager && abandoned.op) fence(clk);
    }

    template<class Timer>
    void transfer(Timer& clk, char op, int base, int pos, int lanes, int (&pair)[2]) {
        if (posted.bytes()) return posted.transfer(clk,op,base,pos,lanes,pair);
        fence(clk);
        if (op=='R') std::copy_n(memory.begin()+pos,lanes,pair);
        clk.issue(op,base,pos,4*lanes,op=='W'?pair[0]:0,op=='W'?pair[1]:0);
        int delay=service.delays[sequence++%service.delays.size()];
        current={op,base,pos,lanes,clk.cycle-1+delay,{pair[0],pair[1]}};
        for (;;) {
            clk.check_reset();
            bool done=available(current,clk.cycle);
            bool data=done && op=='R';
            clk.log('S',base,pos,4*lanes,done,data?pair[0]:0,data?pair[1]:0);
            if (done) break;
            ++clk.waits;
        }
        commit(current);
        current={};
    }
};
} // namespace arrayscope
