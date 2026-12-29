#pragma once
#include <algorithm>
#include <cstdint>
#include <stdexcept>
#include <string>

namespace arrayscope {

// Addresses 0..2 are implicit R, C and reject. Remaining addresses
// are pairs of backward references, with the root stored last.
class LaunchDag {
    std::uint64_t image = 0;
    int root = 0, pc = 0, width = 0;

    int child(int node, int bit) const {
        const int shift = (2*(root-node)+1-bit)*width;
        return int((image >> shift) & ((1u<<width)-1));
    }
public:
    explicit LaunchDag(const std::string& bits) {
        if (bits.empty() || bits.size()>56 || bits.find_first_not_of("01")!=std::string::npos)
            throw std::invalid_argument("invalid DAG bits");
        for (char bit : bits) image = (image<<1) | (bit=='1');
        if (bits.size()==2 && image<3) {
            root = pc = int(image);
            return;
        }
        for (int n=1; n<=7; ++n) {
            int w=2;
            while ((1<<w)<=n+2) ++w;
            if (bits.size()==std::size_t(2*n*w)) {
                root = pc = n+2;
                width = w;
                break;
            }
        }
        if (!width) throw std::invalid_argument("invalid DAG length");
        int depth[10]{};
        bool used[10]{};
        for (int i=3; i<=root; ++i) {
            for (int bit : {0,1}) {
                const int target = child(i,bit);
                if (target>=i) throw std::invalid_argument("DAG requires backward edges");
                used[target]=true;
                depth[i]=std::max(depth[i],1+depth[target]);
            }
            if (depth[i]>3) throw std::invalid_argument("DAG exceeds three samples");
        }
        // A disconnected component would have a highest unused node.
        for (int i=3; i<root; ++i)
            if (!used[i]) throw std::invalid_argument("unused DAG node");
    }

    char action() const {
        if (pc==2) throw std::invalid_argument("DAG rejected observed history");
        return pc==0 ? 'R' : pc==1 ? 'C' : 0;
    }

    void observe(char bit) {
        if (pc<3 || (bit!='0' && bit!='1'))
            throw std::invalid_argument("unexpected DAG observation");
        pc = child(pc,bit-'0');  // Even equal targets consume a clock.
    }
};

}
