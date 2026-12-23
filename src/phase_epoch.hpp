#pragma once
#include "phase_filter.hpp"

namespace arrayscope {

// Persistent state between complete jobs. The 27-bit observer is local to
// a single greedy job. Phase continuity includes the clock alignment.
class PhaseEpoch {
public:
    enum class Action { observe, bypass, pause };
    static constexpr std::uint32_t useful =
        (1u<<19)|(1u<<20)|(1u<<22)|(1u<<23);
    static_assert((useful & ~PhaseFilter::safe)==0);

    // Boundary information must arrive before the first issue. Observation
    // can be suppressed when no following job will use this evidence.
    Action begin(bool continuous=false, bool observe_for_next=false) {
        if (waiting) throw std::logic_error("missing completed observation");
        if (!continuous) state=Action::observe;
        if (state==Action::observe && !observe_for_next) return Action::bypass;
        waiting=state==Action::observe;
        return state;
    }

    void complete(const PhaseFilter& observation) {
        if (!waiting) throw std::logic_error("unexpected observation");
        const auto mask=observation.finish(true);
        if (!(mask & useful)) state=Action::bypass;
        else if (!(mask & ~PhaseFilter::safe)) state=Action::pause;
        waiting=false;
    }

private:
    Action state=Action::observe;
    bool waiting=false; // interface sequencing check within the job
};
}
