#pragma once
#include <array>
#include <cstdint>
#include <stdexcept>
#include <utility>
#include <vector>

namespace arrayscope {

// This is the complete data visible on a valid return. Lane positions are
// ascending. The memory scheduler's issue time never crosses this boundary.
struct Reply {
    int tag, slot;
    std::vector<std::pair<int,int>> lanes;
};

class ReplySlots {
    enum State { Free, Waiting, Buffered, Cancelled };
    struct Entry {
        State state = Free;
        std::uint32_t mask = 0;
    };
    int tags;
    std::array<Entry,8> table{};
    bool held = false;
    Reply prior{};

    Entry& at(int tag, int slot) {
        if (tag<0 || tag>=tags || slot<0 || slot>=2)
            throw std::logic_error("invalid reply address");
        return table[2*tag+slot];
    }
public:
    explicit ReplySlots(int count=0) : tags(count) {
        if (count<0 || count>4) throw std::invalid_argument("invalid tag count");
    }
    bool draining(int tag) {
        return at(tag,0).state==Cancelled || at(tag,1).state==Cancelled;
    }
    int reserve(int tag, std::uint32_t mask) {
        if (!mask || draining(tag)) throw std::logic_error("invalid reservation");
        for (int slot=0;slot<2;++slot) {
            auto& e=at(tag,slot);
            if (e.state==Free) {
                e={Waiting,mask};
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
    bool offer(const Reply& r, bool ready) {
        if (held && (prior.tag!=r.tag || prior.slot!=r.slot || prior.lanes!=r.lanes))
            throw std::logic_error("changed held reply");
        auto& e=at(r.tag,r.slot);
        if (e.state==Free) throw std::logic_error("reply to free slot");
        if (e.state==Buffered) throw std::logic_error("duplicate buffered reply");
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
        if (ready) e.state=obsolete ? Free : Buffered;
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
