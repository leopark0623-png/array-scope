#pragma once
#include <array>
#include <stdexcept>
#include <string>

namespace trace_port {
struct PeerConfig {
    std::string policy;
    int count=0, start=0, latency=1, gap=0;
};

// A single outstanding synthetic read. Its reset domain is independent
// of the trace reader. Each channel owns a separate turn bit.
class TwoClients {
    PeerConfig cfg;
    int completed=0, next, due=-1;
    bool request_turn=false, return_turn=false;
    std::array<int,4> events{};

    // -1 idle, 0 trace, 1 peer. Fixed turns advance on physical slots.
    // Round robin advances past the actual winner, even on a solo grant.
    int pick(bool open,bool trace,bool peer,bool& turn) {
        if (!open) return -1;
        if (!enabled()) return trace ? 0 : -1;
        const bool valid[2]={trace,peer};
        int winner=turn;
        if (cfg.policy=="fixed") turn=!turn;
        else {
            if (!valid[winner]) winner^=1;
            if (valid[winner]) turn=winner==0;
        }
        return valid[winner] ? winner : -1;
    }

public:
    explicit TwoClients(const PeerConfig& config):cfg(config),next(cfg.start) {
        if (cfg.policy.empty() && cfg.count==0) return;
        if ((cfg.policy!="fixed" && cfg.policy!="rr") || cfg.count<1 || cfg.count>128 ||
            cfg.start<0 || cfg.start>512 || cfg.latency<1 || cfg.latency>256 ||
            cfg.gap<0 || cfg.gap>128)
            throw std::invalid_argument("invalid peer configuration");
    }
    bool enabled() const { return cfg.count>0; }
    bool done() const { return completed==cfg.count; }
    const std::array<int,4>& sample() const { return events; }

    bool retire(int t,bool open,bool trace) {
        const bool valid=due>=0 && t>=due;
        const int winner=pick(open,trace,valid,return_turn);
        events[2]=valid ? completed : -1;
        events[3]=winner==1;
        if (winner==1) {
            ++completed;
            due=-1;
            next=t+1+cfg.gap;
        }
        return winner==0;
    }
    bool launch(int t,bool open,bool trace) {
        const bool valid=!done() && due<0 && t>=next;
        const int winner=pick(open,trace,valid,request_turn);
        events[0]=valid ? completed : -1;
        events[1]=winner==1;
        if (winner==1) due=t+cfg.latency;
        return winner==0;
    }
};
} // namespace trace_port
