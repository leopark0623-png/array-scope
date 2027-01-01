#include "stream.hpp"
#ifdef ARRAYSCOPE_FLIGHT
#include "launch.hpp"
#include "launch_rom.hpp"
#include "launch_dag.hpp"
#endif
#include <charconv>
#include <iostream>
#include <set>
#include <string_view>

using namespace arrayscope;
using std::cout;

int number(std::string_view s, int lo, int hi, const std::string& name) {
    int n = 0;
    auto end = s.data()+s.size();
    auto result = std::from_chars(s.data(), end, n);
    if (result.ec != std::errc{} || result.ptr != end || n < lo || n > hi)
        throw std::invalid_argument(name+" requires an integer in ["+
                                    std::to_string(lo)+","+std::to_string(hi)+"]");
    return n;
}

Config options(int argc, char** argv) {
    Config c;
    std::set<std::string> seen;
    for (int i=1; i<argc; i+=2) {
        std::string key(argv[i]);
        if (!seen.insert(key).second) throw std::invalid_argument("duplicate "+key);
        if (i+1 == argc) throw std::invalid_argument("missing option value");
        std::string s(argv[i+1]);
#ifdef ARRAYSCOPE_STREAM_PINS
        if (key == "--pack-ahead") {
            if (s!="1" && s!="guarded")
                throw std::invalid_argument("expected --pack-ahead 1 or guarded");
            c.guard_ahead = s=="guarded";
            c.pack_ahead = true;
            continue;
        }
        if (key == "--bank-timing") {
            if (s=="serial") c.bank_timing = Config::BankTiming::Serial;
            else if (s=="pipeline") c.bank_timing = Config::BankTiming::Pipeline;
            else throw std::invalid_argument("expected serial or pipeline");
            continue;
        }
        if (key == "--pack-banks") {
            if (s!="linear" && s!="xor" && s!="stripe")
                throw std::invalid_argument("expected linear, xor or stripe");
            c.pack_banks = s;
            continue;
        }
        if (key == "--pack-ports") {
            if (s == "reread") c.pack_ports = Config::PackPorts::Reread;
            else if (s == "reuse") c.pack_ports = Config::PackPorts::Reuse;
            else throw std::invalid_argument("expected reread or reuse");
            continue;
        }
        if (key == "--output-port") {
            if (s=="write") c.output_port = Config::OutputPort::WriteFirst;
            else if (s=="fair") c.output_port = Config::OutputPort::Fair;
            else throw std::invalid_argument("--output-port expects write or fair");
            continue;
        }
        if (key == "--producer-banks") {
            c.producer_banks = number(s,2,3,key);
            continue;
        }
        if (key == "--reader-start") {
            c.reader_start = number(s,0,99999,key);
            continue;
        }
        if (key == "--reader-width") {
            c.reader_width = number(s,1,16,key);
            continue;
        }
        if (key == "--reader-ready") {
            if (s.size()>64 || s.find_first_not_of("01")!=std::string::npos ||
                s.find('1')==std::string::npos)
                throw std::invalid_argument("reader mask needs 1 to 64 bits with at least one 1");
            c.reader_ready = s;
            continue;
        }
        if (key == "--commit-mode") {
            if (s != "immediate" && s != "observed")
                throw std::invalid_argument("expected immediate or observed");
            c.commit_probe = true;
            c.observe_commit = s == "observed";
            continue;
        }
        if (key == "--pin-bus") {
            if (s != "parallel" && s != "priority" && s != "fair")
                throw std::invalid_argument("expected parallel, priority or fair");
            c.pin_bus = true;
            c.fair_bus = s == "fair";
            c.write_priority = s != "parallel";
            continue;
        }
        if (key == "--stream-pins") {
            if (s == "carry") c.tile_pins = TilePins::Carry;
            else if (s == "clear") c.tile_pins = TilePins::Clear;
            else throw std::invalid_argument("expected clear or carry");
            continue;
        }
#endif
        if (key == "--size") c.size = number(s,1,16,key);
        else if (key == "--cache") c.cache = number(s,2,128,key);
        else if (key == "--bandwidth") c.bandwidth = number(s,1,65536,key);
        else if (key == "--delays") c.scripted = number(s,0,1,key);
        else if (key == "--align-reads") c.align_reads = number(s,0,1,key);
        else if (key == "--split-words") c.split_words = number(s,0,1,key);
        else if (key == "--response" && (s=="serial" || s=="elastic")) c.response = s;
        else if (key == "--return-path" && (s=="drain" || s=="tagged")) c.return_path = s;
        else if (key == "--credits") c.credits = number(s,1,2,key);
        else if (key == "--lifetime") c.lifetime = number(s,1,64,key);
        else if (key == "--sequence-bits") c.sequence_bits = number(s,0,3,key);
        else if (key == "--echo") c.echo = number(s,1,1000000000,key);
        else if (key == "--echo-delay") c.echo_delay = number(s,1,64,key);
        else if (key == "--echo-count") c.echo_count = number(s,2,16,key);
        else if (key == "--echo-policy" && (s=="batch" || s=="alternate" || s=="slack" || s=="reserve" || s=="paced")) c.echo_policy = s;
        else if (key == "--reset-budget") c.reset_budget = number(s,0,32,key);
        else if (key == "--audit-issue") c.audit_issue = number(s,0,1,key);
        else if (key == "--rotate-slots") c.rotate_slots = number(s,0,1,key);
        else if (key == "--wire") c.wire = number(s,0,1,key);
        else if (key == "--tags") c.tags = number(s,1,4,key);
        else if (key == "--sample-at") c.sample_at = s;
        else if (key == "--predict-from") c.predict_from = number(s,0,1000000000,key);
        else if (key == "--refresh-budget") c.refresh_budget = number(s,1,512,key);
        else if (key == "--max-age") c.max_age = number(s,1,64,key);
        else if (key == "--probe-every") c.probe_every = number(s,0,4,key);
        else if (key == "--defer-issue") {
            std::string_view clocks(s);
            for (;;) {
                auto comma = clocks.find(',');
                int t = number(clocks.substr(0,comma),0,1000000000,key);
                if (c.defer_issue.size()>=512 || (!c.defer_issue.empty() && t<=c.defer_issue.back()))
                    throw std::invalid_argument("need at most 512 increasing deferral edges");
                c.defer_issue.push_back(t);
                if (comma==std::string_view::npos) break;
                clocks.remove_prefix(comma+1);
            }
        }
        else if (key == "--reset-list") {
            std::string_view clocks(s);
            while (true) {
                auto comma = clocks.find(',');
                int t = number(clocks.substr(0,comma),0,1000000000,key);
                if (c.resets.size()>=32 || (!c.resets.empty() && t<=c.resets.back()))
                    throw std::invalid_argument("need at most 32 strictly increasing reset clocks");
                c.resets.push_back(t);
                if (comma==std::string_view::npos) break;
                clocks.remove_prefix(comma+1);
            }
        }
        else if (key == "--latency") {
            std::string_view times(s);
            while (true) {
                if (c.latency.size()>=64) throw std::invalid_argument("latency period exceeds 64");
                auto comma = times.find(',');
                c.latency.push_back(number(times.substr(0,comma),1,64,key));
                if (comma == std::string_view::npos) break;
                times.remove_prefix(comma+1);
            }
        }
        else if (key == "--banks") c.banks = number(s,1,16,key);
        else if (key == "--skew-a") c.skew_a = number(s,0,15,key);
        else if (key == "--skew-b") c.skew_b = number(s,0,15,key);
        else if (key == "--copy-width") c.copy_width = number(s,1,4096,key);
        else if (key == "--copy-order" && (s=="first" || s=="defer" || s=="idle")) c.copy_order = s;
        else if (key == "--recycle") c.recycle = number(s,0,1,key);
        else if (key == "--resume") c.resume = number(s,0,1,key);
        else if (key == "--retry-wait") c.retry_wait = number(s,0,4096,key);
        else if (key == "--switch-cost") c.switch_cost = number(s,0,4096,key);
        else if (key == "--deny-read-at") c.deny_read_at = number(s,0,99999,key);
        else if (key == "--reset-after") c.reset_after = number(s,1,1000000000,key);
        else if (key == "--repeat-after") c.repeat_after = number(s,1,64,key);
        else if (key == "--read-bits") c.read_bits = number(s,0,6,key);
        else if (key == "--retry-ports") c.retry_ports = number(s,1,2,key);
        else if (key == "--write-priority") c.write_priority = number(s,0,1,key);
        else if (key == "--prepare-pair") c.prepare_pair = number(s,0,1,key);
        else if (key == "--retry-caps") {
            std::string_view rest(s);
            while (true) {
                if (c.retry_caps.size()>=256) throw std::invalid_argument("too many cap rows");
                auto slash = rest.find('/');
                auto row = rest.substr(0,slash);
                auto& limits = c.retry_caps.emplace_back();
                while (true) {
                    auto comma = row.find(',');
                    limits.push_back(number(row.substr(0,comma),0,4096,key));
                    if (limits.size()>16383) throw std::invalid_argument("too many tile limits");
                    if (comma==row.npos) break;
                    row.remove_prefix(comma+1);
                }
                if (slash==rest.npos) break;
                rest.remove_prefix(slash+1);
            }
        }
        else if (key == "--retry-table") {
            std::string_view rest(s);
            while (true) {
                auto comma = rest.find(',');
                auto field = rest.substr(0,comma);
                auto a = field.find(':'), b = field.rfind(':');
                if (a==b || c.retry_table.size()>=256)
                    throw std::invalid_argument("expected up to 256 slots:bytes:wait entries");
                c.retry_table.push_back({number(field.substr(0,a),2,128,key),
                                         number(field.substr(a+1,b-a-1),0,4096,key),
                                         number(field.substr(b+1),0,4096,key)});
                if (comma==rest.npos) break;
                rest.remove_prefix(comma+1);
            }
        }
        else if (key == "--later-splits" || key == "--update-split") {
            std::string_view rest(s);
            int count = key=="--update-split" ? 1 : 2;
            for (int i=0; i<count; ++i) {
                auto comma = rest.find(',');
                auto field = rest.substr(0,comma);
                auto colon = field.find(':');
                if ((comma == rest.npos) != (i == count-1) || colon == field.npos)
                    throw std::invalid_argument("expected a slots:bytes pair for each layout");
                c.later_splits.emplace_back(number(field.substr(0,colon),2,128,key),
                                            number(field.substr(colon+1),0,4096,key));
                if (i+1<count) rest.remove_prefix(comma+1);
            }
        }
        else if (key == "--retain") c.retain = number(s,0,1,key);
        else if (key == "--capacity") c.capacity = number(s,0,1000000000,key);
        else if (key == "--replace") c.replace = number(s,0,1,key);
        else if (key == "--reset-at") c.reset_at = number(s,0,1000000000,key);
        else if (key == "--read-ready" || key == "--write-ready" || key == "--commit-ready" ||
                 key == "--response-ready") {
            if (s.size()>64 || s.find_first_not_of("01") != std::string::npos ||
                s.find('1') == std::string::npos)
                throw std::invalid_argument("ready mask needs 1 to 64 bits with at least one 1");
            if (key == "--commit-ready") c.commit_ready = s;
            else if (key == "--read-ready") c.read_ready = s;
            else if (key == "--response-ready") c.response_ready = s;
            else c.write_ready = s;
        }
        else if (key == "--stage") c.stage = number(s,0,4096,key);
        else if (key == "--audit-output") c.audit_output = number(s,0,1,key);
#ifdef ARRAYSCOPE_FLIGHT
        else if (key == "--skip-final-prefetch") c.skip_final_prefetch = number(s,0,1,key);
        else if (key == "--lookup-gap") c.lookup_gaps[0] = c.lookup_gaps[1] = number(s,0,8,key);
        else if (key == "--latency-step" || key == "--latency-step2") {
            bool second = key == "--latency-step2";
            auto comma = s.find(',');
            if (comma == std::string::npos)
                throw std::invalid_argument(key+" requires clock,shift");
            (second ? c.latency_cut2 : c.latency_cut) = number(s.substr(0,comma),0,1000000000,key);
            (second ? c.latency_shift2 : c.latency_shift) = number(s.substr(comma+1),0,63,key);
        }
        else if (key == "--lookup-gaps") {
            auto comma = s.find(',');
            if (comma == std::string::npos)
                throw std::invalid_argument(key+" requires two comma-separated waits");
            c.lookup_gaps[0] = number(s.substr(0,comma),0,8,key);
            c.lookup_gaps[1] = number(s.substr(comma+1),0,8,key);
        }
        else if (key == "--decision-delay") c.decision_delay = number(s,0,64,key);
        else if (key == "--valid-only") c.valid_only = number(s,0,1,key);
        else if (key == "--launch-tree" || key == "--launch-rom" ||
                 key == "--dense-rom" || key == "--launch-dag") {
            if (s.empty() || !c.launch_tree.empty())
                throw std::invalid_argument("specify one nonempty launch controller");
            c.dense_rom = key=="--dense-rom";
            c.launch_dag = key=="--launch-dag";
            c.launch_rom = c.launch_dag || c.dense_rom || key=="--launch-rom";
            c.launch_tree = s;
        }
        else if (key == "--register-read") c.register_read = number(s,0,1,key);
        else if (key == "--read-bypass") c.read_bypass = number(s,0,1,key);
        else if (key == "--trace-retirement") c.trace_retirement = number(s,0,1,key);
        else if (key == "--response-reset") {
            if (!c.launch_resets.empty())
                throw std::invalid_argument("choose only one restart option");
            c.response_reset = c.panel_resets = true;
            c.launch_resets.push_back(number(s,1,99999,key));
        }
        else if (key=="--learn-phase" && (s=="accept" || s=="valid" || s=="naive")) c.learn_phase=s;
        else if (key=="--phase-recovery" && (s=="disable" || s=="restart"))
            c.phase_recovery=s;
        else if (key=="--phase-setup") c.phase_setup=number(s,1,256,key);
        else if (key=="--probe-wait") {
            if (s=="adaptive" || s=="guarded" || s=="progress") {
                c.adaptive_probe=true;
                c.progress_probe=s=="progress";
                c.guarded_probe=s=="guarded" || c.progress_probe;
            }
            else c.probe_wait=number(s,1,2,key);
        }
        else if (key=="--learn-delay") c.learn_delay=number(s,0,1,key);
        else if (key=="--avoid-phase") c.avoid_phase = number(s,0,63,key);
        else if (key=="--register-free") c.register_free = number(s,0,1,key);
        else if (key=="--refill-after" && (s=="first" || s=="all")) c.refill_after=s;
        else if (key == "--launch-resets" || key == "--panel-resets" || key=="--response-resets") {
            if (c.response_reset)
                throw std::invalid_argument("choose only one restart option");
            if (!c.launch_resets.empty())
                throw std::invalid_argument("choose either --launch-resets or --panel-resets");
            c.response_reset = key=="--response-resets";
            c.panel_resets = c.response_reset || key=="--panel-resets";
            std::string_view clocks(s);
            for (;;) {
                auto comma = clocks.find(',');
                int t = number(clocks.substr(0,comma),1,99999,key);
                if (c.launch_resets.size()>=32 ||
                    (!c.launch_resets.empty() && t<=c.launch_resets.back()))
                    throw std::invalid_argument("need at most 32 increasing launch reset clocks");
                c.launch_resets.push_back(t);
                if (comma==std::string_view::npos) break;
                clocks.remove_prefix(comma+1);
            }
        }
        else if (key == "--start-mask") c.start_mask = number(s,0,127,key);
        else if (key == "--sample-ready") c.sample_ready = number(s,0,64,key);
        else if (key == "--check-inputs") c.check_inputs = number(s,0,3,key);
        else if (key == "--check-advance") c.check_advance = number(s,0,5,key);
        else if (key == "--sum-guard") {
            if (s!="13" && s!="263")
                throw std::invalid_argument("--sum-guard requires 13 or 263");
            c.sum_guard = s=="13" ? 13 : 263;
        }
#endif
        else if (key == "--tap") c.tap = number(s,0,1,key);
        else if (key == "--snapshot-extra") c.snapshot_extra = number(s,0,64,key);
        else if (key == "--check-store") c.check_store = number(s,0,2,key);
        else if (key == "--watch-address") c.watch_address = number(s,0,7,key);
        else if (key == "--watch-store") c.watch_store = number(s,0,2,key);
        else if (key == "--inspect") c.inspect = number(s,0,1,key);
        else if (key == "--trace") c.trace = number(s,0,1,key);
        else if (key == "--stalls") c.stalls = number(s,0,1,key);
        else if (key == "--order" && (s=="snake" || s=="row" || s=="col")) c.order = s;
        else if (key == "--path") {
            std::string_view ids(s);
            c.order = "custom";
            while (true) {
                auto comma = ids.find(',');
                c.path.push_back(number(ids.substr(0, comma), 0, 16383, key));
                if (comma == std::string_view::npos) break;
                ids.remove_prefix(comma + 1);
            }
        }
        else throw std::invalid_argument("invalid option or order: "+key);
    }
    if ((c.lifetime && !c.wire) || (seen.count("--sequence-bits") && !c.lifetime))
        throw std::invalid_argument("sequence bits require --lifetime and lifetime requires --wire 1");
    if (bool(c.echo)!=bool(c.echo_delay) || c.echo_delay>c.lifetime)
        throw std::invalid_argument("pair --echo and --echo-delay within --lifetime");
    if ((c.echo_count>1 && !c.echo) || (seen.count("--echo-policy") && c.echo_count==1))
        throw std::invalid_argument("bursts require --echo and --echo-count");
    if ((c.echo_policy=="reserve" || c.echo_policy=="paced") != bool(seen.count("--reset-budget")))
        throw std::invalid_argument("pair --reset-budget with --echo-policy reserve or paced");
    if (seen.count("--sample-at") && (c.predict_from<0 ||
        (c.sample_at!="accept" && c.sample_at!="offer" && c.sample_at!="clear" && c.sample_at!="range")))
        throw std::invalid_argument("use --sample-at accept, offer, clear or range with --predict-from");
    if (c.refresh_budget && (c.sample_at!="range" || c.max_age || c.probe_every))
        throw std::invalid_argument("--refresh-budget requires range without expiry or periodic probes");
    if (c.max_age && c.sample_at!="range")
        throw std::invalid_argument("--max-age requires range sampling");
    if (seen.count("--probe-every") && (c.predict_from<0 || (c.probe_every!=0 && c.probe_every!=4)))
        throw std::invalid_argument("use probe interval 0 or 4 with --predict-from");
    if (c.predict_from>=0 && (!c.lifetime || !c.audit_issue || !c.defer_issue.empty() || c.echo))
        throw std::invalid_argument("prediction needs a guarded audit without copies or manual deferrals");
    if (!c.defer_issue.empty() && !(c.lifetime && c.audit_issue))
        throw std::invalid_argument("deferrals require a guarded issue audit");
    if (c.rotate_slots && !c.lifetime)
        throw std::invalid_argument("slot rotation requires a guarded wire");
    if (c.audit_issue && !(c.wire && c.trace && c.inspect))
        throw std::invalid_argument("issue audit requires --wire 1 --trace 1 --inspect 1");
    if (c.wire && !c.tags)
        throw std::invalid_argument("wire replies require --tags and --reset-list");
    if (c.tags || !c.resets.empty()) {
        if (!c.tags || c.resets.empty() || c.reset_at>=0 || !c.replace ||
            c.credits!=2 || c.return_path!="tagged")
            throw std::invalid_argument("pair --reset-list and --tags with two tagged credits and replacement");
        c.reset_at = c.resets.front();
    }
    if (seen.count("--order") && seen.count("--path"))
        throw std::invalid_argument("choose either --order or --path");
    if (!c.banks && (seen.count("--skew-a") || seen.count("--skew-b")))
        throw std::invalid_argument("skew requires --banks");
    if (c.banks && (c.skew_a>=c.banks || c.skew_b>=c.banks))
        throw std::invalid_argument("each skew must be smaller than the bank count");
    if (c.latency.empty()!=c.return_path.empty() || (!c.latency.empty() && c.response.empty()))
        throw std::invalid_argument("use --return-path with --latency and registered responses");
    if (seen.count("--credits") && (c.return_path.empty() || c.response!="elastic"))
        throw std::invalid_argument("read credits require an elastic return path");
    if (!c.response.empty() && !c.banks)
        throw std::invalid_argument("registered responses require banks");
    if (seen.count("--response-ready") && c.response.empty())
        throw std::invalid_argument("response mask requires a registered response");
    if (c.align_reads && !c.split_words)
        throw std::invalid_argument("aligned reads require --split-words 1");
    if (c.split_words && (!c.banks || !c.copy_width || c.copy_width>c.banks || c.bandwidth>c.banks))
        throw std::invalid_argument("split mode requires banks and both widths in 1..banks");
    if (c.banks && !c.split_words && (!c.copy_width || c.banks%c.copy_width || c.banks%c.bandwidth))
        throw std::invalid_argument("bank mode needs explicit copy width and both widths must divide the bank count");
    if (seen.count("--copy-order") && !c.copy_width)
        throw std::invalid_argument("copy order requires --copy-width");
    if ((c.recycle || c.copy_width) && (!c.resume || c.cache!=2 || c.order!="snake" ||
                      c.retain || c.scripted || ((c.reset_at>=0 || c.replace) && c.response.empty())))
        throw std::invalid_argument("copy/recycle needs two-slot snake resume without retention or scripts. Reset needs registered reads");
    if (!c.resume && (seen.count("--reset-at") || seen.count("--read-ready") ||
                      seen.count("--write-ready")))
        throw std::invalid_argument("port controls require --resume 1");
    if (c.deny_read_at>=0 && !c.reset_after)
        throw std::invalid_argument("--deny-read-at requires an update byte trigger");
    if (c.reset_after && (!c.retain || c.reset_at>=0))
        throw std::invalid_argument("--reset-after requires retention without --reset-at");
    if (c.repeat_after && (!c.read_bits || c.repeat_after<c.read_bits))
        throw std::invalid_argument("require non-overlapping read windows");
    if (seen.count("--retry-ports") && (!c.retain || !c.reset_after))
        throw std::invalid_argument("retry ports require an event-triggered retained retry");
    if (seen.count("--write-priority") && c.retry_ports!=2)
        throw std::invalid_argument("write priority requires --retry-ports 2");
    if (c.prepare_pair && (!c.read_bits || c.retry_table.size()!=(2u << c.read_bits)))
        throw std::invalid_argument("pair preparation needs read bits and two rows per history");
    if (!c.retry_caps.empty() && (c.retry_table.empty() ||
        (c.retry_caps.size()!=1 && c.retry_caps.size()!=c.retry_table.size())))
        throw std::invalid_argument("need a retry table and one cap row or one per decision");
    if (!c.retry_table.empty()) {
        const auto rows = 1u << c.read_bits;
        if (!c.reset_after || !seen.count("--update-split") || seen.count("--later-splits") ||
            seen.count("--retry-wait") || c.retry_table.size()%rows || c.retry_table.size()/rows>128)
            throw std::invalid_argument("need an event reset, one update split and a rectangular retry table");
    } else if (seen.count("--read-bits") || seen.count("--update-split")) {
        throw std::invalid_argument("observation controls require --retry-table");
    }
    bool sequential = false;
#ifdef ARRAYSCOPE_STREAM_PINS
    sequential = c.producer_banks!=0;
    if (sequential && (c.reader_start<0 || c.reset_at>=0 || c.reset_after))
        throw std::invalid_argument("--producer-banks needs a reader and three uninterrupted jobs");
#endif
    if (c.replace && (!c.resume || (!sequential && c.reset_at < 0 && !c.reset_after) || c.order == "custom"))
        throw std::invalid_argument("--replace 1 requires --resume 1, a reset and a fixed order");
    if (!c.replace && seen.count("--commit-ready"))
        throw std::invalid_argument("--commit-ready requires --replace 1");
    if (c.scripted && (!c.resume || seen.count("--reset-at") ||
                       seen.count("--read-ready") || seen.count("--write-ready")))
        throw std::invalid_argument("delay replay needs --resume 1 without reset or masks");
    if (c.retain && !(c.replace && c.trace))
        throw std::invalid_argument("retention requires --replace 1 --trace 1");
    if (!c.later_splits.empty() && !c.retain)
        throw std::invalid_argument("--later-splits requires --retain 1");
    if (seen.count("--retry-wait") && !c.retain)
        throw std::invalid_argument("--retry-wait requires --retain 1");
    if (seen.count("--switch-cost") && c.later_splits.empty())
        throw std::invalid_argument("--switch-cost requires layout controls");
    if (c.capacity>=0 && !c.retain)
        throw std::invalid_argument("capacity requires --retain 1");
    if (c.snapshot_extra >= 0 && !c.check_store)
        throw std::invalid_argument("--snapshot-extra needs --check-store 1 or 2");
    if (c.check_store && !c.resume)
        throw std::invalid_argument("--check-store needs --resume 1");
    if (c.watch_address && !c.resume)
        throw std::invalid_argument("--watch-address needs --resume 1");
    if (c.watch_store && !c.resume)
        throw std::invalid_argument("--watch-store needs --resume 1");
    if (c.audit_output && !(c.replace && c.trace))
        throw std::invalid_argument("output audit requires --replace 1 --trace 1");
#ifdef ARRAYSCOPE_FLIGHT
    if (!c.resume || !c.trace)
        throw std::invalid_argument("flight requires --resume 1 --trace 1");
    if (c.check_inputs && (c.return_path.empty() || c.reset_at<0 || c.credits!=1 ||
                           c.order!="snake" || c.stage || c.recycle || c.split_words))
        throw std::invalid_argument("--check-inputs needs unstaged single-credit snake returns and --reset-at without splits or recycling");
    if (c.latency_cut2>=0 && (c.latency_cut<0 || c.latency_cut2<=c.latency_cut ||
                             c.latency_shift2>=int(c.latency.size())))
        throw std::invalid_argument("--latency-step2 needs an earlier --latency-step and shift below period");
    if (c.latency_cut>=0 && c.credits!=1)
        throw std::invalid_argument("--latency-step needs one credit");
    if (c.latency_cut>=0 && c.latency_shift>=int(c.latency.size()))
        throw std::invalid_argument("--latency-step requires --latency and a shift below its period");
    if (seen.count("--lookup-gap") && seen.count("--lookup-gaps"))
        throw std::invalid_argument("choose one lookup timing option");
    if ((seen.count("--lookup-gap") || seen.count("--lookup-gaps")) && !c.launch_dag && c.start_mask<0)
        throw std::invalid_argument("lookup timing requires --launch-dag or --start-mask");
    if (c.register_read && !c.read_bypass)
        throw std::invalid_argument("--register-read needs --read-bypass 1");
    if (c.read_bypass && (c.start_mask<0 || !c.decision_delay ||
                          (c.read_ready!="10" && c.read_ready!="01")))
        throw std::invalid_argument("--read-bypass needs a start mask, positive decision delay and alternating read READY");
    if (seen.count("--learn-delay") && c.learn_phase.empty())
        throw std::invalid_argument("--learn-delay requires --learn-phase");
    if (!c.learn_phase.empty() && c.avoid_phase<0)
        throw std::invalid_argument("--learn-phase requires --avoid-phase");
    if (c.avoid_phase>=0 && !seen.count("--response-resets"))
        throw std::invalid_argument("--avoid-phase requires --response-resets");
    if (seen.count("--register-free") && !seen.count("--response-resets"))
        throw std::invalid_argument("--register-free requires --response-resets");
    if (seen.count("--response-resets")) {
        if (c.launch_resets.size()!=2 || c.refill_after.empty() || !c.trace_retirement ||
            c.return_path!="tagged")
            throw std::invalid_argument("--response-resets needs two clocks, --refill-after first|all, tagged returns and --trace-retirement 1");
    } else if (!c.refill_after.empty())
        throw std::invalid_argument("--refill-after requires --response-resets");
    if (c.trace_retirement && !c.response_reset)
        throw std::invalid_argument("--trace-retirement requires --response-reset");
    if (c.response_reset && (c.start_mask<0 || c.check_inputs!=3))
        throw std::invalid_argument("--response-reset requires --start-mask and --check-inputs 3");
    if (!c.launch_resets.empty() && c.start_mask<0)
        throw std::invalid_argument(c.panel_resets ? "--panel-resets requires --start-mask" :
                                                     "--launch-resets requires --start-mask");
    if (c.start_mask>=0) {
        if (seen.count("--sample-ready") || !c.launch_tree.empty() || c.valid_only || c.scripted)
            throw std::invalid_argument("--start-mask requires sole control of visible periodic READY");
        for (int node=1; node<7; ++node)
            if ((c.start_mask & (1<<node)) && !(c.start_mask & (1<<((node-1)/2))))
                throw std::invalid_argument("unreachable start mask bit");
    }
    if (c.launch_rom && c.valid_only)
        throw std::invalid_argument("binary launch ROM requires visible idle READY");
    if (!c.launch_tree.empty() && (seen.count("--sample-ready") || c.scripted))
        throw std::invalid_argument("launch tree controls observation length and requires periodic ports");
    if ((c.start_mask>=0 || c.sample_ready || c.decision_delay || c.valid_only || !c.launch_tree.empty()) &&
        (!c.check_inputs || !c.replace || c.reset_at!=0 || c.retain ||
                           c.tags || c.response.empty() || c.check_advance))
        throw std::invalid_argument("--sample-ready requires a monitored replacement at clock zero with responses and no advance checker");
    if (c.skip_final_prefetch && (c.check_advance!=3 || !c.stage))
        throw std::invalid_argument("--skip-final-prefetch needs --check-advance 3 and positive stage");
#endif
#ifdef ARRAYSCOPE_STREAM_PINS
    const std::set<std::string> supported{
        "--output-port","--producer-banks","--reader-start","--reader-width","--reader-ready",
        "--retain","--pack-ahead","--bank-timing","--pack-banks","--pack-ports","--replace","--commit-ready","--commit-mode","--pin-bus","--stream-pins","--resume","--trace","--inspect","--tap","--reset-at",
        "--read-ready","--write-ready","--size","--order","--stalls","--cache",
        "--bandwidth","--stage"
    };
    for (const auto& key : seen)
        if (!supported.count(key)) throw std::invalid_argument("unsupported pin option "+key);
    if (c.pack_ahead && c.bank_timing!=Config::BankTiming::Pipeline)
        throw std::invalid_argument("--pack-ahead needs --bank-timing pipeline");
    if (seen.count("--bank-timing") && c.pack_banks.empty())
        throw std::invalid_argument("--bank-timing needs --pack-banks");
    if (!c.pack_banks.empty() && !seen.count("--pack-ports"))
        throw std::invalid_argument("--pack-banks needs --pack-ports");
    if (seen.count("--pack-ports") && !c.replace)
        throw std::invalid_argument("--pack-ports needs --replace 1");
    if ((seen.count("--reader-width") || seen.count("--reader-ready")) && c.reader_start<0)
        throw std::invalid_argument("reader options need --reader-start");
    if (seen.count("--output-port") && !c.producer_banks)
        throw std::invalid_argument("--output-port needs --producer-banks");
    if (c.reader_start>=0 && !c.retain)
        throw std::invalid_argument("--reader-start needs --retain 1");
    if (c.commit_probe && !c.replace)
        throw std::invalid_argument("--commit-mode needs --replace 1");
    if (c.fair_bus && !c.replace)
        throw std::invalid_argument("--pin-bus fair needs --replace 1");
    if (c.replace && !c.pin_bus)
        throw std::invalid_argument("replacement pin capture requires --pin-bus");
    // Capture actual sink writes alongside both channels for both generations.
    if (c.replace) c.audit_output = true;
    if (c.tile_pins==TilePins::Direct || !c.resume || !c.trace)
        throw std::invalid_argument("use --stream-pins clear or carry with --resume 1 --trace 1");
#endif
    if (c.tap && !c.inspect)
        throw std::invalid_argument("input tap requires --inspect 1");
    if (c.inspect && !(c.resume && c.trace))
        throw std::invalid_argument("inspection requires --resume 1 --trace 1");
    return c;
}

