#pragma once
#include <cstdint>
#include <stdexcept>
#include <vector>

namespace arrayscope {

// Load-time configuration. The caller supplies the family index before issue.
// A disabled entry must be canonical, including entries not selected today.
struct Deployment {
    std::uint32_t word;
    bool enabled;

    static Deployment decode(const std::vector<unsigned char>& bytes,int family) {
        if (bytes.size()<4 || bytes[0]!='I' || bytes[1]!='W' || bytes[2]!=1 ||
            bytes.size()!=4u+4u*bytes[3] || family<0 || family>=bytes[3])
            throw std::invalid_argument("bad deployment header or family");
        Deployment selected{0,false};
        for (int i=0;i<bytes[3];++i) {
            std::uint32_t bits=0;
            for (int j=0;j<4;++j) bits=(bits<<8)|bytes[4+4*i+j];
            if (bits && (bits>>30)!=2)
                throw std::invalid_argument("noncanonical deployment entry");
            if (i==family) selected={bits&0x3fffffffU,bits!=0};
        }
        return selected;
    }
};
}
