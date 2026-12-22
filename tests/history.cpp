// Batch paired trials. Only the harness sees the flight schedule.
#include "../src/history_gate.hpp"
#include <iostream>
#include <sstream>

using namespace arrayscope;

static void check(bool ok) {
    if (!ok) throw std::invalid_argument("bad history fixture or result");
}

struct Probe final : IssuePolicy {
    HistoryGate& gate;
    int tick=0, ready=0, take=0, valid=0;
    bool paused=false;
    explicit Probe(HistoryGate& g) : gate(g) {}

    bool wait(int slot, const std::string& pin, bool eligible) override {
        bool hold=gate.wait(slot,pin,eligible);
        if (tick==0) paused=hold;
        else check(!hold);
        if (tick>=1 && tick<=3) {
            ready=2*ready+(pin=="1");
            take=2*take+(pin=="1" && slot>=0);
            valid=2*valid+(slot>=0);
        }
        ++tick;
        return hold;
    }
};

static Problem dot(int generation) {
    return Problem{1,4,1,{{-128+generation,-91,-54,-17}},{{127},{108},{89},{70}}};
}

static void run(HistoryGate& gate, const std::string& token) {
    check(token.size()>=7 && token.size()<=28 &&
          (token[0]=='0' || token[0]=='1') && token.find_first_not_of("01",4)==std::string::npos);
    const auto phase=token.substr(1,3);
    // Accept extra phases for negative controls. The gate never sees this label.
    check(phase.find_first_not_of("124")==std::string::npos);
    Config c;
    c.size=1;
    c.banks=c.bandwidth=c.lifetime=4;
    c.copy_width=c.tags=1;
    c.response="elastic";
    c.return_path="tagged";
    c.order="snake";
    c.credits=2;
    c.sequence_bits=0;
    c.rotate_slots=false;
    c.resume=c.replace=c.recycle=c.split_words=c.wire=c.audit_issue=true;
    c.reset_at=0;
    c.resets={0,4};
    c.response_ready.assign(64,'1');
    c.response_ready.replace(8,token.size()-4,token.substr(4));
    c.latency.assign(64,1);
    for (int t=7;t<64;++t) c.latency[t]=phase[(t-7)%3]-'0';
    const auto first=dot(0);
    const std::vector<Problem> retries{dot(1),dot(2)};
    const auto route=schedule(first,c);
    Stream baseline(first,c,route), controlled(first,c,route);
    gate.begin(token[0]=='1');
    Probe probe(gate);
    controlled.attach(probe,0);
    check(baseline.series(retries).at(0).at(0)==-31826);
    check(controlled.series(retries).at(0).at(0)==-31826);
    gate.finish();
    std::cout<<' '<<probe.paused<<' '<<probe.ready<<' '<<probe.take<<' '<<probe.valid
             <<' '<<baseline.stats().cycles<<' '<<controlled.stats().cycles;
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    try {
        std::string line;
        while (std::getline(std::cin,line)) {
            std::istringstream in(line);
            std::string mode,token;
            in>>mode;
            check(mode=="R" || mode=="V");
            HistoryGate gate(mode=="R" ? HistoryGate::Tap::TransferReady : HistoryGate::Tap::Valid);
            int n=0;
            while (in>>token) {
                check(++n<=16);
                run(gate,token);
            }
            check(n>0);
            std::cout<<'\n';
        }
    } catch (const std::exception& error) {
        std::cerr<<error.what()<<'\n';
        return 2;
    }
}