Problem read_problem() {
    std::string s;
    auto next = [&](int low, int high, const char* field) {
        if (!(std::cin >> s)) throw std::invalid_argument(std::string("missing ")+field);
        return number(s,low,high,field);
    };
    auto matrix = [&](int rows, int cols, const char* field) {
        Matrix x(rows, std::vector<int>(cols));
        for (auto& row : x)
            for (auto& v : row) v = next(-128,127,field);
        return x;
    };
    int m = next(1,128,"M"), k = next(1,128,"K"), n = next(1,128,"N");
    Problem p{m,k,n,matrix(m,k,"A"),matrix(k,n,"B")};
    return p;
}

void print_matrix(const Matrix& a) {
    cout << '[';
    for (const auto& row : a) {
        if (&row != &a.front()) cout << ',';
        cout << '[';
        for (std::size_t j=0; j<row.size(); ++j) cout << (j ? "," : "") << row[j];
        cout << ']';
    }
    cout << ']';
}

void frame(int cycle, const char* phase, int tile, int step, const Mesh* mesh, int slots) {
    if (cycle) cout << ',';
    cout << R"({"cycle":)" << cycle << R"(,"phase":")" << phase << R"(","tile":)" << tile
         << R"(,"step":)" << step << R"(,"cells":[)";
    for (int i=0; i<slots; ++i) {
        if (i) cout << ',';
        if (!mesh || mesh->cells()[i].east.q < 0) { cout << "null"; continue; }
        const auto& cell = mesh->cells()[i];
        cout << '[' << cell.east.q << ',' << cell.east.value << ',' << cell.south.value
             << ',' << cell.sum << ']';
    }
    cout << "]}";
}

