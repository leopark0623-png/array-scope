// Direct pin tests. The controller cannot normally emit these combinations.
#include "advance_watch.hpp"
#include <sstream>
#include <stdexcept>
using namespace arrayscope;

int main() {
    Config cfg;
    cfg.check_advance = true;
    cfg.stalls = true;
    Problem p{1,3,1,{{1,2,3}},{{4},{5},{6}}};
    AdvanceWatch start(p,cfg);
    auto fault = [](const AdvanceWatch& w, int cycle, const char* field, int expected, int actual) {
        std::ostringstream out, want;
        w.report(out);
        want << R"(,"advance_watch":{"matched":)" << cycle
             << R"(,"first":{"cycle":)" << cycle << R"(,"field":")" << field
             << R"(","expected":)" << expected << R"(,"actual":)" << actual << "}}";
        if (out.str()!=want.str()) throw std::runtime_error(out.str());
    };
    auto w = start;
    w.tick(0,'A',1,3,true);
    fault(w,0,"offset",0,1);
    auto wrong = start;
    wrong.tick(0,'B',0,3,true);
    fault(wrong,0,"panel",'A','B');
    auto skipped = start;
    skipped.tick(1,'A',0,3,true);
    fault(skipped,0,"clock",0,1);
    auto short_read = start;
    short_read.tick(0,'A',0,2,true);
    fault(short_read,0,"bytes",3,2);
    auto refused = start;
    refused.tick(0,'A',0,3,false);
    fault(refused,0,"accepted",1,0);
    auto early = start;
    early.observe(true);
    early.tick(0,'A',0,3,true);
    fault(early,0,"action",0,2);
    start.tick(0,'A',0,3,true);
    start.tick(1,'B',0,3,true);
    auto absent = start;
    absent.tick(2,'-',0,0,false);
    absent.tick(3,'C',0,4,true);
    fault(absent,2,"action",2,0);
    auto twice = start;
    twice.observe(true);
    twice.observe(false);
    twice.tick(2,'-',0,0,false);
    fault(twice,2,"action",2,3);
    for (int t=2;t<=5;++t) {
        start.observe(t!=4);
        start.tick(t,'-',0,0,false);
    }
    fault(start,6,"complete",1,0);
    start.tick(6,'C',0,4,true);
    std::ostringstream out;
    start.report(out);
    if (out.str()!=R"(,"advance_watch":{"matched":7,"first":null})")
        throw std::runtime_error(out.str());
}
