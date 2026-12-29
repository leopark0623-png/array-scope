#pragma once
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace arrayscope {

// Full binary tree in preorder. Split fields use opcode and left size.
// Dense words reuse the same codes for terminal or branch information.
// Pack MSB first. Only the trailing byte can contain padding.
class LaunchRom {
    std::vector<std::uint8_t> bytes;
    bool dense;
    int rows = 0, width = 0, pc = 0;

    unsigned word(int address) const {
        unsigned value = 0;
        for (int bit=address*width; bit<(address+1)*width; ++bit)
            value = (value<<1) | ((bytes.at(bit/8)>>(7-bit%8))&1u);
        return value;
    }

    // Positive values branch by left subtree size. Negative values
    // represent row, column or rejection. Zero is never canonical.
    int decode(int address) const {
        const int value=int(word(address));
        if (dense) return value<3 ? -1-value : value-2;
        const int opcode=value>>(width-2);
        const int size=value & ((1<<(width-2))-1);
        if (opcode && size) throw std::invalid_argument("nonzero ROM terminal payload");
        return opcode ? -opcode : size;
    }

    void validate(int start, int leaves) const {
        const int left=decode(start);
        if (leaves==1) {
            if (left>=0) throw std::invalid_argument("invalid ROM terminal");
            return;
        }
        if (left<=0 || left>=leaves)
            throw std::invalid_argument("invalid ROM branch");
        validate(start+1,left);
        validate(start+2*left,leaves-left);
    }
public:
    LaunchRom(const std::string& bits, bool compact) : dense(compact) {
        // Bit length uniquely identifies a layout for 1..64 leaves.
        for (int leaves=1; leaves<=64; ++leaves) {
            int w=2;
            while ((1<<w) < (dense ? leaves+2 : 4*leaves)) ++w;
            if (bits.size()==std::size_t((2*leaves-1)*w)) {
                width=w;
                rows=2*leaves-1;
                break;
            }
        }
        if (!rows || bits.find_first_not_of("01")!=std::string::npos)
            throw std::invalid_argument("invalid launch ROM image");
        bytes.assign((bits.size()+7)/8,0);
        for (std::size_t i=0; i<bits.size(); ++i)
            if (bits[i]=='1') bytes[i/8] |= std::uint8_t(1u<<(7-i%8));
        validate(0,(rows+1)/2);
    }

    char action() const {
        switch (decode(pc)) {
        case -1: return 'R';
        case -2: return 'C';
        case -3: throw std::invalid_argument("launch ROM rejected observed history");
        default: return 0;
        }
    }

    void observe(char bit) {
        const int left=decode(pc);
        if (left<=0 || (bit!='0' && bit!='1'))
            throw std::invalid_argument("unexpected launch ROM observation");
        pc += bit=='0' ? 1 : 2*left;
    }
};

}