void run(const Config& cfg, const Problem& p, const Problem* replacement, const Problem* update,
         const std::vector<Problem>& retries) {
    if (cfg.resume) {
        Config base = cfg;
        base.stage = 0;
        base.trace = false;
        Plan route = schedule(p,base);
        Stream stream(p,cfg,route);
        Matrix out = cfg.tags ? stream.series(retries) : stream.run(replacement,update);
#ifdef ARRAYSCOPE_STREAM_PINS
        if (cfg.reader_start>=0) stream.finish_reader();
#endif
        stream.report(cout);
#ifdef ARRAYSCOPE_FLIGHT
        if (cfg.launch_choice)
            cout << R"(,"launch_choice":")" << cfg.launch_choice << '"';
#endif
        if (cfg.retain) {
            cout << R"(,"initial":)";
            print_matrix(stream.initial());
#ifdef ARRAYSCOPE_STREAM_PINS
            cout << R"(,"snapshots":[)";
            const auto& runs = stream.snapshots();
            for (const auto& r : runs) {
                if (&r != &runs.front()) cout << ',';
                cout << '[' << r.start << ',' << r.generation << ',';
                print_matrix(r.value);
                cout << ']';
            }
            cout << ']';
#endif
        }
        cout << R"(,"c":)";
        print_matrix(out);
        cout << "}\n";
        return;
    }
    Plan plan = schedule(p,cfg);
    cout << std::boolalpha << R"({"m":)" << p.m << R"(,"k":)" << p.k << R"(,"n":)" << p.n
         << R"(,"size":)" << cfg.size << R"(,"order":")" << cfg.order
         << R"(","cache":)" << cfg.cache << R"(,"bandwidth":)" << cfg.bandwidth
         << R"(,"stalls":)" << cfg.stalls << R"(,"tiles":[)";
    for (const auto& t : plan.tiles) {
        if (t.begin) cout << ',';
        cout << R"({"i":)" << t.i << R"(,"j":)" << t.j << R"(,"h":)" << t.h << R"(,"w":)" << t.w
             << R"(,"a_hit":)" << t.a_hit << R"(,"b_hit":)" << t.b_hit
             << R"(,"begin":)" << t.begin << R"(,"end":)" << t.end << '}';
    }
    cout << R"(],"trace":[)";
    auto out = execute(p,cfg,plan,[&](int tick, const char* phase, int id, int step, const Mesh* m) {
        frame(tick,phase,id,step,m,cfg.size*cfg.size);
    });
    const auto& s = plan.stats;
    cout << R"(],"stats":{"cycles":)" << s.cycles << R"(,"compute":)" << s.compute
         << R"(,"stall":)" << s.stall << R"(,"load":)" << s.load << R"(,"store":)" << s.store
         << R"(,"macs":)" << s.macs << R"(,"hits":)" << s.hits << R"(,"misses":)" << s.misses
         << R"(,"read_bytes":)" << s.read_bytes << R"(,"write_bytes":)" << s.write_bytes << '}';
    if (cfg.stage) {
        cout << R"(,"stage":)" << cfg.stage << R"(,"peak_bytes":)" << s.peak
             << R"(,"hidden":)" << s.hidden << R"(,"transfers":[)";
        for (const auto& x : plan.transfers) {
            if (&x != &plan.transfers.front()) cout << ',';
            cout << R"({"begin":)" << x.begin << R"(,"end":)" << x.end
                 << R"(,"tile":)" << x.tile << R"(,"panel":")" << x.panel
                 << R"(","bytes":)" << x.bytes << R"(,"early":)" << x.early << '}';
        }
        cout << ']';
    }
    cout << R"(,"a":)"; print_matrix(p.a);
    cout << R"(,"b":)"; print_matrix(p.b);
    cout << R"(,"c":)"; print_matrix(out);
    cout << "}\n";
}

