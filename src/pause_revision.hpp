#pragma once
#include <algorithm>
#include <array>
#include <map>
#include <stdexcept>

namespace arrayscope {

// One reading can replace only the uncommitted part of a 64-job plan.
class PauseRevision {
public:
    using Plan = std::array<int,3>;
    struct Policy {
        int sample, locked, width;
        Plan fallback;
        std::map<int,Plan> branches;
    };

    explicit PauseRevision(const Policy &p) : policy(p), plan(p.fallback) {
        if (p.sample < 3 || p.sample > p.locked || p.locked > 63 ||
            p.width < 1 || p.width > 65535 || !valid(plan))
            throw std::invalid_argument("invalid deadline or plan");
        for (auto &[bin, candidate] : p.branches) {
            if (bin < 1/p.width || bin > 65535/p.width || !valid(candidate))
                throw std::invalid_argument("invalid branch");
            for (int j = 3; j <= p.locked; ++j)
                if (contains(candidate,j) != contains(plan,j))
                    throw std::invalid_argument("changes a committed pause");
        }
    }

    // Jobs 1 and 2 have finished. One call per subsequent completion.
    // Return the gap before the next job, in clocks. -1 means no report.
    int commit(int report = -1) {
        if (done == 64) throw std::logic_error("batch complete");
        if (report != -1 && (done+1 != policy.sample || report < 1 || report > 65535))
            throw std::invalid_argument("invalid or mistimed report");
        ++done;
        const int gap = contains(plan,done) ? 2 : 0;
        if (report != -1) {
            auto it = policy.branches.find(report/policy.width);
            if (it != policy.branches.end()) plan = it->second;
        }
        return gap;
    }
private:
    static bool valid(Plan p) {
        return 3 <= p[0] && p[0] < p[1] && p[1] < p[2] && p[2] <= 63;
    }
    static bool contains(Plan p, int j) {
        return std::find(p.begin(),p.end(),j) != p.end();
    }
    Policy policy;
    Plan plan;
    int done = 2;
};
}
