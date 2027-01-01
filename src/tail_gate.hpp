#pragma once
#include <stdexcept>

namespace arrayscope {

// One terminal job. Never revoke a slot already offered. A shifted
// opportunity returns to the 8-clock grid one clock per following grant.
class TailGate {
    int delay, armed_at=-1, recovery=-1, early=0;
public:
    explicit TailGate(int clocks) : delay(clocks) {
        if (delay < -1 || delay > 8) throw std::invalid_argument("tail delay");
    }

    bool slot(int clock, bool terminal_armed) {
        if (clock<0) throw std::invalid_argument("negative clock");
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
        if (advance>offset || advance>6-offset/8) return false;
        early=advance;
        recovery=clock+9;
        return true;
    }
};
}
