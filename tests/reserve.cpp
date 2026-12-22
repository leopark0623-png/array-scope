#include "../src/wire.hpp"
#include <iostream>
#include <stdexcept>

// Enumerate actual reset placements. Edge zero is already awake when
// the arbiter chooses the original. A held grant survives interruptions.
int main() {
    int decisions=0, placements=0;
    for (int width=1;width<=6;++width) {
        for (int bits=1;bits<(1<<width);++bits) {
            std::string mask;
            for (int j=0;j<width;++j) mask+=(bits>>j)&1 ? '1':'0';
            for (int d=1;d<=8;++d) for (int r=1;r<=5;++r) {
                int first_failure=d+1;
                for (int cuts=0;cuts<(1<<d);++cuts) {
                    int left=r, spent=0;
                    bool offered=false;
                    for (int t=0;t<=d;++t) {
                        if (t && (cuts>>(t-1)&1)) { ++spent; continue; }
                        if (!left) { offered=true; break; }
                        if (mask[t%width]=='1') --left;
                    }
                    if (!offered && spent<first_failure) first_failure=spent;
                    ++placements;
                }
                for (int budget=0;budget<=d;++budget) {
                    if (arrayscope::spare_turn(mask,0,d,r,budget)!=(budget<first_failure))
                        throw std::logic_error("wrong reservation for "+mask+
                            " D="+std::to_string(d)+" R="+std::to_string(r)+
                            " budget="+std::to_string(budget));
                    ++decisions;
                }
            }
        }
    }
    std::cout << decisions << " decisions checked against " << placements
              << " reset placements\n";
}
