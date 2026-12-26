#pragma once
#include <array>
#include <algorithm>
#include <vector>
#include <iostream>
#include <stdexcept>
#include <tuple>
#include <string>

namespace arrayscope {
// Each tag stores three control bits. A reset kills outstanding writes
// without releasing the resources needed to retire their replies.
class TagReceiver {
    unsigned busy=0, killed=0, high=0;
public:
    unsigned occupied() const { return busy; }
    unsigned cancelled() const { return killed; }
    unsigned upper() const { return high; }

    // Tags are -1 when absent. The producer holds stalled offers.
    // The returned mask selects the low or high descriptor word on this edge.
    unsigned edge(bool reset, int request, int word, bool send, int reply, bool take) {
        if (reset) {
            killed=busy;
            return 0;
        }
        if (request < -1 || request>1 || reply < -1 || reply>1 ||
            (request<0 ? send || word!=0 : word<0 || word>1) || (take && reply<0))
            throw std::invalid_argument("bad receiver pins");
        const unsigned src=request<0 ? 0u : 1u<<request;
        const unsigned dst=reply<0 ? 0u : 1u<<reply;
        if ((busy & src) || (busy & dst)!=dst)
            throw std::invalid_argument("tag ownership violation");
        const bool write_shadow=take && !(killed & dst);
        const unsigned write=write_shadow ? ((high & dst) ? 2u : 1u) : 0u;
        if (take) {
            busy &= ~dst;
            killed &= ~dst;
            high &= ~dst;
        }
        if (send) {
            busy |= src;
            if (word) high |= src;
        }
        return write;
    }
};

// Requests own a physical tag until the response handshake. Reset only
// unwinds the caller's shadow and the offered but unaccepted request.
class TaggedFetch {
    struct Slot {
        int owner=-1, word=0, due=0, issued=0;
        std::array<int,2> data{};
    };
    TagReceiver receiver;
    std::array<Slot,2> slots{};
    std::vector<std::array<int,2>> writes;
    std::vector<std::array<int,12>> samples;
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
    bool dedicated=false;
    int reply_burst=0;
    std::vector<std::array<int,5>> mux;
    int peak=0, dropped=0;
    void cancel() { receiver.edge(true,-1,0,false,-1,false); }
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

    void sample(int t, int generation, int valid, const std::array<int,4>& pending,
                int selected, const std::array<int,4>& active) {
        samples.push_back({t,generation,valid,pending[0],pending[1],pending[2],pending[3],
                           selected,active[0],active[1],active[2],active[3]});
    }

    void report(bool observe=false) const {
        if (reply_burst) {
            std::cout << ",\"reply_mux\":[";
            bool comma=false;
            for (auto [t,s,d,choice,ready]:mux) {
                if (comma) std::cout << ',';
                std::cout << '[' << t << ',' << s << ',' << d << ',' << choice << ',' << ready << ']';
                comma=true;
            }
            std::cout << ']';
        }
        if (!samples.empty()) {
            std::cout << ",\"descriptor_state\":[";
            bool first=true;
            for (const auto& row:samples) {
                std::cout << (first ? "[" : ",[") << row[0];
                for (std::size_t i=1;i<row.size();++i) std::cout << ',' << row[i];
                std::cout << ']';
                first=false;
            }
            std::cout << ']';
        }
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
    std::array<int,4> load(Timer& clk, const std::array<int,4>& record, bool observe,
                           bool data, int selected, const std::array<int,4>& active) {
        std::array<int,4> shadow{};
        int next=0, offered=-1, filled=0, release=0;
        // A reset unwinds load and drops this selection, not the requests.
        int locked=-1;
        int consecutive=0;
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
                // Pin a selected source through backpressure. Only accepted
                // replies spend the burst budget. A spill restores it.
                const auto& mask=clk.port.posted.return_mask();
                const bool ready=mask[t%mask.size()]=='1';
                if (reply_burst) {
                    const int spill=clk.port.posted.spill_offer(t);
                    take=false;
                    if (spill>=0 || tag>=0) {
                        if (locked<0)
                            locked=tag>=0 && (spill<0 || consecutive<reply_burst);
                        if (clk.trace) mux.push_back({t,spill,tag,locked,int(ready)});
                        if (ready) {
                            take=locked==1;
                            if (take) clk.port.posted.book_descriptor(t);
                            consecutive=take ? std::min(reply_burst,consecutive+1) : 0;
                            locked=-1;
                        }
                    }
                } else take=take && (dedicated ? ready : clk.port.posted.descriptor_grant(t));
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
            const unsigned write=receiver.edge(false,offered,offered<0 ? 0 : next,send,tag,take);
            if (write) {
                const int i=write==2 ? 2 : 0;
                shadow[i]=response.data[0];
                shadow[i+1]=response.data[1];
                filled |= int(write);
            }
            if (data) sample(t,owner,filled,shadow,selected,active);
            if (take) {
                if (observe) writes.push_back({t,int(write!=0)});
                // Generation numbers remain in the memory model for reporting.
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
