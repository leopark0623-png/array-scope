#include "../src/deployment.hpp"
#include "../src/issue_window.hpp"
// Execute a shared decision tree directly on the C++ model's return port.
#include "../src/policy_port.hpp"
#include <memory>
#include <iostream>
#include <map>
#include <tuple>

using namespace arrayscope;

static void check(bool ok) {
    if (!ok) throw std::invalid_argument("invalid preview fixture or policy");
}

struct Tree final : IssuePolicy {
    using Key = std::tuple<int,int,std::string>;
    struct Edge { int child; char action; };
    std::map<Key,Edge> edges;
    int state=0;
    Tree(int lead,int count) {
        check(lead>=0 && lead<=64 && count>0 && count<=512);
        for (int child=1;child<=count;++child) {
            int parent,slot;
            std::string bits;
            char action;
            check(bool(std::cin>>parent>>slot>>bits>>action));
            check(parent>=0 && parent<child && slot>=-1 && slot<=1 &&
                  int(bits.size())==lead+1 && bits.find_first_not_of("01")==std::string::npos &&
                  (action=='I' || action=='W' || action=='B'));
            check(edges.emplace(Key{parent,slot,bits},Edge{child,action}).second);
        }
    }
    bool wait(int slot,const std::string& ready,bool eligible) override {
        auto it=edges.find({state,slot,ready});
        check(it!=edges.end() && eligible==(it->second.action!='B'));
        state=it->second.child;
        return it->second.action=='W';
    }
};

static Problem job(int n,int generation) {
    Problem p{1,n,1,Matrix(1,std::vector<int>(n)),Matrix(n,std::vector<int>(1))};
    for (int i=0;i<n;++i) {
        p.a[0][i]=(37*i)%256-128+(i==0 ? generation : 0);
        p.b[i][0]=127-(19*i)%256;
    }
    return p;
}

int main(int argc,char** argv) {
    try {
        Config c;
        int n,cut,lead,count;
        check(bool(std::cin>>n>>cut>>c.lifetime>>c.sequence_bits>>c.rotate_slots>>lead>>count));
        check((n==4 || n==8) && (!cut || cut==2+n/2) &&
              c.lifetime>=1 && c.lifetime<=64 && c.sequence_bits>=0 && c.sequence_bits<=3);
        std::unique_ptr<IssuePolicy> policy;
        PolicyROM* rom=nullptr;
        PolicyPort* port=nullptr;
        IssueWindow* window=nullptr;
        bool deploy=argc==2 && std::string(argv[1])=="--deploy";
        bool enable=argc==2 && std::string(argv[1])=="--window";
        bool bypass=argc==2 && std::string(argv[1])=="--bypass";
        bool early=argc==2 && std::string(argv[1])=="--early";
        bool timed=early || (argc==2 && std::string(argv[1])=="--demand");
        bool profile=argc==2 && std::string(argv[1])=="--profile";
        if (argc==1) {
            policy=std::make_unique<Tree>(lead,count);
        } else {
            check(argc==2 && (deploy || enable || bypass || timed || profile || std::string(argv[1])=="--rom") && count>=4 && count<=10000);
            std::string hex;
            check(bool(std::cin>>hex) && int(hex.size())==2*count &&
                  hex.find_first_not_of("0123456789abcdef")==std::string::npos);
            std::vector<unsigned char> bytes;
            for (int i=0;i<count;++i) bytes.push_back(std::stoi(hex.substr(2*i,2),nullptr,16));
            if (deploy) {
                int family;
                check(lead==0 && bool(std::cin>>family));
                auto entry=Deployment::decode(bytes,family);
                auto controller=std::make_unique<IssueWindow>(entry.word,entry.enabled);
                window=controller.get();
                policy=std::move(controller);
            } else if (enable || bypass) {
                check(count==4 && lead==0);
                std::uint32_t image=0;
                for (auto b:bytes) image=(image<<8)|b;
                auto controller=std::make_unique<IssueWindow>(image,enable);
                window=controller.get();
                policy=std::move(controller);
            } else if (timed) {
                auto controller=std::make_unique<PolicyPort>(std::move(bytes),lead,early);
                port=controller.get();
                policy=std::move(controller);
            } else {
                auto packed=std::make_unique<PolicyROM>(std::move(bytes),lead);
                rom=packed.get();
                if (profile) rom->trace_accesses();
                policy=std::move(packed);
            }
        }
        check(bool(std::cin>>c.response_ready) && c.response_ready.size()==64 &&
              c.response_ready.find('1')!=std::string::npos &&
              c.response_ready.find_first_not_of("01")==std::string::npos);
        c.latency.resize(64);
        for (int& v : c.latency) check(bool(std::cin>>v) && v>=1 && v<=64);
        std::string extra;
        check(!(std::cin>>extra));
        c.size=1; c.banks=c.bandwidth=4; c.copy_width=c.tags=1;
        c.response="elastic"; c.return_path="tagged"; c.order="snake"; c.credits=2;
        c.resume=c.replace=c.recycle=c.split_words=c.wire=c.audit_issue=true;
        c.trace=c.tap=c.inspect=c.audit_output=true;
        c.reset_at=0; c.resets={0};
        if (cut) c.resets.push_back(cut);
        Problem first=job(n,0);
        std::vector<Problem> retries{job(n,1)};
        if (cut) retries.push_back(job(n,2));
        Config base=c;
        base.trace=false;
        auto route=schedule(first,base);
        Stream stream(first,c,route);
        stream.attach(*policy,lead);
        auto answer=stream.series(retries);
        stream.report(std::cout);
        if (window) window->report(std::cout);
        if (port) port->report(std::cout);
        if (profile) {
            std::cout<<R"(,"accesses":[)";
            bool comma=false;
            for (const auto& a:rom->accesses()) {
                if (comma) std::cout<<',';
                std::cout<<'['<<a.rows<<','<<a.offsets<<','<<a.words<<']';
                comma=true;
            }
            std::cout<<']';
        }
        if (rom) std::cout<<R"(,"fallback":)"<<rom->fallback_offset();
        std::cout<<R"(,"c":[[)"<<answer.at(0).at(0)<<"]]}\n";
    } catch (const std::exception& error) {
        std::cerr<<error.what()<<'\n';
        return 2;
    }
}
