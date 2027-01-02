#pragma once
#include <array>
#include <stdexcept>
#include <string>

namespace arrayscope {

// One validated, immutable, nonempty service mask per channel, width 1..64.
// Keep an unfinished prefix private until the last position is counted.
class GrantPrefix {
    int seen=0, ones=0, first=-1;
    bool ready=false;
    friend class TailGate;

    void check_width(const std::string& bits) const {
        if (bits.empty() || bits.size()>64 || int(bits.size())<seen)
            throw std::invalid_argument("grant stage width");
    }

    void append(char bit) {
        if (bit=='1') {
            if (!ones) first=seen;
            ++ones;
        }
        ++seen;
    }
public:
    int prime(const std::string& bits,int budget) {
        check_width(bits);
        if (budget<0 || seen) throw std::invalid_argument("grant prefix");
        while (seen<budget && seen<int(bits.size())) append(bits[seen]);
        return seen;
    }

    template<class Probe>
    int complete(const std::string& bits,Probe probe) {
        check_width(bits);
        while (seen<int(bits.size())) {
            probe();
            append(bits[seen]);
        }
        if (!ones) throw std::invalid_argument("no grants");
        return ones;
    }

    bool built() const { return ready; }

protected:
    // Walk backwards from the first grant in the following rotation.
    // A failed construction never exposes a partially written table.
    template<class Probe>
    void populate(const std::string& bits,unsigned char* distance,Probe probe) {
        if (seen!=int(bits.size()) || first<0) throw std::logic_error("unfinished grant count");
        if (ready) return;
        int next=seen+first;
        for (int i=seen-1;i>=0;--i) {
            probe();
            if (bits[i]=='1') next=i;
            probe();
            distance[i]=static_cast<unsigned char>(next-i);
        }
        ready=true;
    }

    int query(int start,const unsigned char* distance) const {
        if (!ready || start<0) throw std::logic_error("invalid successor query");
        return start+distance[start%seen];
    }
};

// Standalone single-channel interface. The gate uses external slices.
class GrantStage : public GrantPrefix {
    std::array<unsigned char,64> distance{};
public:
    template<class Probe>
    void build(const std::string& bits,Probe probe) {
        populate(bits,distance.data(),probe);
    }
    int next_grant(int start) const { return query(start,distance.data()); }
};
}
