#pragma once
#include "stream.hpp"

namespace arrayscope {

// Specialized to the four-term reset fixture in docs/HISTORY.md.
// One instance spans completed jobs. Each job gets a fresh Stream.
class HistoryGate final : public IssuePolicy {
public:
    enum class Tap { TransferReady, Valid };
    explicit HistoryGate(Tap tap) : tap_(tap) {
        if (tap!=Tap::Valid && tap!=Tap::TransferReady)
            throw std::invalid_argument("invalid history tap");
    }

    // Reuse evidence only under an explicit continuity contract.
    void begin(bool trusted_continuity=false) {
        if (active_) throw std::logic_error("unfinished history job");
        pause_ = trusted_continuity && learned_;
        active_ = true;
        learned_ = false;
        quiet_ = true;
        tick_ = grants_ = 0;
    }

    bool wait(int slot, const std::string& ready, bool eligible) override {
        if (!active_ || slot < -1 || slot > 1 || (ready!="0" && ready!="1") ||
            grants_ >= 4 || (tick_==0 && !eligible))
            throw std::invalid_argument("invalid history port");
        const bool hold = pause_ && tick_==0;
        if (eligible && !hold) ++grants_;
        // Relative clocks 1..3 are absolute clocks 8..10.
        if (!pause_ && tick_>=1 && tick_<=3) {
            const bool take = ready=="1" && slot>=0;
            // V9 is redundant for these six flight schedules.
            const bool seen = tap_==Tap::Valid ? tick_!=2 && slot>=0 : take;
            quiet_ = quiet_ && !seen;
            if (tick_==3 && tap_==Tap::TransferReady && ready=="0")
                quiet_ = false;
        }
        ++tick_;
        return hold;
    }

    void finish() {
        if (!active_ || grants_!=4 || tick_<4)
            throw std::logic_error("incomplete history job");
        // A paused job changes the first issue times. Freeze its prior verdict.
        learned_ = pause_ || quiet_;
        active_ = false;
    }

private:
    Tap tap_;
    bool active_=false, learned_=false, pause_=false, quiet_=false;
    unsigned tick_=0, grants_=0;
};

}
