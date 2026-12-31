#include <algorithm>
#include <cctype>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

using Counts = std::unordered_map<std::string, int>;
struct Document { std::string id; Counts counts; std::size_t length{}; };
struct Hit { std::string id; double score; std::size_t matched; };

static std::vector<std::string> tokens(const std::string& s) {
    std::vector<std::string> out;
    std::string word;
    const auto emit = [&] { if (!word.empty()) { out.push_back(word); word.clear(); } };
    for (unsigned char c : s) {
        if (std::isalnum(c)) word += static_cast<char>(std::tolower(c));
        else emit();
    }
    emit();
    return out;
}
static std::vector<Document> read_docs(const std::string& path) {
    std::ifstream in(path);
    if (!in) throw std::runtime_error("cannot open corpus");
    std::unordered_set<std::string> ids;
    std::vector<Document> docs;
    for (std::string line; std::getline(in, line);) {
        if (line.empty()) continue;
        const auto tab = line.find('\t');
        if (tab == std::string::npos || tab == 0 || !ids.insert(line.substr(0,tab)).second)
            throw std::runtime_error("invalid or duplicate corpus id");
        Document doc{line.substr(0,tab), {}, 0};
        for (const auto& token : tokens(line.substr(tab + 1))) {
            ++doc.counts[token]; ++doc.length;
        }
        docs.push_back(std::move(doc));
    }
    return docs;
}
static std::vector<Hit> rank(const std::vector<Document>& docs, const std::string& query) {
    const auto query_words = tokens(query);
    std::unordered_set<std::string> unique(query_words.begin(), query_words.end());
    static const std::unordered_set<std::string> stop = {"a","an","the","what","why","when","how","which",
        "for","of","and","or","is","was","were","be","to","in","on","at","by","please","can","me","show","did"};
    for (const auto& s : stop) unique.erase(s);
    std::vector<std::string> terms(unique.begin(), unique.end());
    std::sort(terms.begin(),terms.end());
    if (docs.empty() || terms.empty()) return {};
    double total = 0.0;
    Counts df;
    for (const auto& doc : docs) {
        total += static_cast<double>(doc.length);
        for (const auto& [term,tf] : doc.counts) { (void)tf; ++df[term]; }
    }
    const double avg = std::max(1.0,total / docs.size());
    constexpr double k1 = 1.2, b = .75;
    std::vector<Hit> hits;
    for (const auto& doc : docs) {
        double score = 0;
        std::size_t matched = 0;
        for (const auto& term : terms) {
            const auto found = doc.counts.find(term);
            if (found == doc.counts.end()) continue;
            ++matched;
            const double tf = found->second, freq = df.at(term);
            const double idf = std::log1p((docs.size() - freq + .5) / (freq + .5));
            score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * doc.length / avg));
        }
        if (matched > 0) {
            score *= .65 + .35 * static_cast<double>(matched)/terms.size();
            hits.push_back({doc.id, score, matched});
        }
    }
    std::sort(hits.begin(), hits.end(), [](const Hit& a,const Hit& b){
        if (a.score != b.score) return a.score > b.score;
        return a.id < b.id;
    });
    return hits;
}
int main(int argc, char** argv) {
    try {
        if (argc != 4) throw std::runtime_error("usage: evidence_core corpus.tsv query k");
        std::size_t consumed = 0;
        int k = std::stoi(argv[3], &consumed);
        if (consumed != std::string(argv[3]).size() || k < 1 || k > 50)
            throw std::runtime_error("k must be 1..50");
        auto hits = rank(read_docs(argv[1]), argv[2]);
        for (std::size_t i = 0; i < hits.size() && i < static_cast<std::size_t>(k); ++i)
            std::cout << hits[i].id << '\t' << std::setprecision(10) << hits[i].score << '\t' << hits[i].matched << '\n';
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 2; }
    return 0;
}
