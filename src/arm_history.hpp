#pragma once
#include <array>
#include <stdexcept>

namespace arrayscope {

// A pair starts at local clock zero. Each resident context stores its
// last observed arm time and optionally whether the last two agreed.
class ArmHistory {
public:
    struct Lookup {
        int hint=-1, probes=0, victim=-1;
    };
    ArmHistory(int slots,int policy) : capacity(slots), lru(policy!=0), confirm(policy==2) {
        if (slots<1 || slots>4 || policy<0 || policy>2)
            throw std::invalid_argument("history configuration");
    }

    Lookup predict(int tag) {
        if (pending>=0) throw std::logic_error("unresolved history prediction");
        if (tag<0 || tag>255) throw std::invalid_argument("history tag");
        pending=tag;
        position=0;
        while (position<count && entries[position].tag!=tag) ++position;
        if (position<count) {
            const auto& entry=entries[position];
            return {confirm && !entry.stable ? -1 : entry.arm,position+1,-1};
        }
        // A partial miss probes the first invalid slot, too.
        if (count<capacity) return {-1,count+1,-1};
        return {-1,count,entries[count-1].tag};
    }

    void observe(int arm) {
        if (pending<0 || arm<0 || arm>1000000)
            throw std::logic_error("invalid history update");
        const bool hit=position<count;
        const bool stable=confirm && hit && entries[position].arm==arm;
        if (!hit && count<capacity) ++count;
        if (!hit || lru) {
            for (int i=position<capacity ? position : capacity-1;i>0;--i)
                entries[i]=entries[i-1];
            position=0;
        }
        entries[position]={pending,arm,stable};
        pending=-1;
    }

private:
    struct Entry { int tag,arm; bool stable; };
    std::array<Entry,4> entries{};
    int capacity, count=0, pending=-1, position=0;
    bool lru,confirm;
};
}
