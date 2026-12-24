// Check the representation through both raw codes and actual INT8 histories.
#include "../src/model.hpp"
#include <iostream>
#include <type_traits>
using namespace arrayscope;

static void check(bool ok) {
    if (!ok) throw std::logic_error("residue invariant failed");
}

static void verify(Residue22 word, int expected) {
    const int raw = expected < 0 ? expected + 4194304 : expected;
    check(word.raw() == static_cast<unsigned>(raw));
    check(static_cast<int>(word) == expected);
}

int main() {
    static_assert(std::is_same_v<decltype(PE{}.sum),Residue22>);
    for (int x=-128; x<=127; ++x)
        for (int y=-128; y<=127; ++y) {
            Residue22 word;
            for (int k=1; k<=128; ++k) {
                word += x*y;
                verify(word,k*x*y);
            }
        }
    // Decoder test over the inclusive interval. This includes unreachable holes.
    for (int i=-2080768; i<=2097152; ++i) {
        Residue22 word;
        word += i;
        verify(word,i);
    }

    // At a common depth, construct a contiguous block of distinct answers.
    // Keep A fixed. Choose 127 signed bytes of B with sum -q, then append y.
    int last = 0, distinct = 0;
    for (int q=-127*127; q<=127*128; ++q) {
        int remaining = -q;
        Residue22 prefix;
        for (int j=0; j<127; ++j) {
            const int b = std::clamp(remaining,-128,127);
            prefix += -128*b;
            remaining -= b;
        }
        check(remaining == 0);
        for (int y=-128; y<=127; ++y) {
            Residue22 word = prefix;
            word += 1*y;
            const int sum = 128*q+y;
            verify(word,sum);
            if (distinct == 0 || sum > last) {
                check(!distinct || sum == last+1);
                last = sum;
                ++distinct;
            }
        }
    }
    check(distinct == 4145536 && distinct > (1<<21));

    // At K=129, all maximum products collide with 128 minimum products and a zero.
    Residue22 high,low;
    for (int i=0; i<128; ++i) {
        high += 16384;
        low += -16256;
    }
    verify(high,2097152);
    verify(low,-2080768);
    high += 16384;
    low += 0;
    check(high.raw()==low.raw());
    Mesh mesh(1);
    Tile t{};
    t.h=t.w=1;
    Problem p{1,129,1,Matrix(1,std::vector<int>(129,-128)),Matrix(129,{-128})};
    for (int i=0; i<128; ++i) mesh.tick(p,t,i,Panels{});
    bool rejected=false;
    try { mesh.tick(p,t,128,Panels{}); }
    catch (const std::logic_error& e) {
        rejected = std::string(e.what())=="22-bit accumulator depth exceeded";
    }
    check(rejected);
    mesh.clear();
    verify(mesh.cells()[0].sum,0);
    std::cout << "8388608 repeated-product prefixes, 4177921 decoder inputs, "
              << distinct << " distinct constructed sums, depth guard OK\n";
}
