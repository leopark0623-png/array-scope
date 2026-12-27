#pragma once
#include <stdexcept>

namespace trace_port {
// One burst per experiment. The caller clocks from edge zero, even before
// arrival. Reader resets do not reset this peer or its free-running clock.
class PhaseAdmission {
    int edge_ = 0;
    bool seen_ = false;
    bool launched_ = false;
    bool ready40_ = false;
public:
    // Returns a single launch pulse. Arrival is a pulse, not a level.
    bool step(bool arrival, bool trace_ready) {
        if (edge_ > 60 || (arrival && (seen_ || edge_ > 54)))
            throw std::logic_error("outside single-burst admission contract");
        const int now = edge_++;
        if (now == 40) ready40_ = trace_ready;
        seen_ |= arrival;
        if (!seen_ || launched_) return false;
        if (now == 14 || now == 24 || now == 39 ||
            (now == 41 && !ready40_) || now == 60) {
            launched_ = true;
            return true;
        }
        return false;
    }
};
} // namespace trace_port
