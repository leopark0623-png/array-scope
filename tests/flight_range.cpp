#include "../src/flight_range.hpp"
#include <iostream>
#include <map>
#include <set>
#include <tuple>

using arrayscope::FlightRange;
using Prefix = std::tuple<int,int,int>; // winner, first visible edge, second edge if seen
using Ages = std::map<Prefix,std::set<int>>;

static void check(FlightRange::Bounds b, const std::set<int>& possible) {
    std::set<int> actual;
    for (int i=b.low; i<=b.high; ++i) actual.insert(i);
    if (actual!=possible) throw std::logic_error("prefix admits different delays");
}

// Two requests issue at 0 and 1. Enumerate every allowed service pair.
// Identical visible prefixes must have identical sets of possible ages.
static int sweep(int period) {
    Ages ages;
    for (int a=1; a<=64; ++a) for (int b=1; b<=64; ++b) {
        const int winner = a<=1+b ? 0 : 1;
        const int first = std::min(a,1+b);
        int transfer = first;
        while (transfer%period) ++transfer;
        const int second = std::max(transfer+1,std::max(a,1+b));
        ages[{winner,first,0}].insert(winner ? b : a);
        ages[{winner,first,second}].insert(winner ? a : b);
    }
    for (const auto& entry : ages) {
        auto [winner,first,second] = entry.first;
        if (!second) continue;
        FlightRange rx;
        rx.issue(0,0,0);
        bool taken=false;
        for (int t=1; ; ++t) {
            if (t==second) {
                for (int u=t; ; ++u) {
                    check(rx.offer(0,1-winner,u,u%period==0),entry.second);
                    if (u%period==0) break;
                }
                break;
            }
            if (t<first || taken) rx.idle(t);
            else {
                taken = t%period==0;
                check(rx.offer(0,winner,t,taken),ages.at({winner,first,0}));
            }
            if (t==1) rx.issue(0,1,t);
        }
    }
    return int(ages.size());
}

int main() {
    int prefixes=0;
    for (int period : {1,2,5,17,64}) prefixes+=sweep(period);

    // A held response from a cancelled tag hides two live reads.
    // The younger winner must beat the older rival's latest due edge.
    FlightRange rx;
    rx.issue(0,0,0);
    rx.offer(0,0,1,false);
    for (int t=2; t<=67; ++t) {
        if (t==2) continue; // reset
        rx.offer(0,0,t,t==67);
        if (t==3 || t==4) rx.issue(1,t-3,t);
    }
    const auto young=rx.offer(1,1,68,true);
    const auto old=rx.offer(1,0,69,true);
    if (young.low!=1 || young.high!=62 || old.low!=3 || old.high!=64)
        throw std::logic_error("rival cap");
    std::cout << "Checked 20480 flight pairs grouped into " << prefixes << " prefixes\n";
}
