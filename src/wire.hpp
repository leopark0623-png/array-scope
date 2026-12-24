#pragma once
#include <array>
#include <algorithm>
#include <limits>
#include <string>
#include <cstdint>
#include <stdexcept>
#include <utility>
#include <vector>

namespace arrayscope {

// At an awake edge, can we grant an original and still present the last
// copy on time? No future reset positions are visible. The mask repeats.
inline bool spare_turn(const std::string& mask, int now, int deadline,
                       int remaining, int losses) {
    if (losses<0 || now>=deadline) return false;
    // The last competing transfer completes now. Only one awake edge
    // is needed to PRESENT the final copy, even with ready low.
    if (remaining==1 && mask[now%mask.size()]=='1')
        return deadline-now>losses;
    // An original plus R-1 copies must handshake before D. Reserve
    // one additional eligible edge per possible interruption.
    int slots=0;
    for (int t=now;t<deadline;++t) slots+=mask[t%mask.size()]=='1';
    return slots>=remaining+losses;
}

// This is the complete data visible on a valid return. Lane positions are
// ascending. The memory scheduler's issue time never crosses this boundary.
struct Reply {
    int tag, slot;
    std::vector<std::pair<int,int>> lanes;
    int sequence = 0;
};

// Offline memory-side experiment. Arm after two original transfers.
// The first offered packet owns the port until a non-reset READY edge.
// The second only needs an awake edge to meet its first-offer deadline.
struct PairConflict : std::invalid_argument {
    PairConflict() : std::invalid_argument("no legal pair of first offers") {}
};

// Relative to the second original transfer, the earliest first offer
// costs one edge. Only the first copy's handshake gates the second offer.
struct NoGuarantee : std::invalid_argument {
    NoGuarantee() : std::invalid_argument("no guaranteed order") {}
};

inline int guaranteed_orders(int gap,int lifetime,int lag_a,int lag_b,int stalls,int resets) {
    if (gap<=0 || lifetime<1 || lifetime>64 || lag_a<1 || lag_a>lifetime ||
        lag_b<1 || lag_b>lifetime || stalls<0 || stalls>64 || resets<0 || resets>64)
        throw std::invalid_argument("invalid service contract");
    const int release[]={std::max(1,lag_a-gap),lag_b};
    const int deadline[]={lifetime-gap,lifetime};
    int orders=0;
    for (int i=0;i<2;++i) {
        const int j=1-i;
        // Resets used to delay the first offer cannot also delay the second.
        const int last=std::max(release[j],release[i]+stalls+1)+resets;
        if (release[i]+resets<=deadline[i] && last<=deadline[j]) orders|=1<<i;
    }
    return orders;
}

enum class Sharing { reserve, fill, greedy, credit, rolling, lend };

inline bool arms_on_transfer(Sharing mode) {
    return mode==Sharing::rolling || mode==Sharing::lend;
}

// A-first rolling service. B can be accepted one edge after A, leaving
// at most max(1, a-1) clocks until the next chance to present A.
// Even if A then stalls S times, B must still get an offer by age H.
inline bool rolling_fits(int h,int a,int b,int stalls,int resets) {
    return std::max({a,b,std::max(1,a-1)+stalls+1})+resets<=h;
}

struct PairReplay {
    Sharing sharing=Sharing::reserve;

    // Caller holds an awake edge and an unlocked port. Budget for a
    // complete original transfer before the fixed suffix of copies.
    bool fits(int now,int lifetime) const {
        std::int64_t t=std::int64_t(now)+stall_limit+1;
        for (int i : {first,1-first}) {
            if (done[i] || (arms_on_transfer(sharing) && i>=count)) continue;
            const std::int64_t origin=accepted[i];
            t=std::max(t,origin+delay[i]);
            if (t+(reset_limit-resets)>origin+lifetime) return false;
            t+=stall_limit+1;
        }
        return true;
    }
    bool grant_original(int now,int lifetime,bool due,bool locked) const {
        if (locked) return true;
        if (!due || stalls || sharing==Sharing::reserve) return false;
        if ((sharing==Sharing::fill || sharing==Sharing::rolling) && offer(now)>=0) return false;
        // Lend may defer even a released copy. With only A armed,
        // fits protects A across the handshake. If that handshake arms B,
        // rolling_fits already covers B even at the shortest spacing.
        return fits(now,lifetime);
    }
    void sample_original(bool ready) {
        if (ready) stalls=0;
        else if (++stalls>stall_limit)
            throw std::invalid_argument("original stall limit exceeded");
    }

