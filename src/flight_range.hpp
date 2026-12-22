#pragma once
#include <algorithm>
#include <array>
#include <stdexcept>

namespace arrayscope {

// Observe only the receiver interface. One original response per issue.
// A cancelled reservation remains observable until its response transfers.
class FlightRange {
    std::array<int,8> launch;
    int earliest = 0, prior = -1;
    bool held = false;
public:
    struct Bounds { int low, high; };
private:
    Bounds latched{};
public:
    FlightRange() { launch.fill(-1); }

    void issue(int tag, int slot, int now) {
        auto& stamp = launch.at(2*tag+slot);
        if (stamp>=0) throw std::logic_error("range slot occupied");
        stamp = now;
    }

    void idle(int now) {
        if (held) throw std::logic_error("missing held reply");
        // No ready packet on an awake edge. Reset never calls idle().
        earliest = now+1;
        prior = -1;
    }

    Bounds offer(int tag, int slot, int now, bool ready) {
        auto& i = launch.at(2*tag+slot);
        if (i<0) throw std::logic_error("unreserved range reply");
        if (!held) {
            // Memory orders by (due, issue). A younger predecessor
            // rules out a tie. Every pending rival must still be able
            // to lose, even at its latest permitted due clock.
            earliest = std::max(i+1,earliest+int(prior>i));
            int latest = now;
            for (int j : launch)
                if (j>=0) latest = std::min(latest,j+64-int(j<i));
            if (earliest>latest) throw std::logic_error("empty flight interval");
            latched = {earliest-i,latest-i};
            prior = i;
        }
        held = !ready;
        if (ready) i = -1;
        return latched;
    }
};

} // namespace arrayscope
