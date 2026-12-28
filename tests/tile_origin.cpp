// Run every injection through the entire job. Emit only changes after the
// reference pass, but compare all links, counts and sums on every edge.
#include "byte_signature.hpp"
#include <array>
#include <iostream>
#include <map>
using namespace arrayscope;

struct Attempt {
    Tile tile;
    std::string control;
    bool abort;
    unsigned tag;
};
using State = std::array<int, 2+16*6>;

static State sample(const Mesh& mesh, unsigned tag) {
    State s{};
    s[0] = int(byte_signature(mesh));
    s[1] = s[0] ^ int(tag);
    int i = 2;
    for (const auto& pe : mesh.cells()) {
        s[i++] = pe.east.q;
        s[i++] = pe.east.value;
        s[i++] = pe.south.q;
        s[i++] = pe.south.value;
        s[i++] = pe.count;
        s[i++] = pe.sum;
    }
    return s;
}

static void emit(int clock, unsigned mask, const State& s) {
    std::cout << clock << ' ' << mask;
    for (int x : s) std::cout << ' ' << x;
    std::cout << '\n';
}

int main() try {
    Problem p{14,4,11,Matrix(14,std::vector<int>(4)),Matrix(4,std::vector<int>(11))};
    for (int i=0; i<p.m; ++i)
        for (int k=0; k<p.k; ++k) p.a[i][k] = 2*(4*i+k)-55;
    for (int k=0; k<p.k; ++k)
        for (int j=0; j<p.n; ++j) p.b[k][j] = 43-2*(11*k+j);

    std::vector<Attempt> frames;
    std::map<std::pair<int,int>,unsigned> ranks;
    constexpr std::array<unsigned,8> codes{0,7,25,30,42,45,51,52};
    auto add = [&](Tile tile, bool abort) {
        int remaining = tile.h+tile.w+p.k-2;
        std::string control = abort ? "11110111100001" : "11110111111000";
        for (char& go : control) if (go=='1') {
            if (remaining) --remaining;
            else go='0';
        }
        auto rank = ranks[{tile.h,tile.w}]++;
        frames.push_back({tile,control,abort,codes.at(rank)});
    };
    for (const Tile& tile : schedule(p,Config{}).tiles) {
        if ((tile.i==0 && tile.j==0) || (tile.i==8 && tile.j==4)) add(tile,true);
        add(tile,false);
    }

    std::vector<State> reference;
    std::vector<std::pair<int,unsigned>> faults;
    Matrix result;
    auto replay = [&](int target, unsigned mask) {
        Mesh mesh(4);
        Matrix out(p.m,std::vector<int>(p.n));
        int clock=0;
        auto observe = [&](unsigned tag) {
            auto s=sample(mesh,tag);
            if (target<0) {
                emit(clock,0,s);
                reference.push_back(s);
            } else if (clock==target) {
                emit(clock,mask,s);
            } else if (s!=reference.at(clock)) {
                throw std::logic_error("injection at "+std::to_string(target)+
                    " leaked to clock "+std::to_string(clock)+
                    ", expected byte "+std::to_string(reference.at(clock)[1])+
                    ", got "+std::to_string(s[1]));
            }
            ++clock;
        };
        for (const auto& frame : frames) {
            mesh.clear();
            observe(frame.tag);
            int step=0;
            for (char go : frame.control) {
                mesh.begin_clock(clock==target ? mask : 0u);
                if (go=='1') {
                    mesh.tick(p,frame.tile,step++,Panels{});
                    if (target<0) {
                        unsigned live=0;
                        for (unsigned z=0; z<16; ++z) if (mesh.cells()[z].east.q>=0) {
                            faults.emplace_back(clock,1u<<z);
                            for (unsigned bit=1; bit<=live; bit<<=1)
                                if (bit&live) faults.emplace_back(clock,bit|(1u<<z));
                            live |= 1u<<z;
                        }
                    }
                }
                observe(0);
            }
            if (!frame.abort) mesh.retire(frame.tile,out,p.k);
        }
        if (target<0) result=out;
        else if (out!=result) throw std::logic_error("wrong retired matrix");
    };
    replay(-1,0);
    for (auto [clock,mask] : faults) replay(clock,mask);
    std::cout << "matrix";
    for (const auto& row : result) for (int x : row) std::cout << ' ' << x;
    std::cout << '\n';
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