    int stall_limit=-1, reset_limit=0, stalls=0, resets=0, first=0;
    bool earliest=false;
    bool bounded() const { return stall_limit>=0; }
    void reserve_order(int lifetime) {
        const int orders=guaranteed_orders(accepted[1]-accepted[0],lifetime,
                                           delay[0],delay[1],stall_limit,reset_limit);
        if (!orders) throw NoGuarantee();
        first=(orders&1) ? 0 : 1;
        if (orders==3 && earliest && delay[0]-(accepted[1]-accepted[0])>delay[1])
            first=1;
    }
    // Select before sampling READY. Ownership changes only on acceptance.
    int offer(int now) const {
        const int i=done[first] ? 1-first : first;
        return now-accepted[i]>=delay[i] ? i : -1;
    }
    void sample(int w,bool ready) {
        if (ready) {
            done[w]=true;
            stalls=0;
        } else if (++stalls>stall_limit)
            throw std::invalid_argument("copy stall limit exceeded");
    }
    void interrupt() {
        if (bounded() && pending() && ++resets>reset_limit)
            throw std::invalid_argument("copy reset limit exceeded");
    }

    int count=0;
    std::array<int,2> delay{}, accepted{};
    int held=-1;
    std::array<Reply,2> packet{};
    std::array<bool,2> done{};
    bool pending() const {
        if (arms_on_transfer(sharing) && count==1) return !done[0];
        return count==2 && (!done[0] || !done[1]);
    }

    void admit(int bound, const std::string& mask, const std::vector<int>& resets) const {
        if (mask.empty() || mask.size()>64 || mask.find('1')==std::string::npos ||
            mask.find_first_not_of("01")!=std::string::npos ||
            accepted[0]<0 || accepted[1]<=accepted[0] || accepted[1]>std::numeric_limits<int>::max()-65 ||
            bound<1 || bound>64 || delay[0]<1 || delay[1]<1 ||
            delay[0]>bound || delay[1]>bound)
            throw std::invalid_argument("invalid pair schedule");
        const int arm=accepted[1]+1;
        const int release[2]={std::max(arm,accepted[0]+delay[0]),accepted[1]+delay[1]};
        const int end[2]={accepted[0]+bound,accepted[1]+bound};
        auto awake=[&](int t) {
            return std::find(resets.begin(),resets.end(),t)==resets.end();
        };
        // Try the earliest released packet first, breaking ties by age.
        // If its hold would make the other miss, try the reverse order.
        const int first=release[1]<release[0] ? 1 : 0;
        for (int i : {first,1-first}) {
            int j=1-i;
            int t=release[i];
            while (t<=end[i] && !awake(t)) ++t;
            if (t>end[i]) continue;
            while (t<end[j] && (!awake(t) || mask[t%mask.size()]!='1')) ++t;
            t=std::max(t+1,release[j]);
            while (t<=end[j] && !awake(t)) ++t;
            if (t<=end[j]) return;
        }
        throw PairConflict();
    }

    // No calendar access. A has the earlier deadline. Let B go first
    // only when it can clear before A even becomes eligible.
    int step(int now,bool ready) {
        int w=held;
        if (w<0) {
            if (!done[0] && now>=accepted[0]+delay[0]) w=0;
            else if (!done[1] && now>=accepted[1]+delay[1] && (done[0] || ready)) w=1;
        }
        if (w>=0) {
            held=ready ? -1 : w;
            done[w]=ready;
        }
        return w;
    }
};

class ReplySlots {
    enum State { Free, Waiting, Buffered, Cancelled };
    struct Entry {
        State state = Free;
        std::uint32_t mask = 0;
    };
    int tags, lifetime, modulus;
    unsigned extensions;
    int codes(int tag,int slot) const {
        return modulus+int((extensions>>(2*tag+slot))&1u);
    }
    bool rotate;
    // Per-tag priority persists across cancellation, like the sequence counters.
    std::array<int,4> preferred{};
    // History is separate from occupancy. It survives collection and reset.
    std::array<int,8> next{};
    std::array<std::array<std::int64_t,8>,8> reuse{};
    bool available(int tag, int slot, int now) {
        const auto& e=at(tag,slot);
        int key=2*tag+slot;
        return e.state==Free && now>=reuse[key][next[key]];
    }
    std::array<Entry,8> table{};
    bool held = false, rejecting = false;
    Reply prior{};

