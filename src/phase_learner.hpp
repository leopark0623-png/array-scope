#pragma once
#include <string>

namespace arrayscope {

// One outstanding live packet. Observe the port after both discards.
// Bit 0/1/2 identifies hint - 1, hint, hint + 1 (mod 64).
class PhaseLearner {
    int candidates = 7, before = 7, changed = -1;
    bool ready_seen = false, offered_at_24 = false;

    static int bit(int clock, int hint) {
        const int index = (clock + 65 - hint) % 64;
        return index < 3 ? 1 << index : 0;
    }
public:
    bool block(int clock, int hint, bool delayed) const {
        int visible = delayed && changed==clock ? before : candidates;
        return visible && visible==bit(clock,hint);
    }

    // No latency table, future READY bits or actual slow phase are inputs.
    // Publish evidence only on acceptance, even in first-VALID mode.
    int sample(int t, int issue, int hint, const std::string& mode, bool ready, bool valid, bool restart, bool& conflict) {
        const int age = t-issue;
        if (age==24) offered_at_24 = valid;
        if (!ready || !valid) {
            if (ready && age>=24) ready_seen = true;
            return -1;
        }
        const int here = bit(issue,hint);
        before = candidates;
        changed = t;
        // Evidence from this packet alone. Both speeds may explain a held reply.
        int compatible = 7;
        if (age<24) compatible = 0;
        else if (mode=="valid") compatible = offered_at_24 ? (7 ^ here) : here;
        else if (age==24) compatible = 7 ^ here;
        else if (mode=="naive" || ready_seen) compatible = here;
        candidates &= compatible;
        conflict = before && !candidates;
        // Retain the contradicting observation, never the time of the shift.
        // A packet outside the hint window can still leave an empty set.
        if (restart && conflict) candidates = compatible;
        ready_seen = offered_at_24 = false;
        return candidates;
    }
};

} // namespace arrayscope
