// One or more selected accumulator updates arrive one physical clock late.
// The ordinary Mesh definition remains untouched outside this test build.
#include "deferred_mesh.hpp"
#include <iostream>
using namespace arrayscope;

static unsigned signature(const Mesh& mesh) {
    // Row-major wiring. The top bit also participates at every cell.
    constexpr unsigned label[] = {1,2,8,6, 4,3,9,7, 5,10,11,2, 12,1,4,8};
    unsigned value=0;
    for (int i=0; i<16; ++i)
        if (static_cast<unsigned>(mesh.cells()[i].sum)&1u)
            value ^= 16u | label[i];
    return value;
}

// Independent row-major mask implementation of the byte recorder.
// Bit i in a mask connects the low bit of row-major accumulator i.
static unsigned byte_signature(const Mesh& mesh) {
    constexpr unsigned masks[] = {0x2521, 0x08aa, 0x4190, 0x2281, 0x0c42, 0x840c, 0x5050, 0x9204};
    unsigned low=0, result=0;
    for (unsigned i=0; i<16; ++i)
        low |= (static_cast<unsigned>(mesh.cells()[i].sum)&1u) << i;
    for (unsigned bit=0; bit<8; ++bit)
        for (unsigned taps=low & masks[bit]; taps; taps &= taps-1)
            result ^= 1u << bit;
    return result;
}

int main(int argc, char** argv) try {
    const bool extended = argc==2 && std::string(argv[1])=="--byte";
    if (argc!=1 && !extended) throw std::invalid_argument("expected --byte");
    Matrix a(4,std::vector<int>(4)), b=a;
    int prior, cases;
    if (!(std::cin>>prior>>cases) || prior<0 || prior>1 || cases<1 || cases>4096)
        throw std::invalid_argument("bad header");
    for (int i=0; i<4; ++i) for (int j=0; j<4; ++j) {
        a[i][j]=(i+j)%2 ? -3 : 127;
        b[i][j]=(i+j)%2 ? 5 : -1;
    }
    if (prior) a[0][3]=-128;
    Problem p{4,4,4,a,b};
    Tile tile{};
    tile.h=tile.w=4;
    Mesh mesh(4);
    for (int run=0; run<cases; ++run) {
        std::string control;
        int target,mask;
        if (!(std::cin>>control>>target>>mask) || control.size()>256 ||
            control.find_first_not_of("01")!=std::string::npos ||
            std::count(control.begin(),control.end(),'1')!=10 || control.back()!='0' ||
            target<0 || target>=10 || mask<0 || mask>65535)
            throw std::invalid_argument("expected ten advances, a drain hold and a valid injection");
        for (int z=0; z<16; ++z) if ((mask>>z)&1) {
            int q=target-z/4-z%4;
            if (q<0 || q>=4) throw std::invalid_argument("inactive target");
        }
        mesh.clear();
        auto emit=[&] {
            std::cout << signature(mesh);
            if (extended) std::cout << ' ' << byte_signature(mesh);
            for (const auto& pe : mesh.cells())
                std::cout << ' ' << pe.east.q << ' ' << pe.east.value
                          << ' ' << pe.south.q << ' ' << pe.south.value << ' ' << pe.sum;
            std::cout << '\n';
        };
        emit();
        int step=0;
        for (char go : control) {
            mesh.begin_clock(go=='1' && step==target ? unsigned(mask) : 0u);
            if (go=='1') mesh.tick(p,tile,step++,Panels{});
            emit();
        }
        Matrix result(4,std::vector<int>(4));
        mesh.retire(tile,result,4);
        for (const auto& row : result) for (int v : row) std::cout << v << ' ';
        std::cout << '\n';
    }
    std::cin >> std::ws;
    if (!std::cin.eof()) throw std::invalid_argument("extra input");
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
