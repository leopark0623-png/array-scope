// Independent exhaustive fixture for family 44 with READY drops.
#include "../src/issue_window.hpp"
#include <iostream>
#include <map>
#include <tuple>

using namespace arrayscope;

static void check(bool ok) {
    if (!ok) throw std::invalid_argument("invalid pause fixture or result");
}

static Problem dot(int generation) {
    return Problem{1,4,1,{{-128+generation,-91,-54,-17}},{{127},{108},{89},{70}}};
}

int main(int argc, char** argv) {
    try {
        const bool full=argc==4 && std::string(argv[3])=="--full";
        check(argc==3 || full);
        const std::string pattern=argv[1];
        check(pattern.size()==3 && pattern.find_first_not_of("124")==std::string::npos);
        const int bits=std::stoi(argv[2]);
        check(bits>=0 && bits<=24 && std::to_string(bits)==argv[2]);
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
        c.latency.assign(64,1);
        for (int t=7;t<64;++t) c.latency[t]=pattern[(t-7)%3]-'0';
        const auto first=dot(0);
        const std::vector<Problem> retries{dot(1),dot(2)};
        const auto route=schedule(first,c);
        auto cycles=[&](bool pause) {
            IssueWindow policy(0,pause);
            Stream stream(first,c,route);
            stream.attach(policy,0);
            check(stream.series(retries).at(0).at(0)==-31826);
            return stream.stats().cycles;
        };
        std::map<std::tuple<int,int,int>,int> counts;
        for (unsigned word=0;word<(1u<<bits);++word) {
            if (!full && (word & (word>>1))) continue;
            int burst=0;
            for (unsigned runs=word;runs;runs &= runs>>1) ++burst;
            for (int i=0;i<bits;++i)
                c.response_ready[8+i]=(word & (1u<<i)) ? '0' : '1';
            const int immediate=cycles(false);
            ++counts[{burst,immediate,cycles(true)}];
        }
        for (const auto& [key,count]:counts) {
            auto [burst,a,b]=key;
            std::cout<<burst<<' '<<a<<' '<<b<<' '<<count<<'\n';
        }
    } catch (const std::exception& e) {
        std::cerr<<e.what()<<'\n';
        return 2;
    }
}
