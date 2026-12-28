#pragma once
#include "deferred_mesh.hpp"

// Independent row-major mask implementation of the byte recorder.
// Bit i in a mask connects the low bit of row-major accumulator i.
static unsigned byte_signature(const arrayscope::Mesh& mesh) {
    constexpr unsigned masks[] = {0x2521, 0x08aa, 0x4190, 0x2281, 0x0c42, 0x840c, 0x5050, 0x9204};
    unsigned low=0, result=0;
    for (unsigned i=0; i<16; ++i)
        low |= (static_cast<unsigned>(mesh.cells()[i].sum)&1u) << i;
    for (unsigned bit=0; bit<8; ++bit)
        for (unsigned taps=low & masks[bit]; taps; taps &= taps-1)
            result ^= 1u << bit;
    return result;
}
