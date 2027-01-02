#pragma once
#include <array>
#include <cstdint>
#include <limits>
#include <stdexcept>

namespace arrayscope {

// One immutable calendar per instance. Only the pulse grant path uses this unit.
class PulsePhase {
    int anchor=-1;
    int bound_period=0, bound_phase=0;
public:
    // Completed mask, fold, local and anchor-write operations.
    using Counts=std::array<int,4>;

    template<class Charge>
    int nth(int start,int count,int period,int phase,int lanes,bool reuse,
            Counts& stats,Charge charge) {
        if (start<0 || count<1 || period<2 || period>64 || phase<0 || phase>=period ||
            (lanes!=1 && lanes!=2 && lanes!=4 && lanes!=8))
            throw std::invalid_argument("pulse descriptor");
        if (anchor>=0 && (period!=bound_period || phase!=bound_phase))
            throw std::logic_error("pulse calendar changed");

        const bool mask=(period & (period-1))==0;
        const std::int64_t delta=std::int64_t(start)-anchor;
        const bool local=!mask && reuse && anchor>=0 && delta>-period && delta<=period;
        int wait=0;
        if (mask) {
            charge();
            wait=(unsigned(phase)-unsigned(start)) & unsigned(period-1);
        } else if (local) {
            charge();
            wait=int(delta<=0 ? -delta : period-delta);
        } else {
            if (reuse) charge(); // unsuccessful anchor lookup
            unsigned rem=0;
            for (int bit=31;bit>=0;--bit) {
                if ((bit & (lanes-1))==lanes-1) charge();
                rem=(rem<<1) | ((std::uint32_t(start)>>bit)&1u);
                if (rem>=unsigned(period)) rem-=unsigned(period);
            }
            wait=phase-int(rem);
            if (wait<0) wait+=period;
        }
        const auto end=std::int64_t(start)+wait+std::int64_t(count-1)*period;
        if (end>std::numeric_limits<int>::max()) throw std::overflow_error("pulse timestamp");
        if (reuse && !mask && end!=anchor) {
            charge(); // a cutoff here leaves the old anchor intact
            anchor=int(end);
            bound_period=period;
            bound_phase=phase;
            ++stats[3];
        }
        ++stats[mask ? 0 : local ? 2 : 1];
        return int(end);
    }
};
}
