#pragma once
#include "phase_filter.hpp"
#include "return_monitor.hpp"

namespace arrayscope {

// For the four-read greedy fixture only. Reconstruct issue locally
// from in-order retirement, transfer times and fixed slot priority.
class LivePhase final : public ReturnMonitor {
    PhaseFilter filter;
    std::array<int,2> free_at{{9,0}};
    std::array<int,2> queue{};
    std::array<bool,2> arrived{};
    int next=0, count=0, issued=0, accepted=0;
    bool holding=false, bad=false;

    void consume(int t, bool reset, ReturnBeat beat) {
        if (t!=next || reset!=(t==0 || t==4) || beat>ReturnBeat::held)
            throw std::invalid_argument("bad return framing");
        ++next;
        if (t<7 || accepted==4) {
            // The cancelled request uses slot zero at clock 5. Its
            // transfer is the reason that slot is unavailable until 9.
            if (beat!=(t==5 ? ReturnBeat::take0 : ReturnBeat::idle))
                throw std::invalid_argument("unexpected return outside job");
            return;
        }
        if (holding && beat==ReturnBeat::idle)
            throw std::invalid_argument("lost held reply");
        holding=beat==ReturnBeat::held;
        const int slot=beat==ReturnBeat::take0 ? 0 : beat==ReturnBeat::take1 ? 1 : -1;
        if (slot>=0) {
            if (arrived[slot] || !occupied(slot))
                throw std::invalid_argument("unmatched transfer");
            arrived[slot]=true;
            free_at[slot]=t+4;
            ++accepted;
        }
        if (count && arrived[queue[0]]) {
            arrived[queue[0]]=false;
            queue[0]=queue[1];
            --count;
        }
        int grant=-1;
        if (issued<4 && count<2) {
            for (int s=0;s<2;++s) {
                if (occupied(s) || free_at[s]>t) continue;
                grant=s;
                queue[count++]=s;
                ++issued;
                break;
            }
        }
        if (holding) filter.held(t,grant);
        else filter.sample(t,slot,slot>=0,grant);
    }

    bool occupied(int slot) const {
        return (count>0 && queue[0]==slot) || (count>1 && queue[1]==slot);
    }

public:
    void edge(int clock, bool reset, ReturnBeat beat) override {
        if (bad) throw std::logic_error("invalidated capture");
        bad=true;
        consume(clock,reset,beat);
        bad=false;
    }

    const PhaseFilter& result() const {
        if (bad || accepted!=4) throw std::logic_error("incomplete capture");
        return filter;
    }
};
}
