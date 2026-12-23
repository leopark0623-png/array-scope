#include "../src/phase_filter.hpp"
#include "../src/issue_window.hpp"
#include <iostream>
#include <sstream>
#include <string_view>

using namespace arrayscope;

static void check(bool ok) {
    if (!ok) throw std::invalid_argument("invalid phase fixture or result");
}

static Problem dot(int generation) {
    return Problem{1,4,1,{{-128+generation,-91,-54,-17}},{{127},{108},{89},{70}}};
}

static Config fixture(const std::string& p, const std::string& word) {
    check(p.size()==3 && p.find_first_not_of("124")==std::string::npos);
    check(!word.empty() && word.size()<=24 && word.find_first_not_of("01")==std::string::npos);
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
    c.response_ready.replace(8,word.size(),word);
    c.latency.assign(64,1);
    for (int t=7;t<64;++t) c.latency[t]=p[(t-7)%3]-'0';
    return c;
}

static int run(Config config, bool pause, PhaseFilter* learner=nullptr) {
    const auto first=dot(0);
    const std::vector<Problem> retries{dot(1),dot(2)};
    const auto route=schedule(first,config);
    config.trace=learner!=nullptr;
    Stream stream(first,config,route);
    IssueWindow policy(0,pause);
    if (pause) stream.attach(policy,0);
    check(stream.series(retries).at(0).at(0)==-31826);
    if (learner) {
        struct Pins { int offer=-1, issue=-1; bool take=false; };
        std::array<Pins,64> pins{};
        int last=-1;
        stream.visit_wire([&](int t,std::string_view kind,int slot) {
            if (t<7 || kind=="collect") return;
            auto& edge=pins.at(t);
            if (kind=="issue") edge.issue=slot;
            else {
                check(kind=="take" || kind=="hold");
                edge.offer=slot;
                edge.take=kind=="take";
            }
            last=std::max(t,last);
        });
        for (int t=7;t<=last;++t)
            learner->sample(t,pins[t].offer,pins[t].take,pins[t].issue);
    }
    return stream.stats().cycles;
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    try {
        std::string line;
        while (std::getline(std::cin,line)) {
            std::istringstream input(line);
            std::string p,a,q,b,trust,extra;
            check(bool(input>>p>>a>>q>>b>>trust) && !(input>>extra));
            check(trust=="0" || trust=="1");
            PhaseFilter filter;
            int training=run(fixture(p,a),false,&filter);
            auto target=fixture(q,b);
            int base=run(target,false);
            int early=run(target,filter.pause(false,trust=="1"));
            int full=run(target,filter.pause(true,trust=="1"));
            std::cout<<filter.finish(false)<<' '<<filter.finish(true)<<' '
                     <<training<<' '<<base<<' '<<early<<' '<<full<<' '<<PhaseFilter::safe<<'\n';
        }
    } catch (const std::exception& error) {
        std::cerr<<error.what()<<'\n';
        return 2;
    }
}
