#pragma once
#include <stdexcept>

namespace arrayscope {

// One terminal job. Never revoke a slot already offered. A shifted
// opportunity returns to the 8-clock grid one clock per following grant.
class TailGate {
    int cap, elapsed=0;
    int delay, armed_at=-1, recovery=-1, early=0;
public:
    explicit TailGate(int clocks, int limit=5) : cap(limit), delay(clocks) {
        if (cap<0 || cap>5) throw std::invalid_argument("advance limit");
        if (delay < -1 || delay > 8) throw std::invalid_argument("tail delay");
    }

    // Earliest scalar eligibility after advancing by d is t+idle+8+spacing.
    // Its first request must miss the last displaced fixed slot at t+9d-8.
    static int scalar_limit(int idle, int spacing) {
        if (idle<0 || idle>64 || spacing<1 || spacing>64)
            throw std::invalid_argument("scalar service contract");
        const int limit=(idle+15+spacing)/9;
        return limit<5 ? limit : 5;
    }

    int ticks() const { return elapsed; }
    bool slot(int clock, bool terminal_armed) {
        if (clock!=elapsed) throw std::logic_error("nonconsecutive gate clock");
        ++elapsed;
        if (recovery>=0) {
            if (clock!=recovery) return false;
            recovery = --early ? clock+9 : -1;
            return true;
        }
        if (clock%8==2) return true;
        if (!terminal_armed || delay<0) return false;
        if (armed_at<0) armed_at=clock;
        if (clock-armed_at<delay) return false;
        const int advance=(10-clock%8)%8;
        const int offset=(clock+advance)%32;
        // Cannot move before the frame, or leave too few 9-clock
        // intervals to reach the next frame starting at offset zero.
        if (advance>cap || advance>offset || advance>6-offset/8) return false;
        early=advance;
        recovery=clock+9;
        return true;
    }
};
}
