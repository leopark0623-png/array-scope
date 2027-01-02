#pragma once
#include "pulse_port.hpp"
#include <array>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

namespace arrayscope {

// One serialized decision timeline. Only a pulse query drives a port.
// Gaps between transactions are other work charged by TailGate.
class ClockedGrants {
    std::array<std::optional<PulsePort>,3> ports;
    std::string ready;
    int budget=0;
public:
    struct Query {
        int begin, channel, start, count;
        int anchor=-1, offer=-1, stop=-1, result=-1, cancelled_stage=-1;
    };
    std::vector<Query> trace;

    ClockedGrants(int units, const std::string& pattern) : ready(pattern), budget(units) {
        if (units<0 || ready.size()>64 || ready.find('1')==std::string::npos ||
            ready.find_first_not_of("01")!=std::string::npos)
            throw std::invalid_argument("response pattern");
    }

    template<class Charge>
    int nth(int ch,int start,int count,int period,int phase,int lanes,bool reuse,
            const int& remaining,Charge charge) {
        if (!remaining) charge(); // no input transfer on a depleted budget
        auto& port=ports.at(ch);
        if (!port) port.emplace(period,phase,lanes,reuse);
        trace.push_back({budget-remaining,ch,start,count});
        auto& q=trace.back();
        for (;;) {
            const int t=budget-remaining;
            if (!remaining) {
                // At the boundary no new paid edge can run. Cancel takes
                // priority even if the next edge would accept a reply.
                auto pins=port->tick({false,true,false,0,0,true});
                if (pins.valid || pins.ready || pins.anchor!=q.anchor)
                    throw std::logic_error("non-atomic deadline");
                q.cancelled_stage=pins.stage;
                q.stop=t;
                charge(); // raises the same cutoff as any other probe
                throw std::logic_error("unmetered port");
            }
            const bool issue=t==q.begin;
            const bool take=ready[t%ready.size()]=='1';
            charge();
            const auto pins=port->tick({false,false,issue,start,count,take});
            if (issue) q.anchor=pins.anchor;
            if (pins.ready!=issue || pins.anchor!=q.anchor)
                throw std::logic_error("unexpected port state");
            if (!pins.valid) continue;
            if (q.offer<0) q.offer=t;
            if (!take) continue;
            if (pins.overflow) throw std::overflow_error("grant timestamp");
            q.stop=t+1;
            q.result=pins.grant;
            return q.result;
        }
    }
};
}
