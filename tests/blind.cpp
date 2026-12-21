// Exhaust the demo without using Python timing, pruning, or predicted reset clocks.
#include "../src/stream.hpp"
#include <iostream>
#include <numeric>

using namespace arrayscope;
using Layout = std::pair<int,int>;

Problem input(int m,int k,int n) {
    int x,y,z;
    if (!(std::cin>>x>>y>>z) || x!=m || y!=k || z!=n)
        throw std::runtime_error("unexpected synthetic shape");
    Problem p{m,k,n,Matrix(m,std::vector<int>(k)),Matrix(k,std::vector<int>(n))};
    for (Matrix* mat : {&p.a,&p.b})
        for (auto& row : *mat) for (int& v : row)
            if (!(std::cin>>v) || v< -128 || v>127)
                throw std::runtime_error("invalid operand");
    return p;
}

Matrix product(const Problem& p) {
    Matrix out(p.m,std::vector<int>(p.n));
    for (int q=0;q<p.k;++q)
        for (int i=0;i<p.m;++i)
            for (int j=0;j<p.n;++j)
                out[i][j]+=p.a[i][q]*p.b[q][j];
    return out;
}

int main(int argc, char** argv) {
    const bool independent = argc==2;
    const std::string commit = independent ? argv[1] : "1";
    if (argc>2 || (commit!="1" && commit!="001" && commit!="00001"))
        return 2;
    const int period = std::lcm(6,int(commit.size()));
    const auto a=input(4,2,6), b=input(1,1,5), c=input(5,1,4);
    const auto initial=product(a), update=product(b), retry=product(c);
    std::vector<Layout> choices;
    for (int lines=2;lines<=3;++lines)
        for (int bytes=0;4*lines+bytes<=12;++bytes)
            choices.emplace_back(lines,bytes);
    Config cfg;
    cfg.size=2;
    cfg.bandwidth=1;
    cfg.resume=cfg.trace=cfg.retain=cfg.replace=cfg.stalls=true;

    cfg.switch_cost=2;
    cfg.capacity=188;
    // Cross the physical offsets directly. No orbit grouping or DP.
    for (int phase=0;phase<(independent ? 12*int(commit.size()) : 6);++phase) {
        const int r=phase%6, w=independent ? (phase/6)%2 : phase%2, k=phase/12;
        cfg.read_ready="001101";
        cfg.write_ready="01";
        cfg.commit_ready=commit;
        std::rotate(cfg.read_ready.begin(),cfg.read_ready.begin()+r,cfg.read_ready.end());
        std::rotate(cfg.write_ready.begin(),cfg.write_ready.begin()+w,cfg.write_ready.end());
        std::rotate(cfg.commit_ready.begin(),cfg.commit_ready.begin()+k,cfg.commit_ready.end());
        for (auto first : choices) {
            cfg.cache=first.first;
            cfg.stage=first.second;
            Config cold=cfg;
            cold.stage=0;
            cold.trace=false;
            const auto route=schedule(a,cold);
            for (auto second : choices) {
                cfg.later_splits={second,second};
                cfg.retry_wait=0;
                cfg.reset_at=100000;
                Stream probe(a,cfg,route);
                if (probe.run(&c,&b)!=update) return 1;
                int count=0, clock=0;
                for (const auto& sample : probe.samples()) {
                    ++clock;
                    if (sample.generation==1 && sample.beat.panel=='C' && sample.ready)
                        count+=int(sample.beat.bytes.size());
                    if (count==5) break;
                }
                if (count!=5) return 1;
                cfg.reset_at=clock;
                for (auto third : choices) {
                    cfg.later_splits[1]=third;
                    for (int delay=0;delay<period;++delay) {
                        cfg.retry_wait=delay;
                        Stream model(a,cfg,route);
                        if (model.run(&c,&b)!=retry || model.initial()!=initial ||
                            model.stats().write_bytes!=181 || model.stats().resets!=1)
                            return 1;
                        std::cout << r;
                        if (independent) std::cout << ' ' << w << ' ' << k;
                        for (auto [l,s] : {first,second,third})
                            std::cout << ' ' << l << ' ' << s;
                        std::cout << ' ' << delay << ' ' << clock << ' '
                                  << model.stats().cycles << '\n';
                    }
                }
            }
        }
    }
}
