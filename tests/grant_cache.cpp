#include "../src/grant_index.hpp"
#include <iostream>

using arrayscope::GrantCache;

static void require(bool ok) {
    if (!ok) throw std::logic_error("unexpected grant cache state");
}

int main() {
    GrantCache cache;
    GrantCache::Setup a,b,c;
    auto first=cache.acquire("1010",0,a);
    auto same=cache.acquire("1010",0,b);
    require(first==same && b.comparisons==8 && !b.copies && !b.construction && !b.rebuilt);
    auto next=cache.acquire("1001",0,c);
    require(c.comparisons==6 && c.copies==8 && c.rebuilt==1);
    auto skip=[](){};
    require(first->nth(0,2,skip)==2 && next->nth(0,2,skip)==3);
    require(first->repeats(2) && !next->repeats(2));
    for (int ch : {-1,0,3}) {
        GrantCache::Setup bad;
        try {
            cache.acquire(ch==0 ? "0000" : "10",ch,bad);
            return 1;
        } catch (const std::invalid_argument&) {}
    }
    GrantCache::Setup after;
    require(cache.acquire("1001",0,after)==next && !after.rebuilt);
    require(cache.acquire("1001",1,after)!=next && after.rebuilt==2);
    std::cout << "Snapshot, channel isolation and invalid replacement checks passed\n";
}
