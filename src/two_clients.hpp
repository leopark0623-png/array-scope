#pragma once
#include <array>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace trace_port {
struct PeerConfig {
    std::string policy;
    int count=0, start=0, latency=1, gap=0, depth=1;
    std::string ready="";
    enum class Order { ordered, tagged, oldest };
    Order order=Order::ordered;
    std::vector<int> delays{};
    bool output_buffer=false;

    int delay(int seq) const {
        return delays.empty() ? latency : delays[seq%delays.size()];
    }
};

// A slot stays reserved until the ordered word is accepted or copied
// into the optional output register. Reset is independent
// of the trace reader. Each channel owns a separate turn bit.
class TwoClients {
    friend struct JitterSearch;
    PeerConfig cfg;
    struct Slot {
        int due=0, reusable=0;
        bool filled=false;
        std::uint32_t data=0;
    };
    std::array<Slot,8> slots{};
    std::array<std::int64_t,5> sink{};
#ifdef ARRAYSCOPE_SINK_PROBE
    bool sampled_ready=false;
#endif
    int granted=0, returned=0, completed=0, held=-1;
    // completed counts released slots. A full register owns word completed-1.
    bool full=false;
    std::uint32_t output=0;
    bool request_turn=false, return_turn=false;
    std::array<int,4> events{};

    // Search in sequence order, even when the physical index wraps.
    // A later arrival cannot displace a previously offered word.
    int candidate(int t) const {
        if (held>=0) return held;
        int best=-1;
        for (int seq=completed;seq<granted;++seq) {
            const auto& slot=slots[seq%cfg.depth];
            if (slot.filled) continue;
            if (cfg.order==PeerConfig::Order::ordered) return slot.due<=t ? seq : -1;
            if (cfg.order==PeerConfig::Order::oldest && slot.due<=t) return seq;
            if (slot.due<=t && (best<0 || slot.due<slots[best%cfg.depth].due))
                best=seq;
        }
        return best;
    }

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
    explicit TwoClients(const PeerConfig& config):cfg(config) {
        if (cfg.output_buffer && (cfg.order!=PeerConfig::Order::ordered || cfg.ready.empty()))
            throw std::invalid_argument("output buffer requires an ordered peer window");
        if ((cfg.order!=PeerConfig::Order::ordered && cfg.delays.empty()) || cfg.delays.size()>32 ||
            (!cfg.delays.empty() && (cfg.ready.empty() || cfg.delays.front()!=cfg.latency)))
            throw std::invalid_argument("invalid peer delays");
        for (int d:cfg.delays)
            if (d<1 || d>256) throw std::invalid_argument("invalid peer delay");
        if (cfg.policy.empty() && cfg.count==0 && cfg.ready.empty() && cfg.depth==1) return;
        if ((cfg.policy!="fixed" && cfg.policy!="rr") || cfg.count<1 || cfg.count>128 ||
            cfg.start<0 || cfg.start>512 || cfg.latency<1 || cfg.latency>256 ||
            cfg.gap<0 || cfg.gap>128 || cfg.depth<1 || cfg.depth>8 ||
            (cfg.ready.empty() ? cfg.depth!=1 :
             (cfg.ready.size()>32 || cfg.ready.find('1')==std::string::npos ||
              cfg.ready.find_first_not_of("01")!=std::string::npos)))
            throw std::invalid_argument("invalid peer configuration");
    }
    bool enabled() const { return cfg.count>0; }
    bool replies_complete() const { return returned==cfg.count; }
    bool done() const { return completed==cfg.count && !full; }
    const std::array<int,4>& sample() const { return events; }

    // Observe post-edge ownership separately from the pre-transfer sink.
    std::array<std::int64_t,3> storage_sample() const {
        return {completed, full ? completed-1 : -1, full ? output : 0u};
    }

    const auto& sink_sample() const { return sink; }
#ifdef ARRAYSCOPE_SINK_PROBE
    bool ready_sample() const { return sampled_ready; }
#endif

    bool retire(int t,bool open,bool trace,bool sink_ready=true) {
        const int seq=candidate(t);
        const int winner=pick(open,trace,seq>=0,return_turn);
        held=winner==1 ? -1 : seq;
        events[2]=seq;
        events[3]=winner==1;
        if (winner==1) {
            auto& response=slots[seq%cfg.depth];
            response.data=0xa5000000u | (unsigned(seq)<<8) | unsigned(255-seq);
            response.filled=true;
            ++returned;
        }
        // An empty queue can forward the arriving word on this edge.
        // The local sink runs even when both shared channels are closed.
        auto& head=slots[completed%cfg.depth];
        const bool offer=full || head.filled;
        const bool ready=sink_ready && (cfg.ready.empty() || cfg.ready[t%cfg.ready.size()]=='1');
#ifdef ARRAYSCOPE_SINK_PROBE
        sampled_ready=ready;
#endif
        const bool fire=offer && ready;
        sink={offer ? completed-int(full) : -1,full ? output : (offer ? head.data : 0u),fire,0,0};
        // A bypass consumes the head directly. A blocked bypass saves
        // it. A drain can also replace the old register on this edge.
        const bool bypass=!full && fire;
        if (fire) full=false;
        if (head.filled && (bypass || (cfg.output_buffer && !full))) {
            if (!bypass) {
                output=head.data;
                full=true;
            }
            head.filled=false;
            head.reusable=t+1+cfg.gap;
            ++completed;
        }
        return winner==0;
    }
    bool launch(int t,bool open,bool trace) {
        auto& tail=slots[granted%cfg.depth];
        const bool valid=granted<cfg.count && granted-completed<cfg.depth &&
                         t>=cfg.start && t>=tail.reusable;
        const int winner=pick(open,trace,valid,request_turn);
        events[0]=valid ? granted : -1;
        events[1]=winner==1;
        if (winner==1) {
            tail.due=t+cfg.delay(granted);
            ++granted;
        }
        sink[3]=granted-completed+int(full);
        sink[4]=returned-completed+int(full);
        return winner==0;
    }
};
} // namespace trace_port
