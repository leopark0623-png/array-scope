#pragma once
#include <stdexcept>

namespace trace_port {
// One burst per experiment. The caller clocks from edge zero, even before
// arrival. Reader resets do not reset this peer or its free-running clock.
enum class Timing { Periodic, GapAt41, UnknownGap149 };

class PhaseAdmission {
    int edge_ = 0;
    bool seen_ = false;
    bool launched_ = false;
    bool sample_ = false;
    Timing timing_;

    bool open(int now) const {
        if (timing_ == Timing::UnknownGap149) {
            // At 39 only a high sample permits launch. The next
            // unconditional slot at 41 covers the low branch.
            switch (now) {
            case 8: case 15: case 23: case 32: case 33:
            case 41: case 48: case 54: return true;
            case 39: return sample_;
            default: return false;
            }
        }
        if (timing_ == Timing::Periodic)
            return now == 14 || now == 24 || now == 39 ||
                   (now == 41 && !sample_) || now == 60;
        // A low sample permits two extra openings. Keep the unconditional
        // ones so a late arrival cannot miss the last chance to launch.
        switch (now) {
        case 6: case 12: case 18: case 23: case 27: case 33:
        case 39: case 42: case 48: case 54: return true;
        case 47: case 50: return !sample_;
        default: return false;
        }
    }
public:
    explicit PhaseAdmission(Timing timing) : timing_(timing) {}
    explicit PhaseAdmission(bool tolerate_slip=false)
        : PhaseAdmission(tolerate_slip ? Timing::GapAt41 : Timing::Periodic) {}
    // Returns a single launch pulse. Arrival is a pulse, not a level.
    bool step(bool arrival, bool trace_ready) {
        if (edge_ > 60 || (arrival && (seen_ || edge_ > 54)))
            throw std::logic_error("outside single-burst admission contract");
        const int now = edge_++;
        const int sample_edge = timing_ == Timing::UnknownGap149 ? 38 :
                                timing_ == Timing::GapAt41 ? 43 : 40;
        if (now == sample_edge) sample_ = trace_ready;
        seen_ |= arrival;
        if (!seen_ || launched_) return false;
        if (open(now)) {
            launched_ = true;
            return true;
        }
        return false;
    }
};
// One unknown delayed ready pulse, joint deadline 150. The caller starts
// this clock at edge zero. Only the arrival pulse is needed.
class UnknownSlipAdmission {
    int edge_ = 0;
    bool seen_ = false;
    bool launched_ = false;
public:
    bool step(bool arrival) {
        if (edge_ > 60 || (arrival && (seen_ || edge_ > 54)))
            throw std::logic_error("outside single-burst admission contract");
        seen_ |= arrival;
        switch (edge_++) {
        case 3: case 8: case 12: case 18: case 23: case 24: case 30:
        case 33: case 38: case 42: case 44: case 48: case 50: case 54:
            if (seen_ && !launched_) {
                launched_ = true;
                return true;
            }
        }
        return false;
    }
};
} // namespace trace_port
