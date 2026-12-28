// Feed a single reference word with separately controlled accepted and visible bytes.
#include "store_reference.hpp"
#include <iostream>

int main() {
    using namespace arrayscope;
    const Problem job{1,1,1,{{0}},{{0}}};
    Config cfg;
    cfg.check_store = 2;
    int visible;
    std::vector<int> input(4);
    while (std::cin >> cfg.snapshot_extra >> visible >> input[0] >> input[1] >> input[2] >> input[3]) {
        StoreReference checker;
        checker.begin();
        checker.accept(job,cfg,0,0,0,0,input);
        checker.inspect_snapshot(job,cfg,0,0,{{visible}});
        std::cout << "{\"test\":true";
        checker.snapshots(std::cout,cfg.snapshot_extra);
        std::cout << "}\n";
    }
    return std::cin.eof() ? 0 : 1;
}
