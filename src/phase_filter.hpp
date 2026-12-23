#pragma once
#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>

namespace arrayscope {

// Four greedy reads from clock 7, with two tagged slots. Each bit represents
// one periodic memory hypothesis, ordered 111, 112, 114, ..., 444.
class PhaseFilter {
    using Mask = std::uint32_t;
    static constexpr Mask all = (Mask(1)<<27)-1;
    Mask possible=all, at_last=0;
    std::array<int,2> pending{{-1,-1}};
    int clock=7, issues=0, takes=0;

    static int flight(int phase, int issue) {
        constexpr int delays[]={1,2,4};
        constexpr int stride[]={9,3,1};
        return delays[phase/stride[(issue-7)%3]%3];
    }

    int expected(int phase) const {
        int winner=-1, earliest=clock+1;
        for (int slot=0;slot<2;++slot) {
            const int t=pending[slot];
            if (t<0) continue;
            const int due=t+flight(phase,t);
            if (due<earliest || (due==earliest && winner>=0 && t<pending[winner])) {
                winner=slot;
                earliest=due;
            }
        }
        return winner;
    }

public:
    // Certified by the 24-bit paired search in the study. Recompute whenever
    // the job, allowed flights, READY horizon or arbitration rule changes.
    static constexpr Mask safe = (1u<<9)|(1u<<10)|(1u<<11)|(1u<<19)|
                                 (1u<<20)|(1u<<22)|(1u<<23);

    // The port presents a reply before this clock's new request is issued.
    // -1 denotes no offer or no issue. A held offer is visible even without a take.
    void sample(int t, int offer, bool take, int issue) {
        update(t,offer,take,issue,false);
    }

    // The return-only interface hides the slot until acceptance. During
    // a hold we can still eliminate candidates that predict no offer.
    void held(int t, int issue) { update(t,0,false,issue,true); }

private:
    void update(int t, int offer, bool take, int issue, bool hidden) {
        if (t!=clock || t>=64 || takes==4 || offer< -1 || offer>1 ||
            issue< -1 || issue>1 || (offer<0 && take) ||
            (issue>=0 && (issues==4 || pending[issue]>=0)))
            throw std::invalid_argument("bad phase sample");
        for (int i=0;i<27;++i)
            if (possible & (1u<<i)) {
                const int slot = expected(i);
                if (hidden ? slot < 0 : slot != offer) possible &= ~(1u<<i);
            }
        if (!possible) throw std::invalid_argument("impossible reply history");
        if (take) {
            ++takes;
            pending[offer]=-1;
        }
        if (issue>=0) {
            pending[issue]=t;
            if (++issues==4) at_last=possible;
        }
        ++clock;
    }

public:
    Mask candidates() const { return possible; }
    Mask finish(bool include_tail) const {
        if (takes!=4 || issues!=4) throw std::logic_error("incomplete trace");
        return include_tail ? possible : at_last;
    }
    bool pause(bool include_tail, bool trusted=false) const {
        return trusted && (finish(include_tail) & ~safe)==0;
    }
};
}
