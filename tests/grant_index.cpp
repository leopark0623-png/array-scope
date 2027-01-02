// Exhaustive small masks and long masks with gaps at the wrap.
#include "../src/grant_index.hpp"
#include <iostream>
#include <string>

using arrayscope::GrantIndex;

static void check(bool condition) {
    if (!condition) throw std::logic_error("grant index discrepancy");
}

static int exercise(GrantIndex& table,const std::string& bits) {
    table.build(bits);
    const int width=int(bits.size());
    int queries=0;
    for (int shift=0;shift<=2*width;++shift) {
        const int n=shift%width;
        check(table.repeats(shift)==(bits==bits.substr(n)+bits.substr(0,n)));
    }
    for (int phase=0;phase<width;++phase) {
        const int origin=3*width+phase;
        int clock=origin;
        for (int n=1;n<=80;++n) {
            while (bits[clock%width]=='0') ++clock;
            int probes=0;
            check(table.nth(origin,n,[&](){ ++probes; })==clock);
            check(probes==2);
            ++clock;
            ++queries;
        }
    }
    return queries;
}

int main() {
    GrantIndex table;
    int queries=0;
    for (int width=1;width<=10;++width) {
        for (int mask=1;mask<(1<<width);++mask) {
            std::string bits(width,'0');
            for (int i=0;i<width;++i) if (mask&(1<<i)) bits[i]='1';
            queries+=exercise(table,bits);
        }
    }
    for (int i=0;i<64;++i) {
        std::string bits(64,'0');
        bits[i]='1';
        queries+=exercise(table,bits);
    }
    queries+=exercise(table,std::string(64,'1'));
    for (auto mask : {"","000","01x1"}) {
        try { table.build(mask); return 1; }
        catch (const std::invalid_argument&) {}
    }
    try { table.build(std::string(65,'1')); return 1; }
    catch (const std::invalid_argument&) {}
    std::cout << queries << " rank/select queries matched a walking reference\n";
}
