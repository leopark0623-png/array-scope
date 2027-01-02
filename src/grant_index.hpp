#pragma once
#include <array>
#include <memory>
#include <stdexcept>
#include <string>

namespace arrayscope {

// Rank before each phase and select by zero-based grant ordinal.
// Charge each logical mask read and table write before issuing it.
class GrantIndex {
    std::array<unsigned char,64> rank{}, select{};
    int width=0, grants=0, period=0;
    friend class TailGate;
    // The gate has already validated the descriptor. Construction may
    // throw on any charge, so it must target an unpublished table.
    template<class Charge>
    void populate(const std::string& bits,Charge charge) {
        width=int(bits.size());
        grants=0;
        for (int i=0;i<width;++i) {
            charge();
            rank[i]=static_cast<unsigned char>(grants);
            charge();
            if (bits[i]=='1') {
                charge();
                select[grants++]=static_cast<unsigned char>(i);
            }
        }
        for (period=1;period<width;++period) {
            if (width%period) continue;
            int i=period;
            while (i<width) {
                charge();
                const char bit=bits[i];
                charge();
                if (bit!=bits[i%period]) break;
                ++i;
            }
            if (i==width) break;
        }
    }
public:
    int build(const std::string& bits) {
        if (bits.empty() || bits.size()>64 || bits.find_first_not_of("01")!=std::string::npos ||
            bits.find('1')==std::string::npos)
            throw std::invalid_argument("invalid grant index");
        int work=0;
        populate(bits,[&](){ ++work; });
        return work;
    }

    template<class Charge>
    int nth(int start,int count,Charge charge) const {
        if (!width || start<0 || count<1) throw std::logic_error("invalid grant query");
        charge();
        const int ordinal=rank[start%width]+count-1;
        charge();
        return (start/width+ordinal/grants)*width+select[ordinal%grants];
    }

    bool repeats(int shift) const {
        if (!width) throw std::logic_error("missing grant index");
        return shift%period==0;
    }
};

// Each channel retains one exact key. The calling gate owns a snapshot
// even if a later descriptor replaces that channel before the gate runs.
class GrantCache {
    struct Entry {
        std::string key;
        std::shared_ptr<const GrantIndex> table;
    };
    std::array<Entry,3> entries;
public:
    struct Setup {
        int comparisons=0, copies=0, construction=0, rebuilt=0;
    };

    static std::shared_ptr<const GrantIndex> fresh(const std::string& bits,int channel,Setup& s) {
        if (channel<0 || channel>=3) throw std::invalid_argument("grant channel");
        auto table=std::make_shared<GrantIndex>();
        s.construction+=table->build(bits);
        s.rebuilt|=1<<channel;
        return table;
    }

    std::shared_ptr<const GrantIndex> acquire(const std::string& bits,int channel,Setup& s) {
        if (channel<0 || channel>=3) throw std::invalid_argument("grant channel");
        auto& entry=entries[channel];
        if (entry.table && bits.size()==entry.key.size()) {
            std::size_t i=0;
            while (i<bits.size()) {
                s.comparisons+=2;
                if (bits[i]!=entry.key[i]) break;
                ++i;
            }
            if (i==bits.size()) return entry.table;
        }
        auto table=fresh(bits,channel,s);
        entry={bits,table};
        s.copies+=2*int(bits.size());
        return table;
    }
};
}