int main(int argc, char** argv) {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    try {
        auto cfg = options(argc,argv);
        Problem first = read_problem(), update{}, second{};
        if (cfg.retain) update = read_problem();
        std::vector<Problem> retries;
        if (cfg.tags) {
            for (std::size_t i=0;i<cfg.resets.size();++i) retries.push_back(read_problem());
        } else if (cfg.replace) second = read_problem();
        if (cfg.scripted) {
            auto base = cfg;
            base.stage = 0;
            base.trace = false;
            const auto stats = schedule(first,base).stats;
            auto delays = [](int count, std::vector<int>& dest) {
                std::string token;
                for (int i=0; i<count; ++i) {
                    if (!(std::cin >> token)) throw std::invalid_argument("missing beat delay");
                    dest.push_back(number(token,0,63,"beat delay"));
                }
            };
            delays(stats.load,cfg.read_waits);
            delays(stats.store,cfg.write_waits);
        }
        std::string extra;
        if (std::cin >> extra) throw std::invalid_argument("unexpected trailing input");
#ifdef ARRAYSCOPE_FLIGHT
        if (!cfg.launch_tree.empty()) {
            // Dry-run only the idle prefix to choose the job dimensions
            // before allocating its mesh. Stream replays these same clocks.
            auto choose = [&](auto controller) {
                int clock = 1, last_read = 0;
                std::string history;
                for (;;) {
                    try {
                        if (char choice = controller.action()) return choice;
                    } catch (const std::invalid_argument& error) {
                        if (!cfg.launch_dag || history.empty()) throw;
                        throw std::invalid_argument(std::string(error.what())+" "+history+
                            " at clock "+std::to_string(last_read));
                    }
                    char bit = cfg.valid_only ? 'x' :
                        cfg.response_ready[clock%cfg.response_ready.size()];
                    controller.observe(bit);
                    history.push_back(bit);
                    ++cfg.sample_ready;
                    last_read = clock;
                    clock += 1+cfg.wait_after(cfg.sample_ready);
                }
            };
            cfg.launch_choice = cfg.launch_dag ? choose(LaunchDag(cfg.launch_tree)) :
                                cfg.launch_rom ? choose(LaunchRom(cfg.launch_tree,cfg.dense_rom))
                                                : choose(LaunchTree(cfg.launch_tree,cfg.valid_only));
            const Problem& job=cfg.launch_choice=='R' ? first : second;
            run(cfg,job,&job,nullptr,retries);
            return 0;
        }
#endif
        run(cfg, first, cfg.replace && !cfg.tags ? &second : nullptr, cfg.retain ? &update : nullptr, retries);
        return 0;
    } catch (const std::invalid_argument& e) {
        std::cerr << "Input error: " << e.what() << '\n';
        return 2;
    } catch (const std::exception& e) {
        std::cerr << "Internal error: " << e.what() << '\n';
        return 1;
    }
}
