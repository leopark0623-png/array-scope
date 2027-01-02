#pragma once
#include <cstdint>
#include <limits>
#include <stdexcept>

namespace arrayscope {

// One fixed calendar and at most one request in flight. tick() returns the
// pins sampled at the edge, then the next tick sees the updated registers.
class PulsePort {
public:
    enum Stage { idle, lookup, fold, offer };
    struct Inputs {
        bool reset, cancel, valid;
        int start, count;
        bool ready;
    };
    struct Pins {
        Stage stage;
        int anchor, bits_left, remainder;
        bool ready, valid, overflow;
        int grant;
    };

    PulsePort(int period, int phase, int lanes, bool reuse)
        : period_(period), phase_(phase), lanes_(lanes),
          mask_(period>0 && !(period & (period-1))), reuse_(reuse && !mask_) {
        static_assert(std::numeric_limits<int>::digits==31, "32-bit timestamps required");
        if (period<2 || period>64 || phase<0 || phase>=period ||
            (lanes!=1 && lanes!=2 && lanes!=4 && lanes!=8))
            throw std::invalid_argument("pulse calendar");
    }

    Pins tick(Inputs in) {
        const bool flush=in.reset || in.cancel;
        const bool visible=!flush && stage_==offer;
        Pins pins{stage_, anchor_, bits_, rem_, !flush && stage_==idle,
                  visible, visible && overflow_, visible ? grant_ : 0};

        if (flush) {
            if (in.reset) anchor_=-1;
            clear();
            return pins;
        }
        switch (stage_) {
        case idle:
            if (in.valid) {
                if (in.start<0 || in.count<1)
                    throw std::invalid_argument("pulse request");
                start_=in.start;
                count_=in.count;
                if (mask_ || reuse_) stage_=lookup;
                else begin_fold();
            }
            break;
        case lookup: {
            const auto distance=std::int64_t(start_)-anchor_;
            if (mask_) {
                finish((unsigned(phase_)-unsigned(start_)) & unsigned(period_-1));
            } else if (anchor_>=0 && distance > -period_ && distance <= period_) {
                finish(distance<=0 ? -distance : period_-distance);
            } else {
                begin_fold();
            }
            break;
        }
        case fold:
            // Each bit extends a reduced prefix by one digit in base two.
            for (int i=0; i<lanes_; ++i) {
                --bits_;
                rem_=2*rem_+int((unsigned(start_)>>bits_)&1u);
                if (rem_>=period_) rem_-=period_;
            }
            if (!bits_) finish(phase_-rem_+(phase_<rem_ ? period_ : 0));
            break;
        case offer:
            if (in.ready) {
                if (reuse_ && !overflow_) anchor_=grant_;
                clear();
            }
            break;
        }
        return pins;
    }

private:
    const int period_, phase_, lanes_;
    const bool mask_, reuse_;
    Stage stage_=idle;
    int anchor_=-1, start_=0, count_=0, bits_=0, rem_=0, grant_=0;
    bool overflow_=false;

    void clear() {
        stage_=idle;
        bits_=rem_=grant_=0;
        overflow_=false;
    }
    void begin_fold() {
        bits_=32;
        stage_=fold;
    }
    void finish(std::int64_t wait) {
        const auto end=start_+wait+std::int64_t(count_-1)*period_;
        overflow_=end>std::numeric_limits<int>::max();
        grant_=overflow_ ? 0 : int(end);
        stage_=offer;
    }
};
}
