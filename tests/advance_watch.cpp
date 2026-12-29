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

    // A 1x2 result. Visit one reuses A immediately after C fires.
    Config multi;
    multi.check_advance = 2;
    multi.size = 1;
    Problem job{1,1,2,{{1}},{{3,4}}};
    AdvanceWatch boundary(job,multi);
    boundary.tick(0,'A',0,1,true,0);
    boundary.tick(1,'B',0,1,true,0);
    boundary.observe(true,0);
    boundary.tick(2,'-',0,0,false);
    boundary.tick(3,'C',0,4,true,0);
    auto missing = boundary;
    missing.observe(true,1);
    missing.tick(4,'-',0,0,false);
    fault(missing,4,"action",0,2);
    auto stale = boundary;
    stale.tick(4,'B',0,1,true,0);
    fault(stale,4,"target",1,0);
    auto moved = boundary;
    moved.tick(4,'B',1,1,true,1);
    fault(moved,4,"offset",0,1);
    auto prefetch = boundary;
    prefetch.tick(4,'B',0,1,true,1,true);
    fault(prefetch,4,"early",0,1);
    boundary.tick(4,'B',0,1,true,1);
    auto bad_id = boundary;
    bad_id.observe(true,0);
    bad_id.tick(5,'-',0,0,false);
    fault(bad_id,5,"tile",1,0);
    boundary.observe(true,1);
    boundary.tick(5,'-',0,0,false);
    boundary.tick(6,'C',0,4,true,1);
    boundary.tick(7,'-',0,0,false);
    fault(boundary,7,"extra_clock",0,1);

    // Read at the last advance is blocked. The next clock must still
    // present the same target and byte even though the mesh has stopped.
    Config staged;
    staged.size = staged.bandwidth = staged.stage = 1;
    staged.read_ready = "1100";
    staged.check_advance = 3;
    AdvanceWatch held(job,staged);
    held.tick(0,'A',0,1,true,0);
    held.tick(1,'B',0,1,true,0);
    held.observe(true,0);
    held.tick(2,'B',0,1,false,1,true);
    auto withdrawn = held;
    withdrawn.tick(3,'C',0,1,true,0);
    fault(withdrawn,3,"panel",'B','C');
    auto retagged = held;
    retagged.tick(3,'B',0,1,false,0,true);
    fault(retagged,3,"target",1,0);
    auto wrong_offset = held;
    wrong_offset.tick(3,'B',1,1,false,1,true);
    fault(wrong_offset,3,"offset",0,1);
    auto doubled = held;
    doubled.tick(3,'B',0,2,false,1,true);
    fault(doubled,3,"bytes",1,2);
    auto premature = held;
    premature.tick(3,'B',0,1,true,1,true);
    fault(premature,3,"accepted",0,1);
    held.tick(3,'B',0,1,false,1,true);
    held.tick(4,'B',0,1,true,1,true);
    for (int i=0;i<4;++i) held.tick(5+i,'C',i,1,true,0);
    held.tick(9,'B',0,1,true,1);
    fault(held,9,"action",2,0);

    Config banks;
    banks.check_advance = 4;
    banks.banks = banks.size = banks.bandwidth = banks.copy_width = 2;
    banks.order = "snake";
    banks.response = "elastic";
    banks.response_ready = "01";
    Problem dot{1,2,1,{{1,1}},{{2},{3}}};
    AdvanceWatch local(dot,banks);
    local.tick(0,'A',0,2,true,0);
    local.tick(1,'B',0,2,true,0);
    local.observe(false);
    local.tick(2,'-',0,0,false,-1,false,{5,0,-1,false});
    local.observe(true);
    auto lost = local;
    lost.tick(3,'-',0,0,false,-1,false,{0,5,2,true});
    fault(lost,3,"grant",5,0);
    local.tick(3,'-',0,0,false,-1,false,{5,5,2,true});
    local.observe(false);
    auto missing_lane = local;
    missing_lane.tick(4,'-',0,0,false,-1,false,{0,1,3,false});
    fault(missing_lane,4,"reply",5,1);
    auto stale_reply = local;
    stale_reply.tick(4,'-',0,0,false,-1,false,{0,5,2,false});
    fault(stale_reply,4,"source",3,2);
    auto rushed = local;
    rushed.tick(4,'-',0,0,false,-1,false,{0,5,3,true});
    fault(rushed,4,"ready",0,1);
    local.tick(4,'-',0,0,false,-1,false,{0,5,3,false});
    local.observe(false);
    local.tick(5,'-',0,0,false,-1,false,{0,5,3,true});
    fault(local,5,"action",2,1);

    Config link = banks;
    link.check_advance = 5;
    link.return_path = "tagged";
    link.latency = {1,1,5};
    link.response_ready = "10";
    link.reset_at = 3;
    AdvanceWatch retry(dot,link);
    for (int base : {0,4}) {
        retry.tick(base,'A',0,2,true,0);
        retry.tick(base+1,'B',0,2,true,0);
        retry.observe(false);
        retry.tick(base+2,'-',0,0,false,-1,false,{5,0,-1,false});
        if (!base) retry.tick(3,'-',0,0,false);
    }
    retry.observe(false);
    auto mislabel = retry;
    mislabel.tick(7,'-',0,0,false,-1,false,{0,5,2,false,false});
    fault(mislabel,7,"stale",1,0);
    retry.tick(7,'-',0,0,false,-1,false,{0,5,2,false,true});
    retry.observe(false);
    auto switched = retry;
    switched.tick(8,'-',0,0,false,-1,false,{0,5,6,true,true});
    fault(switched,8,"source",2,6);
    retry.tick(8,'-',0,0,false,-1,false,{0,5,2,true,true});
    retry.observe(false);
    retry.tick(9,'-',0,0,false,-1,false,{0,5,6,false,true});
    fault(retry,9,"stale",0,1);
}
