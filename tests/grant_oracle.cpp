// Deliberately exhaustive control for the sparse-grant search. Reuse the
// accelerator, but enumerate clock subsets directly, without trace pruning.
#include "../src/stream.hpp"
#include <iostream>
#include <map>

using namespace arrayscope;
namespace {
using Row = std::array<int,14>; // reset, valid, ready, ID, mask, 4 bytes, issue ID

struct Capture final : WireObserver {
    std::vector<Row> rows;
    Row row{};
    int result=0;
    Matrix values;
    void ingress(int t,bool reset,bool ready,const Reply* p) override {
        if (t!=int(rows.size())) throw std::logic_error("missing edge");
        row[0]=reset;
        row[1]=p!=nullptr;
        row[2]=ready;
        if (!p) return;
        row[3]=p->tag;
        row[4]=p->slot;
        row[5]=p->sequence;
        for (auto [i,v]:p->lanes) {
            if (i<0 || i>=4) throw std::logic_error("invalid lane");
            row[6]|=1<<i;
            row[7+i]=v;
        }
    }
    void issue(int tag,int slot,int seq) override {
        row[11]=tag+1; // zero denotes no issue
        row[12]=slot;
        row[13]=seq;
    }
    void tick(int t,bool,bool) override {
        if (t!=int(rows.size())) throw std::logic_error("bad tick");
        rows.push_back(row);
        row={};
    }
    void reply(const Reply&,bool,bool) override {}
    void duplicate(const Reply&,bool) override {}
    void grant(int,int,int) override {}
    void blocked(IssueBlock) override {}
    void collect(int,int,int) override {}
};

Problem input(int g) {
    Problem p{3,9,3,Matrix(3,std::vector<int>(9)),Matrix(9,std::vector<int>(3))};
    for (int q=0;q<9;++q) for (int i=0;i<3;++i) {
        p.a[i][q]=(53*i+37*q+g)%256-128;
        p.b[q][i]=127-(61*i+19*q+g)%256;
    }
    return p;
}

Config config() {
    Config c;
    c.tags=c.credits=c.size=2;
    c.banks=c.bandwidth=4;
    c.order="snake";
    c.resume=c.replace=c.split_words=c.wire=true;
    c.response="elastic";
    c.return_path="tagged";
    c.response_ready="1001";
    c.lifetime=20;
    c.sequence_bits=1;
    c.reset_at=0;
    c.resets={0,1};
    return c;
}

struct Fixture {
    Config cfg=config();
    Problem first=input(0);
    std::vector<Problem> retries{input(1),input(2)};
    Plan plan=schedule(first,cfg);
    int delay;
    explicit Fixture(int d):delay(d) {}
    Capture run(int width,const std::vector<int>& peaks) const {
        Capture log;
        Stream model(first,cfg,plan,Allocation::pool,9);
        model.replay_pair(11,1,3,2,true,Sharing::lend);
        model.limit_link(3,2,true,LinkTiming::direct);
        model.delay_read(0,delay);
        model.protect_link(false);
        model.buffer_reply(false);
        model.feedback(1,2,width,"10010",peaks);
        model.observe_wire(log);
        log.values=model.series(retries);
        log.result=model.stats().cycles;
        return log;
    }
};

int mismatch(const Capture& a,const Capture& b) {
    if (a.values!=b.values) throw std::logic_error("matrix mismatch");
    const int n=int(std::min(a.rows.size(),b.rows.size()));
    for (int i=0;i<n;++i) if (a.rows[i]!=b.rows[i]) return i;
    if (a.rows.size()!=b.rows.size() || a.result!=b.result) return n;
    return -1;
}
} // namespace

int main(int argc,char** argv) {
    const bool detail=argc==4 && std::string(argv[3])=="--edges";
    if ((!detail && argc!=3) || (std::string(argv[1])!="21" && std::string(argv[1])!="42") ||
        std::string(argv[2]).size()!=1 || argv[2][0]<'0' || argv[2][0]>'4') return 2;
    const Fixture fixture(std::stoi(argv[1]));
    const Capture ref=fixture.run(2,{});
    std::vector<int> grants,peaks;
    for (int t=0;t<int(ref.rows.size());++t)
        if (t%5==0 || t%5==3) grants.push_back(t);
    std::map<int,int> histogram;
    std::ios::sync_with_stdio(false);
    // Lexicographic subsets. Finish every run, even after a mismatch.
    auto visit=[&](auto& self,int start,int left)->void {
        if (left) {
            for (int i=start;i<=int(grants.size())-left;++i) {
                peaks.push_back(grants[i]);
                self(self,i+1,left-1);
                peaks.pop_back();
            }
            return;
        }
        const int edge=mismatch(ref,fixture.run(peaks.empty()?1:2,peaks));
        if (detail) {
            std::cout<<edge<<'\n';
            return;
        }
        ++histogram[edge];
        if (edge<0) {
            std::cout<<"match";
            for (int t:peaks) std::cout<<' '<<t;
            std::cout<<'\n';
        }
    };
    visit(visit,0,argv[2][0]-'0');
    for (auto [edge,count]:histogram) std::cout<<"edge "<<edge<<' '<<count<<'\n';
}