    Entry& at(int tag, int slot) {
        if (tag<0 || tag>=tags || slot<0 || slot>=2)
            throw std::logic_error("invalid reply address");
        return table[2*tag+slot];
    }
public:
    explicit ReplySlots(int count=0, int bound=0, int bits=0, bool alternate=false,
                        unsigned extra=0)
        : tags(count), lifetime(bound), extensions(extra), rotate(alternate) {
        if (extra && (extra>15 || bits!=1 || count!=2 || !bound || alternate))
            throw std::invalid_argument("invalid sequence extension");
        if (rotate && !bound) throw std::invalid_argument("rotation requires a lifetime");
        if (bound<0 || bound>64 || bits<0 || bits>3 || (bits && !bound))
            throw std::invalid_argument("invalid duplicate window");
        modulus=1<<bits;
        if (count<0 || count>4) throw std::invalid_argument("invalid tag count");
    }
    bool draining(int tag) {
        return at(tag,0).state==Cancelled || at(tag,1).state==Cancelled;
    }
    bool has_free_slot(int tag) {
        return at(tag,0).state==Free || at(tag,1).state==Free;
    }
    bool can_issue(int tag, int now, bool share=false) {
        return (share || !draining(tag)) && (available(tag,0,now) || available(tag,1,now));
    }
    int sequence(int tag, int slot) {
        at(tag,slot);
        const int size=codes(tag,slot);
        return (next[2*tag+slot]+size-1)%size;
    }
    // Sharing relaxes only the tag-wide barrier. The selected slot must
    // still be free and outside its own sequence quarantine.
    int reserve(int tag, std::uint32_t mask, int now=0, bool share=false) {
        if (!mask || (!share && draining(tag))) throw std::logic_error("invalid reservation");
        for (int offset=0;offset<2;++offset) {
            const int slot=preferred[tag]^offset;
            auto& e=at(tag,slot);
            if (available(tag,slot,now)) {
                auto& seq=next[2*tag+slot];
                seq=(seq+1)%codes(tag,slot);
                e={Waiting,mask};
                if (rotate) preferred[tag]=1-slot;
                return slot;
            }
        }
        throw std::logic_error("no free reply slot");
    }
    void cancel() {
        for (auto& e : table) {
            if (e.state==Waiting) e.state=Cancelled;
            else if (e.state==Buffered) e={};
        }
        // Memory still owns a held packet. It must reoffer it after reset.
    }
    // Classify an intact copy on FIRST presentation, before any same-edge
    // reservation. Do not consult memory identity or extend the deadline.
    bool discard_duplicate(const Reply& r, bool ready, int now) {
        if (rejecting) {
            if (prior.tag!=r.tag || prior.slot!=r.slot ||
                prior.sequence!=r.sequence || prior.lanes!=r.lanes)
                throw std::logic_error("changed held duplicate");
        } else {
            if (held) return false; // Original offer is locked until service.
            at(r.tag,r.slot);
            if (r.sequence<0 || r.sequence>=codes(r.tag,r.slot))
                throw std::logic_error("invalid reply sequence");
            const auto deadline=reuse[2*r.tag+r.slot][r.sequence];
            if (!deadline || now>deadline) return false;
            if (!ready) prior=r;
        }
        rejecting=!ready;
        return true;
    }
    bool offer(const Reply& r, bool ready, int now=0) {
        if (held && (prior.tag!=r.tag || prior.slot!=r.slot ||
                     prior.sequence!=r.sequence || prior.lanes!=r.lanes))
            throw std::logic_error("changed held reply");
        auto& e=at(r.tag,r.slot);
        if (e.state==Free) throw std::logic_error("reply to free slot");
        if (e.state==Buffered) throw std::logic_error("duplicate buffered reply");
        if (sequence(r.tag,r.slot)!=r.sequence)
            throw std::logic_error("wrong reply sequence");
        std::uint32_t mask=0;
        int last=-1;
        for (auto [lane,value] : r.lanes) {
            if (lane<=last || lane>=32 || value < -128 || value>127)
                throw std::logic_error("invalid reply lane");
            mask |= std::uint32_t(1)<<lane;
            last=lane;
        }
        if (mask!=e.mask) throw std::logic_error("reply lane mask mismatch");
        bool obsolete=e.state==Cancelled;
        if (ready) {
            // At clock t+B the return phase precedes any new reservation.
            reuse[2*r.tag+r.slot][r.sequence]=std::int64_t(now)+lifetime;
            e.state=obsolete ? Free : Buffered;
        }
        else if (!held) prior=r;
        held=!ready;
        return obsolete;
    }
    void collect(int tag, int slot) {
        auto& e=at(tag,slot);
        if (e.state!=Buffered) throw std::logic_error("empty reply slot");
        e={};
    }
    int used() const {
        int n=0;
        for (const auto& e : table) n+=e.state!=Free;
        return n;
    }
};
} // namespace arrayscope
