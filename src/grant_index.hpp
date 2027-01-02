#pragma once
#include <array>
#include <stdexcept>
#include <string>

namespace arrayscope {

// Rank before each phase and select by zero-based grant ordinal.
// Rebuild once per descriptor, outside the terminal decision window.
class GrantIndex {
    std::array<unsigned char,64> rank{}, select{};
    int width=0, grants=0, period=0;
public:
    void build(const std::string& bits) {
        if (bits.empty() || bits.size()>64 || bits.find_first_not_of("01")!=std::string::npos ||
            bits.find('1')==std::string::npos)
            throw std::invalid_argument("invalid grant index");
        width=int(bits.size());
        grants=0;
        for (int i=0;i<width;++i) {
            rank[i]=static_cast<unsigned char>(grants);
            if (bits[i]=='1') select[grants++]=static_cast<unsigned char>(i);
        }
        for (period=1;period<width;++period) {
            if (width%period) continue;
            int i=period;
            while (i<width && bits[i]==bits[i%period]) ++i;
            if (i==width) break;
        }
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
}
