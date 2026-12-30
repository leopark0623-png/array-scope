#pragma once
#include <string>

namespace arrayscope {

// Frozen first-wait rule for the 15-grant fixture. Only completed
// transfers reach this register. At a real issue opportunity there is
// no outstanding packet, so count also equals the prior grant count.
class ProbePolicy {
    struct Reply { int take = -1; bool late = false; };
    Reply last, prior;
    int count = 0;
    int thresholds[3] = {};
    int total = 0;
public:
    // Program once from the replacement descriptor. Equal thresholds
    // are intentional on jobs shorter than four grants.
    void plan(int grants) {
        total = grants;
        for (int i=1; i<=3; ++i) thresholds[i-1] = int((1LL*i*total+3)/4);
    }
    int planned() const { return total; }
    int completed() const { return count; }
    int bucket() const {
        if (!total) return count/4;
        return (count>=thresholds[0]) + (count>=thresholds[1]) + (count>=thresholds[2]);
    }

    void accepted(int issue, int take) {
        prior = last;
        last = {take, take-issue>25};
        ++count;
    }

    bool select(int t, int hint, bool registered_free, bool delayed) const {
        if (t%64!=hint || count>=(total ? total : 16)) return false;
        const int horizon = t-int(delayed);
        const Reply& r = last.take>horizon ? prior : last;
        if (r.take<0) return false;
        const bool fresh = r.take==horizon;
        const int bucket = this->bucket();
        if (delayed) return bucket==3 && !r.late && !fresh;
        if (bucket==3) return fresh && (registered_free || !r.late);
        if (registered_free || r.late) return false;
        return (bucket==2 && fresh) || (bucket==1 && !fresh);
    }
};

// One outstanding live packet. Observe the port after both discards.
// Bit 0/1/2 identifies hint - 1, hint, hint + 1 (mod 64).
class PhaseLearner {
    int candidates = 7, before = 7, changed = -1;
    bool ready_seen = false, offered_at_24 = false;
    bool initial_miss = false;

    static int bit(int clock, int hint) {
        const int index = (clock + 65 - hint) % 64;
        return index < 3 ? 1 << index : 0;
    }
public:
    // The first live packet missed an available transfer at the
    // hinted phase. A late acceptance alone cannot establish this.
    bool confirmed() const { return initial_miss; }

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
        if (changed<0) initial_miss = here==2 && ready_seen;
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
