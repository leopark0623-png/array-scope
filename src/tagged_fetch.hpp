#pragma once
#include <array>
#include <vector>
#include <iostream>
#include <stdexcept>
#include <tuple>
#include <string>

namespace arrayscope {
// Requests own a physical tag until the response handshake. Reset only
// unwinds the caller's shadow and the offered but unaccepted request.
class TaggedFetch {
    struct Slot {
        int owner=-1, word=0, due=0, issued=0;
        std::array<int,2> data{};
    };
    std::array<Slot,2> slots{};
    std::vector<std::array<int,2>> writes;
    int capacity=0, live=0;
    std::array<int,2> delay{};

    bool defer=false;
    std::string forecast;
    int feedback=0;

    // Only descriptor edges use this optional half-duplex port. A soft
    // reset discards the caller's offer but does not reset arbitration.
    std::string service;
    bool rotating=false, prefer_reply=false;
    int closed=0, idle=0, missed=0, requests=0, replies=0, contests=0;

    void arbitrate(int t, bool& send, bool& take) {
        if (service[t%service.size()]=='0') {
            send=take=false;
            ++closed;
            return;
        }
        const bool demand=send || take;
        if (send && take) ++contests;
        if (!rotating || (send && take)) {
            if (prefer_reply) send=false;
            else take=false;
        }
        if (!demand) ++idle;
        else if (!send && !take) ++missed;
        requests+=send;
        replies+=take;
        if (!rotating) prefer_reply=!prefer_reply;
        else if (send || take) prefer_reply=send;
    }

    // Use only programmed masks. Keep both nominal return dates even
    // when the second word can arrive first. Actual spills may steal grants.
    int second_offer(int issued, const std::string& read, const std::string& ack) const {
        auto grant=[](int t, const std::string& mask) {
            while (mask[t%mask.size()]!='1') ++t;
            return t;
        };
        int first=grant(issued+delay[0],ack);
        int second=grant(grant(issued+1,read)+delay[1],ack);
        if (first==second) second=grant(second+1,ack);
        int last=second-delay[1];
        while (read[last%read.size()]!='1') --last;
        return last;
    }

    int candidate(int now) const {
        int best=-1;
        for (int i=0;i<capacity;++i) {
            const auto& s=slots[i];
            if (s.owner<0 || s.due>now) continue;
            if (best<0 || std::tie(s.due,s.issued)<std::tie(slots[best].due,slots[best].issued))
                best=i;
        }
        return best;
    }

public:
    int peak=0, dropped=0;
    void configure(int count, int first, int second, bool postpone=false,
                   const std::string& nominal={}, int timeout=0) {
        forecast=nominal;
        feedback=timeout;
        if ((!forecast.empty() || feedback) && count!=2)
            throw std::invalid_argument("issue control requires two tags");
        if (postpone && count!=2) throw std::invalid_argument("--defer requires two tags");
        defer=postpone;
        if (count<1 || count>2 || first<1 || first>64 || second<1 || second>64)
            throw std::invalid_argument("invalid tag count or latency");
        capacity=count;
        delay={first,second};
    }

    void share(const std::string& policy, const std::string& mask) {
        if ((policy!="rr" && policy!="fixed-r" && policy!="fixed-p") ||
            mask.size()>32 || mask.find('1')==mask.npos || mask.find_first_not_of("01")!=mask.npos)
            throw std::invalid_argument("expected --setup-port rr|fixed-r|fixed-p mask");
        rotating=policy=="rr";
        prefer_reply=policy=="fixed-p";
        service=mask;
    }

    void report(bool observe=false) const {
        if (observe) {
            std::cout << ",\"shadow_writes\":[";
            bool first=true;
            for (auto [clock,enable]:writes) {
                if (!first) std::cout << ',';
                first=false;
                std::cout << '[' << clock << ',' << enable << ']';
            }
            std::cout << ']';
        }
        if (!service.empty())
            std::cout << ",\"setup_port\":{\"closed\":" << closed << ",\"idle\":" << idle
                      << ",\"missed\":" << missed << ",\"requests\":" << requests
                      << ",\"replies\":" << replies << ",\"contests\":" << contests << '}';
    }

    template<class Timer>
    std::array<int,4> load(Timer& clk, const std::array<int,4>& record, bool observe=false) {
        std::array<int,4> shadow{};
        int next=0, offered=-1, filled=0, release=0;
        while (next<2 || live) {
            clk.check_reset();
            const int t=clk.cycle, owner=clk.restarts;
            // Allocate from the pre-edge free set. Pin the tag on a stall.
            if (next<2 && offered<0 && t>=release) {
                for (int i=0;i<capacity;++i)
                    if (slots[i].owner<0) { offered=i; break; }
            }
            bool send=offered>=0;
            const int tag=candidate(t);
            const Slot response=tag<0 ? Slot{} : slots[tag];
            bool take=tag>=0;
            if (service.empty()) {
                send=send && clk.read[t%clk.read.size()]=='1';
                take=take && clk.port.posted.descriptor_grant(t);
            } else arbitrate(t,send,take);
            if (clk.trace) {
                std::cout << (t?",[":"[") << "\"G\"," << owner << ','
                          << (offered<0?-1:8*next) << ',' << offered << ',' << send
                          << ',' << tag << ',' << take << ',' << response.owner
                          << ',' << (tag<0?-1:8*response.word) << ',' << response.data[0]
                          << ',' << response.data[1] << ']';
            }
            clk.tick();
            if (!send && !take) ++clk.waits;
            if (take) {
                // Observe the enable that actually gates the shadow registers.
                // A discarded reply still releases its tag and counts as stale.
                const bool write_shadow=response.owner==owner;
                if (observe) writes.push_back({t,int(write_shadow)});
                if (write_shadow) {
                    const int i=2*response.word;
                    shadow[i]=response.data[0];
                    shadow[i+1]=response.data[1];
                    filled |= 1<<response.word;
                }
                if (response.owner!=owner) ++dropped;
                slots[tag]=Slot{};
                --live;
            }
            if (send) {
                if (next==0) {
                    if (feedback) release=t+feedback;
                    else if (!forecast.empty()) release=second_offer(t,clk.read,forecast);
                    else if (defer) release=second_offer(t,clk.read,clk.port.posted.return_mask());
                }
                slots[offered]={owner,next,t+delay[next],t,{record[2*next],record[2*next+1]}};
                ++next;
                offered=-1;
                clk.bytes['L']+=8;
                if (++live>peak) peak=live;
            }
            // A transfer, including a stale reply on A's issue edge, can
            // unlock B only on the following clock. Never withdraw an offer.
            if (feedback && take && next==1) release=0;
        }
        if (filled!=3) throw std::logic_error("incomplete descriptor");
        return shadow;
    }
};
} // namespace arrayscope
