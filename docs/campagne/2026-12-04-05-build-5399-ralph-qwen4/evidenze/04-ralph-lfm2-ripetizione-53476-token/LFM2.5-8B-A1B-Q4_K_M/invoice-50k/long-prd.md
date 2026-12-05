Background repository sources for context only. Do not edit them. The real task follows after END BACKGROUND.
FILE examples/server/server-common.cpp
#include "server-common.h"

#include <algorithm>
#include <cstdio>

using raw_buffer = std::vector<uint8_t>;


server_grammar_trigger::server_grammar_trigger(const json& in) {
    value.type = (common_grammar_trigger_type)in.at("type").get<int>();
    value.value = in.at("value").get<std::string>();
    if (value.type == COMMON_GRAMMAR_TRIGGER_TYPE_TOKEN) {
        value.token = (llama_token)in.at("token").get<int>();
    }
}

json server_grammar_trigger::to_json() const {
    json out{
        {"type", (int)value.type},
        {"value", value.value},
    };
    if (value.type == COMMON_GRAMMAR_TRIGGER_TYPE_TOKEN) {
        out["token"] = (int)value.token;
    }
    return out;
}


void server_log(const char* level, const char* function, int line, const char* message, const json& extra) {
    std::stringstream ss_tid;
    ss_tid << std::this_thread::get_id();
    json log = json{
        {"tid",       ss_tid.str()},
        {"timestamp", time(nullptr)},
    };

    std::string out;
    if (server_log_json) {
        log.merge_patch({
            {"level",    level},
            {"function", function},
            {"line",     line},
            {"msg",      message},
            });

        if (!extra.empty()) {
            log.merge_patch(extra);
        }

        out = log.dump(-1, ' ', false, json::error_handler_t::replace);
    }
    else {
        char buf[1024];
        snprintf(buf, 1024, "%4s [%24s] %s", level, function, message);

        if (!extra.empty()) {
            log.merge_patch(extra);
        }
        std::stringstream ss;
        ss << buf << " |";
        for (const auto& el : log.items())
        {
            const std::string value = el.value().dump(-1, ' ', false, json::error_handler_t::replace);
            ss << " " << el.key() << "=" << value;
        }

        out = ss.str();
    }
    printf("%s\n", out.c_str());
    fflush(stdout);

    // Mirror to --log-file when explicitly set (see log_target_changed()).
    if (log_target_changed()) {
        FILE * tgt = LOG_TARGET;
        if (tgt != nullptr && tgt != stdout && tgt != stderr) {
            fprintf(tgt, "%s\n", out.c_str());
            fflush(tgt);
        }
    }
}

//
// chat template utils
//


bool is_base64(uint8_t c) {
    return (isalnum(c) || (c == '+') || (c == '/'));
}

std::vector<uint8_t> base64_decode(const std::string& encoded_string) {
    int i = 0;
    int j = 0;
    int in_ = 0;

    int in_len = encoded_string.size();

    uint8_t char_array_4[4];
    uint8_t char_array_3[3];

    std::vector<uint8_t> ret;

    while (in_len-- && (encoded_string[in_] != '=') && is_base64(encoded_string[in_])) {
        char_array_4[i++] = encoded_string[in_]; in_++;
        if (i == 4) {
            for (i = 0; i < 4; i++) {
                char_array_4[i] = base64_chars.find(char_array_4[i]);
            }

            char_array_3[0] = ((char_array_4[0]) << 2) + ((char_array_4[1] & 0x30) >> 4);
            char_array_3[1] = ((char_array_4[1] & 0xf) << 4) + ((char_array_4[2] & 0x3c) >> 2);
            char_array_3[2] = ((char_array_4[2] & 0x3) << 6) + char_array_4[3];

            for (i = 0; (i < 3); i++) {
                ret.push_back(char_array_3[i]);
            }

            i = 0;
        }
    }

    if (i) {
        for (j = i; j < 4; j++) {
            char_array_4[j] = 0;
        }

        for (j = 0; j < 4; j++) {
            char_array_4[j] = base64_chars.find(char_array_4[j]);
        }

        char_array_3[0] = ((char_array_4[0]) << 2) + ((char_array_4[1] & 0x30) >> 4);
        char_array_3[1] = ((char_array_4[1] & 0xf) << 4) + ((char_array_4[2] & 0x3c) >> 2);
        char_array_3[2] = ((char_array_4[2] & 0x3) << 6) + char_array_4[3];

        for (j = 0; j < i - 1; j++) {
            ret.push_back(char_array_3[j]);
        }
    }

    return ret;
}

//
// random string / id
//

std::string random_string() {
    static const std::string str("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz");

    std::random_device rd;
    std::mt19937 generator(rd());

    std::string result(32, ' ');

    for (int i = 0; i < 32; ++i) {
        result[i] = str[generator() % str.size()];
    }

    return result;
}

std::string gen_chatcmplid() {
    std::stringstream chatcmplid;
    chatcmplid << "chatcmpl-" << random_string();

    return chatcmplid.str();
}

std::string gen_tool_call_id() {
    return random_string();
}

const char * get_media_marker() {
    static const std::string marker = []() {
        // allow user to pin a reproducible marker via env var
        const char * env = getenv("LLAMA_MEDIA_MARKER");
        if (env && env[0] != '\0') {
            return std::string(env);
        }
        return std::string("<__media_") + random_string() + "__>";
    }();
    return marker.c_str();
}

//
// other common utils
//
float get_slot_similarity(size_t lcp, size_t prompt_length, size_t cache_length) {
    float sim = float(lcp) * 2 / (prompt_length + cache_length);
    return sim;
}

size_t common_part(const std::vector<llama_token>& a, const std::vector<llama_token>& b) {
    size_t i;
    for (i = 0; i < a.size() && i < b.size() && a[i] == b[i]; i++) {}

    return i;
}

size_t common_part(const std::string& a, const std::string& b) {
    size_t i;
    for (i = 0; i < a.size() && i < b.size() && a[i] == b[i]; i++) {}

    return i;
}

// return the last index of character that can form a valid string
// if the last character is potentially cut in half, return the index before the cut
// if validate_utf8(text) == text.size(), then the whole text is valid utf8
size_t validate_utf8(const std::string& text) {
    size_t len = text.size();
    if (len == 0) return 0;

    // Check the last few bytes to see if a multi-byte character is cut off
    for (size_t i = 1; i <= 4 && i <= len; ++i) {
        unsigned char c = text[len - i];
        // Check for start of a multi-byte sequence from the end
        if ((c & 0xE0) == 0xC0) {
            // 2-byte character start: 110xxxxx
            // Needs at least 2 bytes
            if (i < 2) return len - i;
        }
        else if ((c & 0xF0) == 0xE0) {
            // 3-byte character start: 1110xxxx
            // Needs at least 3 bytes
            if (i < 3) return len - i;
        }
        else if ((c & 0xF8) == 0xF0) {
            // 4-byte character start: 11110xxx
            // Needs at least 4 bytes
            if (i < 4) return len - i;
        }
    }

    // If no cut-off multi-byte character is found, return full length
    return len;
}

// TODO: reuse common_token_to_piece
template <class Iter>
static std::string tokens_to_str(llama_context* ctx, Iter begin, Iter end) {
    std::string ret;
    for (; begin != end; ++begin) {
        ret += common_token_to_piece(ctx, *begin);
    }

    return ret;
}

std::string tokens_to_str(llama_context* ctx, const llama_tokens& tokens) {
    return tokens_to_str(ctx, tokens.begin(), tokens.end());
}

// format incomplete utf-8 multibyte character for output
 std::string tokens_to_output_formatted_string(const llama_context* ctx, const llama_token token) {
    std::string out = token == -1 ? "" : common_token_to_piece(ctx, token);

    // if the size is 1 and first bit is 1, meaning it's a partial character
    //   (size > 1 meaning it's already a known token)
    if (out.size() == 1 && (out[0] & 0x80) == 0x80) {
        std::stringstream ss;
        ss << std::hex << (out[0] & 0xff);
        std::string res(ss.str());
        out = "byte: \\x" + res;
    }

    return out;
}


common_prefix common_prefix_add(const common_prefix& a, const common_prefix& b) {
    common_prefix prefix;
    prefix.first = a.first + b.first;
    prefix.second = a.second + b.second;
    return prefix;
}

common_prefix find_common_string_prefix(const std::string& a_str, const std::string& b_str, const std::set<char>& ignore_set) {
    size_t i = 0;
    size_t j = 0;
    while (i < a_str.size() && j < b_str.size()) {
        auto a_chr = a_str[i];
        auto b_chr = b_str[j];
        if (a_chr == b_chr) {
            ++i;
            ++j;
        }
        else if (ignore_set.count(a_chr) && ignore_set.count(b_chr)) {
            ++i;
            ++j;
        }
        else if (ignore_set.count(a_chr)) {
            ++i;
        }
        else if (ignore_set.count(b_chr)) {
            ++j;
        }
        else {
            break;
        }
    }
    common_prefix string_prefix;
    string_prefix.first = i;
    string_prefix.second = j;
    return string_prefix;
}

size_t find_n_tokens_from_string(const llama_context* ctx, const llama_tokens& a, const size_t max_size, size_t start,
    std::vector<size_t>& map) {
    size_t n = 0;
    size_t string_len = 0;
    std::string str;
    auto model = llama_get_model(ctx);
    for (n = start; n < a.size(); ++n) {
        str = llama_token_to_piece(model, a[n], true);
        string_len = string_len + str.size();
        if (string_len <= max_size) {
            map.push_back(string_len);
        }
        else {
            break;
        }
    }
    return map.size();
}

std::string remove_with_set(std::string str, const std::set<char>& chars_to_remove) {
    str.erase(std::remove_if(str.begin(), str.end(),
        [&chars_to_remove](char c) { return chars_to_remove.find(c) != chars_to_remove.end(); }),
        str.end());
    return str;
}

common_prefix find_largest_common_number(const std::vector<size_t>& a_list, const std::vector<size_t>& b_list) {
    common_prefix token_prefix;
    token_prefix.first = 0;
    token_prefix.second = 0;
    int i = a_list.size() - 1; // start from end of a
    int j = b_list.size() - 1; // start from end of b
    if (i < 0 || j < 0) {
        return token_prefix;
    }
    while (i >= 0 && j >= 0) {
        if (a_list[i] == b_list[j]) {
            // found largest common value
            token_prefix.first = (size_t)i + 1;
            token_prefix.second = (size_t)j + 1;
            break;
        }
        else if (a_list[i] > b_list[j]) {
            --i;
        }
        else {
            --j;
        }
    }
    return token_prefix;
}

size_t find_n_tokens_from_string_with_ignore(const llama_context* ctx, const llama_tokens& a, const size_t max_size, size_t start, const std::set<char>& ignore_set,
    std::vector<size_t>& map) {
    bool use_ignore = ignore_set.size() > 0;
    size_t n = 0;
    size_t string_len = 0;
    size_t string_len_ignore = 0;
    std::string str;
    std::string str_ignore;
    auto model = llama_get_model(ctx);
    for (n = start; n < a.size(); ++n) {
        str = llama_token_to_piece(model, a[n], true);
        string_len = string_len + str.size();
        if (use_ignore) {
            str_ignore = remove_with_set(str, ignore_set);
        }
        else {
            str_ignore = str;
        }
        string_len_ignore = string_len_ignore + str_ignore.size();
        if (string_len <= max_size) {
            map.push_back(string_len_ignore);
        }
        else {
            break;
        }
    }
    return map.size();
}

common_prefix find_common_text_token_prefix(const llama_context* ctx, const llama_tokens& a, const llama_tokens& b,
    size_t start, bool exact) {
    common_prefix token_prefix;
    if (a.size() <= start || b.size() <= start) {
        return token_prefix;
    }
    std::set<char> ignore_set = { ' ', '\t', '\n' ,'\r' };

    llama_tokens a_sub(a.begin() + start, a.end());
    llama_tokens b_sub(b.begin() + start, b.end());

    std::string a_str = common_detokenize(ctx, a_sub, true);
    std::string b_str = common_detokenize(ctx, b_sub, true);
    common_prefix string_prefix;

    std::vector<size_t> a_list;
    std::vector<size_t> b_list;

    if (exact) {
        // Piece concatenation keeps the leading space that common_detokenize() strips.
        std::string a_exact;
        std::string b_exact;
        for (auto t : a_sub) a_exact += common_token_to_piece(ctx, t, true);
        for (auto t : b_sub) b_exact += common_token_to_piece(ctx, t, true);
        const size_t lcp = common_part(a_exact, b_exact);
        string_prefix.first = lcp;
        string_prefix.second = lcp;
        find_n_tokens_from_string(ctx, a_sub, string_prefix.first, 0, a_list);
        find_n_tokens_from_string(ctx, b_sub, string_prefix.second, 0, b_list);
    }
    else {
        string_prefix = find_common_string_prefix(a_str, b_str, ignore_set);
        token_prefix.first = find_n_tokens_from_string_with_ignore(ctx, a_sub, string_prefix.first, 0, ignore_set, a_list);
        token_prefix.second = find_n_tokens_from_string_with_ignore(ctx, b_sub, string_prefix.second, 0, ignore_set, b_list);
    }

    token_prefix = find_largest_common_number(a_list, b_list);
    return token_prefix;
}



json completion_token_output::to_json(bool post_sampling_probs) const {
    json probs_for_token = json::array();
    for (const auto& p : probs) {
        std::string txt(p.txt);
        txt.resize(validate_utf8(txt));
        probs_for_token.push_back(json{
            {"id",      p.tok},
            {"token",   txt},
            {"bytes",   str_to_bytes(p.txt)},
            {
                post_sampling_probs ? "prob" : "logprob",
                post_sampling_probs ? p.prob : logarithm(p.prob)
            },
            });
    }
    return probs_for_token;
}

 float completion_token_output::logarithm(float x) {
    // nlohmann::json converts -inf to null, so we need to prevent that
    return x == 0.0f ? std::numeric_limits<float>::lowest() : std::log(x);
}

std::vector<unsigned char> completion_token_output::str_to_bytes(const std::string& str) {
    std::vector<unsigned char> bytes;
    for (unsigned char c : str) {
        bytes.push_back(c);
    }
    return bytes;
}


json completion_token_output::probs_vector_to_json(const std::vector<completion_token_output>& probs, bool post_sampling_probs) {
    json out = json::array();
    for (const auto& p : probs) {
        std::string txt(p.text_to_send);
        txt.resize(validate_utf8(txt));
        out.push_back(json{
            {"id",           p.tok},
            {"token",        txt},
            {"bytes",        str_to_bytes(p.text_to_send)},
            {
                post_sampling_probs ? "prob" : "logprob",
                post_sampling_probs ? p.prob : logarithm(p.prob)
            },
            {
                post_sampling_probs ? "top_probs" : "top_logprobs",
                p.to_json(post_sampling_probs)
            },
            });
    }
    return out;
}


// convert a vector of completion_token_output to json
json probs_vector_to_json(const llama_context* ctx, const std::vector<completion_token_output>& probs) {
    json out = json::array();

    for (const auto& prob : probs) {
        json probs_for_token = json::array();

        for (const auto& p : prob.probs) {
            const std::string tok_str = tokens_to_output_formatted_string(ctx, p.tok);
            probs_for_token.push_back(json{
                {"tok_str", tok_str},
                {"prob",    p.prob},
                });
        }

        const std::string tok_str = tokens_to_output_formatted_string(ctx, prob.tok);
        out.push_back(json{
            {"content", tok_str},
            {"probs",   probs_for_token},
            });
    }

    return out;
}


// note: if data is a json array, it will be sent as multiple events, one per item
bool server_sent_event(httplib::DataSink& sink, const json& data) {
    static auto send_single = [](httplib::DataSink& sink, const json& data) -> bool {
        const std::string str =
            "data: " +
            data.dump(-1, ' ', false, json::error_handler_t::replace) +
            "\n\n"; // required by RFC 8895 - A message is terminated by a blank line (two line terminators in a row).

        LOG_DBG("data stream, to_send: %s", str.c_str());
        return sink.write(str.c_str(), str.size());
    };

    if (data.is_array()) {
        for (const auto& item : data) {
            if (!send_single(sink, item)) {
                return false;
            }
        }
    }
    else {
        return send_single(sink, data);
    }

    return true;
}

bool server_sent_oai_resp_event(httplib::DataSink& sink, const json& data) {
    static auto send_single = [](httplib::DataSink& sink, const json& data) -> bool {
        const std::string str =
            "event: " + data.at("event").get<std::string>() + "\n" +
            "data: " + data.at("data").dump(-1, ' ', false, json::error_handler_t::replace) + "\n\n";

        LOG_DBG("data stream, to_send: %s", str.c_str());
        return sink.write(str.c_str(), str.size());
    };

    if (data.is_array()) {
        for (const auto& item : data) {
            if (!send_single(sink, item)) {
                return false;
            }
        }
    }
    else {
        return send_single(sink, data);
    }

    return true;
}

bool server_sent_anthropic_event(httplib::DataSink& sink, const json& data) {
    static auto send_single = [](httplib::DataSink& sink, const json& data) -> bool {
        const std::string str =
            (data.contains("event") && data.contains("data")) ?
            ("event: " + data.at("event").get<std::string>() + "\n" +
                "data: " + data.at("data").dump(-1, ' ', false, json::error_handler_t::replace) + "\n\n") :
            ("data: " + data.at("data").dump(-1, ' ', false, json::error_handler_t::replace) + "\n\n");

        LOG_DBG("data stream, to_send: %s", str.c_str());
        return sink.write(str.c_str(), str.size());
    };

    if (data.is_array()) {
        for (const auto& item : data) {
            if (!send_single(sink, item)) {
                return false;
            }
        }
    }
    else {
        return send_single(sink, data);
    }

    return true;
}

//
// OAI utils
//
// used by /completions endpoint
json oaicompat_chat_params_parse(const json& body) {
    json llama_params;

    if (!body.contains("prompt")) {
        throw std::runtime_error("\"prompt\" is required");
    }

    // Handle "stop" field
    if (body.contains("stop") && body.at("stop").is_string()) {
        llama_params["stop"] = json::array({ body.at("stop").get<std::string>() });
    }
    else {
        llama_params["stop"] = json_value(body, "stop", json::array());
    }

    // Handle "n" field
    int n_choices = json_value(body, "n", 1);
    if (n_choices != 1) {
        throw std::runtime_error("Only one completion choice is allowed");
    }

    // Handle "echo" field
    if (json_value(body, "echo", false)) {
        throw std::runtime_error("Only no echo is supported");
    }

    // Handle "logprobs" field
    int n_probs = json_value(body, "logprobs", 0);
    if (n_probs > 0) {
        llama_params["n_probs"] = n_probs;
    }

    // Params supported by OAI but unsupported by llama.cpp
    static const std::vector<std::string> unsupported_params{ "best_of", "suffix" };
    for (const auto& param : unsupported_params) {
        if (body.contains(param)) {
            throw std::runtime_error("Unsupported param: " + param);
        }
    }

    // Copy remaining properties to llama_params
    for (const auto& item : body.items()) {
        // Exception: if "n_predict" is present, we overwrite the value specified earlier by "max_tokens"
        if (!llama_params.contains(item.key()) || item.key() == "n_predict") {
            llama_params[item.key()] = item.value();
        }
    }

    return llama_params;
}


// used by /chat/completions endpoint
json oaicompat_chat_params_parse(
    json& body, /* openai api json semantics */
    const server_chat_params& opt,
    std::vector<raw_buffer>& out_files)
{
    json llama_params;

    llama_params["__oaicompat"] = true;
    auto tools = json_value(body, "tools", json());
    auto has_tools = tools.is_array() && !tools.empty();
    auto stream = json_value(body, "stream", false);
    auto tool_choice = json_value(body, "tool_choice", std::string("auto"));

    if (!opt.use_jinja) {
        if (has_tools) {
            throw std::runtime_error("tools param requires --jinja flag");
        }
        if (tool_choice != "auto") {
            throw std::runtime_error("tool_choice param requires --jinja flag");
        }
    }
    // Handle "stop" field
    if (body.contains("stop") && body.at("stop").is_string()) {
        llama_params["stop"] = json::array({ body.at("stop").get<std::string>() });
    }
    else {
        llama_params["stop"] = json_value(body, "stop", json::array());
    }

    auto json_schema = json_value(body, "json_schema", json());
    auto grammar = json_value(body, "grammar", std::string());
    if (!json_schema.is_null() && !grammar.empty()) {
        throw std::runtime_error("Cannot use both json_schema and grammar");
    }

    // Handle "response_format" field
    if (body.contains("response_format")) {
        json response_format = json_value(body, "response_format", json::object());
        std::string response_type = json_value(response_format, "type", std::string());
        if (response_type == "json_object") {
            json_schema = json_value(response_format, "schema", json::object());
        }
        else if (response_type == "json_schema") {
            auto schema_wrapper = json_value(response_format, "json_schema", json::object());
            json_schema = json_value(schema_wrapper, "schema", json::object());
        }
        else if (!response_type.empty() && response_type != "text") {
            throw std::invalid_argument("response_format type must be one of \"text\" or \"json_object\", but got: " + response_type);
        }
    }

    // get input files
    if (!body.contains("messages")) {
        throw std::runtime_error("'messages' is required");
    }
    json& messages = body.at("messages");
    if (!messages.is_array()) {
        throw std::runtime_error("Expected 'messages' to be an array");
    }
    for (auto& msg : messages) {
        std::string role = json_value(msg, "role", std::string());
        if (role != "assistant" && !msg.contains("content")) {
            throw std::runtime_error("All non-assistant messages must contain 'content'");
        }
        if (role == "assistant") {
            if (!msg.contains("content") && !msg.contains("tool_calls")) {
                throw std::runtime_error("Assistant message must contain either 'content' or 'tool_calls'!");
            }
            if (!msg.contains("content")) {
                continue; // avoid errors with no content
            }
        }
        json& content = msg.at("content");
        if (content.is_string() || content.is_null()) {
            continue;
        }

        if (!content.is_array()) {
            throw std::runtime_error("Expected 'content' to be a string or an array");
        }

        for (auto& p : content) {
            std::string type = json_value(p, "type", std::string());
            if (type == "image_url") {
                if (!opt.allow_image) {
                    throw std::runtime_error("image input is not supported - hint: if this is unexpected, you may need to provide the mmproj");
                }

                json image_url = json_value(p, "image_url", json::object());
                std::string url = json_value(image_url, "url", std::string());
                if (string_starts_with(url, "http")) {
                    // download remote image
                    // TODO @ngxson : maybe make these params configurable
                    common_remote_params params;
                    params.headers.push_back("User-Agent: ik_llama.cpp/");
                    params.max_size = 1024 * 1024 * 10; // 10MB
                    params.timeout = 10; // seconds
                    LOG_INFO("downloading image from '%s'\n", url.c_str());
                    auto res = common_remote_get_content(url, params);
                    if (200 <= res.first && res.first < 300) {
                        LOG_INFO("downloaded %ld bytes\n", res.second.size());
                        raw_buffer data;
                        data.insert(data.end(), res.second.begin(), res.second.end());
                        out_files.push_back(data);
                    }
                    else {
                        throw std::runtime_error("Failed to download image");
                    }

                }
                else {
                    // try to decode base64 image
                    std::vector<std::string> parts = string_split<std::string>(url, /*separator*/ ',');
                    if (parts.size() != 2) {
                        throw std::runtime_error("Invalid image_url.url value");
                    }
                    else if (!string_starts_with(parts[0], "data:image/")) {
                        throw std::runtime_error("Invalid image_url.url format: " + parts[0]);
                    }
                    else if (!string_ends_with(parts[0], "base64")) {
                        throw std::runtime_error("image_url.url must be base64 encoded");
                    }
                    else {
                        auto base64_data = parts[1];
                        auto decoded_data = base64_decode(base64_data);
                        out_files.push_back(decoded_data);
                    }
                }

                p["type"] = "media_marker";
                p["text"] = get_media_marker();
                p.erase("image_url");

            }
            else if (type == "input_audio") {
                if (!opt.allow_audio) {
                    throw std::runtime_error("audio input is not supported - hint: if this is unexpected, you may need to provide the mmproj");
                }

                json input_audio = json_value(p, "input_audio", json::object());
                std::string data = json_value(input_audio, "data", std::string());
                std::string format = json_value(input_audio, "format", std::string());
                // while we also support flac, we don't allow it here so we matches the OAI spec
                if (format != "wav" && format != "mp3") {
                    throw std::runtime_error("input_audio.format must be either 'wav' or 'mp3'");
                }
                auto decoded_data = base64_decode(data); // expected to be base64 encoded
                out_files.push_back(decoded_data);

                p["type"] = "media_marker";
                p["text"] = get_media_marker();
                p.erase("input_audio");

            }
            else if (type != "text") {
                throw std::runtime_error("unsupported content[].type");
            }
        }
    }

    common_chat_templates_inputs inputs;
    inputs.messages = common_chat_msgs_parse_oaicompat(messages);
    inputs.tools = common_chat_tools_parse_oaicompat(tools);
    inputs.tool_choice = common_chat_tool_choice_parse_oaicompat(tool_choice);
    inputs.json_schema = json_schema.is_null() ? "" : json_schema.dump();
    inputs.grammar = grammar;
    inputs.use_jinja = opt.use_jinja;
    inputs.parallel_tool_calls = json_value(body, "parallel_tool_calls", opt.parallel_tool_calls);
    inputs.add_generation_prompt = json_value(body, "add_generation_prompt", true);
    inputs.reasoning_format = opt.reasoning_format;
    if (body.contains("reasoning_format")) {
        inputs.reasoning_format = common_reasoning_format_from_name(body.at("reasoning_format").get<std::string>());
    }
    inputs.enable_thinking = opt.enable_thinking;
    if (!inputs.tools.empty() && inputs.tool_choice != COMMON_CHAT_TOOL_CHOICE_NONE) {
        if (body.contains("grammar")) {
            throw std::runtime_error("Cannot use custom grammar constraints with tools.");
        }
        llama_params["parse_tool_calls"] = true;
    }

    // merge the template args provided from command line with the args provided in the user request
    auto chat_template_kwargs_object = json_value(body, "chat_template_kwargs", json::object());
    inputs.chat_template_kwargs = opt.chat_template_kwargs;
    for (const auto& item : chat_template_kwargs_object.items()) {
        // "default" is a llama.cpp sentinel, not a template level.
        if (item.key() == "reasoning_effort" && item.value() == "default") {
            continue;
        }
        inputs.chat_template_kwargs[item.key()] = item.value().dump();
    }

    // parse the "enable_thinking" kwarg to override the default value
    auto enable_thinking_kwarg = json_value(inputs.chat_template_kwargs, "enable_thinking", std::string(""));
    if (enable_thinking_kwarg == "true") {
        inputs.enable_thinking = true;
    }
    else if (enable_thinking_kwarg == "false") {
        inputs.enable_thinking = false;
    }
    else if (!enable_thinking_kwarg.empty() && enable_thinking_kwarg[0] == '"') {
        throw std::runtime_error("invalid type for \"enable_thinking\" (expected boolean, got string)");
    }

    // Top-level reasoning_effort also sets model steering; "none" also closes thinking.
    const std::string reasoning_effort = json_value(body, "reasoning_effort", std::string(""));
    if (!reasoning_effort.empty() && reasoning_effort != "default") {
        inputs.chat_template_kwargs["reasoning_effort"] = json(reasoning_effort).dump();
        if (reasoning_effort == "none") {
            inputs.enable_thinking = false;
        }
    }

    /*"whether to prefill the assistant's response if the last message is an assistant message (default: prefill enabled)\n"
        "when this flag is set, if the last message is an assistant message then it will be treated as a full message and not prefilled\n"*/
    bool prefill_assistant_message = !inputs.messages.empty() && inputs.messages.back().role == "assistant" && opt.prefill_assistant;
    common_chat_msg last_message;
    if (prefill_assistant_message) {
        last_message = inputs.messages.back();
        inputs.messages.pop_back();

        /* sanity check, max one assistant message at the end of the list */
        if (!inputs.messages.empty() && inputs.messages.back().role == "assistant") {
            throw std::runtime_error("Cannot have 2 or more assistant messages at the end of the list.");
        }

        /* TODO: test this properly */
        inputs.reasoning_format = COMMON_REASONING_FORMAT_NONE;
        if (inputs.enable_thinking) {
            throw std::runtime_error("Assistant response prefill is incompatible with enable_thinking.");
        }
        inputs.add_generation_prompt = true;
    }
    inputs.force_pure_content = opt.force_pure_content;

    // Apply chat template to the list of messages
    auto chat_params = common_chat_templates_apply(opt.tmpls.get(), inputs);

    /* Append assistant prefilled message */
    if (prefill_assistant_message) {
        if (!last_message.content_parts.empty()) {
            for (auto& p : last_message.content_parts) {
                chat_params.prompt += p.text;
            }
        }
        else {
            chat_params.prompt += last_message.content;
        }
    }

    llama_params["chat_format"] = static_cast<int>(chat_params.format);
    llama_params["prompt"] = chat_params.prompt;
    if (!chat_params.grammar.empty()) {
        llama_params["grammar"] = chat_params.grammar;
        llama_params["grammar_type"] = std::string("tool_calls");
    }
    llama_params["grammar_lazy"] = chat_params.grammar_lazy;
    auto grammar_triggers = json::array();
    for (const auto & trigger : chat_params.grammar_triggers) {
        server_grammar_trigger ct(trigger);
        grammar_triggers.push_back(ct.to_json());
    }
    llama_params["grammar_triggers"] = grammar_triggers;
    llama_params["preserved_tokens"] = chat_params.preserved_tokens;
    llama_params["generation_prompt"] = chat_params.generation_prompt;

    for (const auto& stop : chat_params.additional_stops) {
        llama_params["stop"].push_back(stop);
    }
    if (!chat_params.parser.empty()) {
        llama_params["chat_parser"] = chat_params.parser;
    }
    // Handle "n" field
    int n_choices = json_value(body, "n", 1);
    if (n_choices != 1) {
        throw std::runtime_error("Only one completion choice is allowed");
    }

    // Reasoning budget: pass parameters through to sampling layer
    {
        int reasoning_budget = opt.reasoning_budget;
        if (reasoning_budget == -1 && body.contains("thinking_budget_tokens")) {
            reasoning_budget = json_value(body, "thinking_budget_tokens", -1);
        }

        if (!chat_params.thinking_end_tag.empty()) {
            llama_params["reasoning_budget_tokens"] = reasoning_budget;
            llama_params["reasoning_budget_start_tag"] = chat_params.thinking_start_tag;
            llama_params["reasoning_budget_end_tag"] = chat_params.thinking_end_tag;
            llama_params["reasoning_budget_message"] = opt.reasoning_budget_message;
        }
    }

    // Handle "logprobs" field
    // TODO: The response format of this option is not yet OAI-compatible, but seems like no one really using it; We may need to fix it in the future
    if (json_value(body, "logprobs", false)) {
        if (has_tools && stream) {
            throw std::runtime_error("logprobs is not supported with tools + stream");
        }
        llama_params["n_probs"] = json_value(body, "top_logprobs", 20);
    }
    else if (body.contains("top_logprobs") && !body.at("top_logprobs").is_null()) {
        throw std::runtime_error("top_logprobs requires logprobs to be set to true");
    }


    // Copy remaining properties to llama_params
    // This allows user to use llama.cpp-specific params like "mirostat", "tfs_z",... via OAI endpoint.
    // See "launch_slot_with_task()" for a complete list of params supported by llama.cpp
    for (const auto& item : body.items()) {
        // Exception: if "n_predict" is present, we overwrite the value specified earlier by "max_tokens"
        if (!llama_params.contains(item.key()) || item.key() == "n_predict") {
            llama_params[item.key()] = item.value();
        }
    }

    return llama_params;
}



//
// tokenizer and input processing utils
//

bool json_is_array_of_numbers(const json& data) {
    if (data.is_array()) {
        for (const auto& e : data) {
            if (!e.is_number_integer()) {
                return false;
            }
        }
        return true;
    }
    return false;
}

// is array having BOTH numbers & strings?
bool json_is_array_of_mixed_numbers_strings(const json& data) {
    bool seen_string = false;
    bool seen_number = false;
    if (data.is_array()) {
        for (const auto& e : data) {
            seen_string |= e.is_string();
            seen_number |= e.is_number_integer();
            if (seen_number && seen_string) {
                return true;
            }
        }
    }
    return false;
}

// does array have any individual integers/tokens?
bool json_is_array_and_contains_numbers(const json& data) {
    if (data.is_array()) {
        for (const auto& e : data) {
            if (e.is_number_integer()) {
                return true;
            }
        }
        return false;
    }
    return false;
}

// get value by path(key1 / key2)
json json_get_nested_values(const std::vector<std::string>& paths, const json& js) {
    json result = json::object();

    for (const std::string& path : paths) {
        json current = js;
        const auto keys = string_split<std::string>(path, /*separator*/ '/');
        bool valid_path = true;
        for (const std::string& k : keys) {
            if (valid_path && current.is_object() && current.contains(k)) {
                current = current[k];
            }
            else {
                valid_path = false;
            }
        }
        if (valid_path) {
            result[path] = current;
        }
    }
    return result;
}


/**
 * this handles 2 cases:
 * - only string, example: "string"
 * - mixed string and tokens, example: [12, 34, "string", 56, 78]
 */
std::vector<llama_token> tokenize_mixed(const llama_vocab* vocab, const json& json_prompt, bool add_special, bool parse_special) {
    // If `add_bos` is true, we only add BOS, when json_prompt is a string,
    // or the first element of the json_prompt array is a string.
    std::vector<llama_token> prompt_tokens;

    if (json_prompt.is_array()) {
        bool first = true;
        for (const auto& p : json_prompt) {
            if (p.is_string()) {
                auto s = p.template get<std::string>();

                std::vector<llama_token> p;
                if (first) {
                    p = llama_tokenize(vocab, s, add_special, parse_special);
                    first = false;
                }
                else {
                    p = llama_tokenize(vocab, s, false, parse_special);
                }

                prompt_tokens.insert(prompt_tokens.end(), p.begin(), p.end());
            }
            else {
                if (first) {
                    first = false;
                }

                prompt_tokens.push_back(p.template get<llama_token>());
            }
        }
    }
    else {
        auto s = json_prompt.template get<std::string>();
        prompt_tokens = llama_tokenize(vocab, s, add_special, parse_special);
    }

    return prompt_tokens;
}

json format_tokenizer_response(const std::vector<llama_token>& tokens) {
    return json{
        {"tokens", tokens}
    };
}

json format_detokenized_response(const std::string& content) {
    return json{
        {"content", content}
    };
}

json format_error_response(const std::string& message, const enum error_type type) {
    std::string type_str;
    int code = 500;
    switch (type) {
    case ERROR_TYPE_INVALID_REQUEST:
        type_str = "invalid_request_error";
        code = 400;
        break;
    case ERROR_TYPE_AUTHENTICATION:
        type_str = "authentication_error";
        code = 401;
        break;
    case ERROR_TYPE_NOT_FOUND:
        type_str = "not_found_error";
        code = 404;
        break;
    case ERROR_TYPE_SERVER:
        type_str = "server_error";
        code = 500;
        break;
    case ERROR_TYPE_PERMISSION:
        type_str = "permission_error";
        code = 403;
        break;
    case ERROR_TYPE_NOT_SUPPORTED:
        type_str = "not_supported_error";
        code = 501;
        break;
    case ERROR_TYPE_UNAVAILABLE:
        type_str = "unavailable_error";
        code = 503;
        break;
    case ERROR_TYPE_EXCEED_CONTEXT_SIZE:
        type_str = "exceed_context_size_error";
        code = 400;
        break;
    }
    return json{
        {"code", code},
        {"message", message},
        {"type", type_str},
    };
}


token_probabilities get_token_probabilities(llama_context* ctx, int idx, llama_token sampled_token_id, int n_sorted) {
    const auto* logits = llama_get_logits_ith(ctx, idx);
    const int n_vocab = llama_n_vocab(llama_get_model(ctx));
    n_sorted = std::min(n_sorted, n_vocab);

    std::vector<std::pair<float, llama_token>> sorted(n_vocab);
    for (llama_token token_id = 0; token_id < n_vocab; token_id++) sorted[token_id] = { logits[token_id], token_id };

    std::partial_sort(sorted.begin(), sorted.begin() + n_sorted, sorted.end(), std::greater<std::pair<float, llama_token>>{});

    float max_l = sorted.front().first;
    float cum_sum = 0.0f;
    float sampled_token_p = 0.0f;
    bool sampled_token_found = false;
    std::vector<llama_token_data> cur(n_sorted);
    for (int i = 0; i < n_vocab; ++i) {
        float p = expf(sorted[i].first - max_l);
        cum_sum += p;
        if (i < n_sorted) {
            cur[i] = { sorted[i].second, sorted[i].first, p };
        }
        if (!sampled_token_found && sorted[i].second == sampled_token_id) {
            sampled_token_p = p;
            sampled_token_found = true;
        }
    }

    float inv_cum_sum = 1 / cum_sum;
    for (int i = 0; i < n_sorted; ++i) cur[i].p *= inv_cum_sum;
    sampled_token_p *= inv_cum_sum;

    return { sampled_token_p, cur };
}

/**
 * server_tokens is a helper to manage the input tokens and image for the server.
 * it is made this way to simplify the logic of KV cache management.
 */

server_tokens::server_tokens(mtmd::input_chunks& mtmd_chunks, bool has_mtmd) : has_mtmd(has_mtmd) {
    for (size_t i = 0; i < mtmd_chunks.size(); ++i) {
        push_back(mtmd_chunks[i]);
    }
}

server_tokens::server_tokens(const llama_tokens& tokens, bool has_mtmd) : has_mtmd(has_mtmd), tokens(tokens) {}

llama_pos server_tokens::pos_next(int64_t n_tokens) const {
    if (!has_mtmd) {
        if (n_tokens < 0) {
            return tokens.size();
        }

        return n_tokens;
    }

    if (n_tokens < 0) {
        llama_pos res = tokens.size();

        for (auto it = map_idx_to_media.begin(); it != map_idx_to_media.end(); ++it) {
            const auto & chunk = it->second;
            res += mtmd_input_chunk_get_n_pos(chunk.get()) - mtmd_input_chunk_get_n_tokens(chunk.get());
        }

        return res;
    }

    int64_t idx = 0;
    llama_pos pos = 0;

    GGML_ASSERT(n_tokens <= (int64_t)tokens.size());

    while (idx < n_tokens) {
        const auto media_it = map_idx_to_media.find(idx);
        if (media_it != map_idx_to_media.end()) {
            const auto & chunk = media_it->second;
            const llama_pos n_pos = mtmd_input_chunk_get_n_pos(chunk.get());
            const size_t n_tok = mtmd_input_chunk_get_n_tokens(chunk.get());

            pos += n_pos;
            idx += n_tok;
        } else {
            pos++;
            idx++;
        }
    }

    return pos;
}


size_t server_tokens::size_up_to_pos(llama_pos max_pos) const {
    if (!has_mtmd) {
        return std::min((size_t)max_pos, tokens.size());
    }

    size_t idx = 0;
    llama_pos pos = 0;
    if (pos >= max_pos) {
        return idx;
    }
    while (idx < tokens.size()) {
        const auto media_it = map_idx_to_media.find(idx);
        if (media_it != map_idx_to_media.end()) {
            const auto & chunk = media_it->second;
            const llama_pos n_pos = mtmd_input_chunk_get_n_pos(chunk.get());
            const size_t n_tok = mtmd_input_chunk_get_n_tokens(chunk.get());

            pos += n_pos;
            idx += n_tok;
        } else {
            pos++;
            idx++;
        }

        if (pos >= max_pos) {
            break;
        }
    }

    return idx;
}


// for debugging
std::string server_tokens::str() const {
    std::ostringstream oss;
    oss << "tokens: ";
    for (size_t idx = 0; idx < tokens.size(); ++idx) {
        llama_token t = tokens[idx];
        oss << "idx:" << idx << " ";
        if (t == LLAMA_TOKEN_NULL) {
            oss << "<embd> ";
        }
        else {
            oss << t << " ";
        }
    }
    oss << "\n";
    oss << "image idx: ";
    for (const auto& it : map_idx_to_media) {
        oss << it.first << ", ";
    }
    return oss.str();
}

const mtmd::input_chunk_ptr& server_tokens::find_chunk(size_t idx) const {
    auto it = map_idx_to_media.find(idx);
    if (it != map_idx_to_media.end()) {
        return it->second;
    }
    throw std::runtime_error("Chunk not found, or idx is not the first token of a chunk");
}

void server_tokens::free_raw_media_data(size_t idx) {
    auto it = map_idx_to_media.find(idx);
    if (it != map_idx_to_media.end() && it->second) {
        mtmd_input_chunk_free_raw_data(it->second.get());
    }
}

void server_tokens::push_back(llama_token tok) {
    if (tok == LLAMA_TOKEN_NULL) {
        throw std::runtime_error("Invalid token");
    }
    tokens.emplace_back(tok);
}

// will create a copy of the chunk if it contains non-text data
void server_tokens::push_back(const mtmd_input_chunk* chunk) {
    auto type = mtmd_input_chunk_get_type(chunk);
    if (type == MTMD_INPUT_CHUNK_TYPE_IMAGE || type == MTMD_INPUT_CHUNK_TYPE_AUDIO) {
        GGML_ASSERT(has_mtmd);
        const size_t n_tokens = mtmd_input_chunk_get_n_tokens(chunk);
        size_t start_idx = tokens.size();
        for (size_t i = 0; i < n_tokens; ++i) {
            tokens.emplace_back(LLAMA_TOKEN_NULL);
        }
        mtmd::input_chunk_ptr new_chunk(mtmd_input_chunk_copy(chunk));
        map_idx_to_media[start_idx] = std::move(new_chunk);
    }
    else if (type == MTMD_INPUT_CHUNK_TYPE_TEXT) {
        size_t n_tokens;
        const auto* text_tokens = mtmd_input_chunk_get_tokens_text(chunk, &n_tokens);
        for (size_t i = 0; i < n_tokens; ++i) {
            push_back(text_tokens[i]);
        }
    }
    else {
        GGML_ABORT("Invalid chunk type");
    }
}

// appends server tokens, updates the media map. copies media chunks.
void server_tokens::push_back(server_tokens& tokens) {
    size_t start_idx = size();
    for (size_t i = 0; i < tokens.size(); i++) {
        push_back(tokens[i]);
    }
    if (tokens.has_mtmd) {
        // Assert if we are copying MTMD chunks to a server_tokens that does not have mtmd.
        // We could also just check, but this will prevent silently dropping MTMD data.
        GGML_ASSERT(has_mtmd);
        for (auto it = tokens.map_idx_to_media.begin(); it != tokens.map_idx_to_media.end(); it++) {
            auto* chunk = tokens.map_idx_to_media[it->first].get();
            mtmd::input_chunk_ptr new_chunk(mtmd_input_chunk_copy(chunk));
            map_idx_to_media[start_idx + it->first] = std::move(new_chunk);
        }
    }
}

// for compatibility with context shift and prompt truncation
void server_tokens::insert(const std::vector<llama_token>& inp_tokens) {
    GGML_ASSERT(!has_mtmd); // only allow this if mtmd is disabled
    tokens.insert(tokens.end(), inp_tokens.begin(), inp_tokens.end());
}

// for compatibility with context shift and prompt truncation
void server_tokens::resize(size_t size) {
    //GGML_ASSERT(!has_mtmd); // only allow this if mtmd is disabled
    tokens.resize(size);
}

llama_token* server_tokens::data() {
    return tokens.data();
}

llama_tokens::iterator server_tokens::begin() {
    return tokens.begin();
}

llama_tokens::iterator server_tokens::end() {
    return tokens.end();
}

llama_tokens::const_iterator server_tokens::cbegin() {
    return tokens.cbegin();
}

llama_tokens::const_iterator server_tokens::cend() {
    return tokens.cend();
}

llama_tokens server_tokens::tokens_data() {
    return tokens;
}

// for compatibility with speculative decoding, ctx shift, slot save/load
const std::vector<llama_token>& server_tokens::get_text_tokens() const {
    GGML_ASSERT(!has_mtmd); // only allow this if mtmd is disabled
    return tokens;
}

// Text history for self-speculation (ngram-*/suffix) with mtmd: media positions (LLAMA_TOKEN_NULL)
// are dropped, these drafters only need the text sequence, not positions.
const std::vector<llama_token>& server_tokens::get_text_tokens_for_spec(std::vector<llama_token> & scratch) const {
    if (!has_mtmd) {
        return tokens;
    }
    scratch.clear();
    scratch.reserve(tokens.size());
    for (llama_token t : tokens) {
        if (t != LLAMA_TOKEN_NULL) {
            scratch.push_back(t);
        }
    }
    return scratch;
}

// for compatibility with speculative decoding
void server_tokens::set_token(llama_pos pos, llama_token id) {
    GGML_ASSERT(!has_mtmd); // only allow this if mtmd is disabled
    tokens[pos] = id;
}

size_t server_tokens::size() const {
    return tokens.size();
}

bool server_tokens::empty() const {
    return tokens.empty();
}

void server_tokens::clear() {
    tokens.clear();
}

void server_tokens::keep_first(size_t n) {
    GGML_ASSERT(n <= tokens.size());
    if (has_mtmd) {
        if (n == tokens.size()) {
            return; // nothing to do
        }
        // It is an internal error if the longest common prefix ends in the middle of an image
        llama_token first_removed_token = tokens[n];
        if (first_removed_token == LLAMA_TOKEN_NULL) {
            find_chunk(n); // will throw an error if the token is not begin-of-chunk
        }
        // remove all image chunks that are not used anymore
        for (auto it = map_idx_to_media.begin(); it != map_idx_to_media.end(); ) {
            size_t idx = it->first;
            if (idx >= n) {
                it = map_idx_to_media.erase(it);
            }
            else {
                ++it;
            }
        }
    }
    tokens.resize(n);
}

std::string server_tokens::detokenize(const llama_context* ctx, bool special) const {
    llama_tokens text_tokens;
    text_tokens.reserve(tokens.size());
    for (const auto& t : tokens) {
        if (t != LLAMA_TOKEN_NULL) {
            text_tokens.push_back(t);
        }
    }
    return common_detokenize(ctx, text_tokens, special);
}

std::string server_tokens::detokenize(const llama_context* ctx, bool special, size_t start, size_t length) const {
    std::string str;
    if (tokens.size() <= start || length == 0) {
        return str;
    }
    llama_tokens text_tokens;
    text_tokens.reserve(tokens.size() - start);
    size_t i = 0;
    size_t count = 0;
    for (const auto& t : tokens) {
        if (t != LLAMA_TOKEN_NULL && i >= start) {
            text_tokens.push_back(t);
            ++count;
            if (count >= length) {
                break;
            }
        }
        ++i;
    }
    return common_detokenize(ctx, text_tokens, special);
}

size_t server_tokens::find_n_from_tokens(const llama_context* ctx, const server_tokens& b, bool special,
    size_t start, const size_t length) {
    std::string str = detokenize(ctx, special, start, length);
    std::vector<size_t> tmp;
    size_t n = find_n_tokens_from_string(ctx, b.tokens, start, length, tmp);
    return n;
}

size_t server_tokens::get_common_prefix_exact(const server_tokens& b) const {
    const size_t max_idx = std::min(tokens.size(), b.tokens.size());

    if (!has_mtmd) {
        for (size_t i = 0; i < max_idx; ++i) {
            if (tokens[i] == b.tokens[i]) {
                continue;
            }
            return i;
        }
        return max_idx;
    }

    for (size_t i = 0; i < max_idx; ++i) {
        const llama_token ai = tokens[i];
        const llama_token bi = b.tokens[i];

        if (ai == LLAMA_TOKEN_NULL && bi == LLAMA_TOKEN_NULL) {
            const auto& a_chunk = find_chunk(i);
            const auto& b_chunk = b.find_chunk(i);

            GGML_ASSERT(a_chunk && b_chunk);

            const std::string id_ai = mtmd_input_chunk_get_id(a_chunk.get());
            const std::string id_bi = mtmd_input_chunk_get_id(b_chunk.get());

            const size_t n_tok_a = mtmd_input_chunk_get_n_tokens(a_chunk.get());
            const size_t n_tok_b = mtmd_input_chunk_get_n_tokens(b_chunk.get());

            if (id_ai == id_bi && n_tok_a == n_tok_b) {
                GGML_ASSERT(n_tok_a > 0 && "Invalid media chunk"); // should never happen
                i += n_tok_a - 1; // will be +1 by the for loop
                continue;
            }

            return i;
        }

        if (ai == bi) {
            continue;
        }

        return i;
    }

    return max_idx; // all tokens are equal
}

server_tokens server_tokens::get_tokens_exclude_think(const llama_context * ctx, const thinking_tokens & think_token) const {
    if (!think_token.exclude) {
        return clone();
    }
    GGML_ASSERT((think_token.begin != "" && think_token.end != "") && "think tokens cannot be empty");
    std::string startStr = think_token.begin;
    std::string endStr = think_token.end;
    std::string str = detokenize(ctx, true, 0, n_tokens());

    std::vector<std::pair<size_t, size_t>> results;
    // Find all positions of start and end
    std::vector<size_t> startPositions;
    std::vector<size_t> endPositions;

    size_t pos = 0;
    // Find all start positions
    while ((pos = str.find(startStr, pos)) != std::string::npos) {
        startPositions.push_back(pos);
        pos += startStr.length();
    }

    pos = 0;
    // Find all end positions
    while ((pos = str.find(endStr, pos)) != std::string::npos) {
        endPositions.push_back(pos + endStr.length());
        pos += endStr.length();
    }

    // For each start position, pair with all end positions that come after it
    for (size_t i = 0; i < startPositions.size(); i++) {
        for (size_t j = 0; j < endPositions.size(); j++) {
            if (results.size()) {
                // start must be after last end
                if (startPositions[i] > results[results.size() - 1].second && endPositions[j] > startPositions[i]) {
                    results.push_back({ startPositions[i], endPositions[j] });
                    break;
                }
            } else {
                if (endPositions[j] > startPositions[i]) {
                    results.push_back({ startPositions[i], endPositions[j] });
                    break;
                }
            }

        }
    }
    if (!results.size()) {
        return clone();
    }

    server_tokens res;
    res.has_mtmd = has_mtmd;
    // Exclude tokens
    pos = 0;
    size_t n = 0;
    size_t string_len = 0;
    auto model = llama_get_model(ctx);
    for (n = 0; n < tokens.size(); ++n) {
        if (tokens[n] != LLAMA_TOKEN_NULL) {
            str = llama_token_to_piece(model, tokens[n], true);
            string_len = string_len + str.size();
        }
        if (string_len <= results[pos].first) {
            res.tokens.push_back(tokens[n]);
            auto it = map_idx_to_media.find(n);
            if (it!= map_idx_to_media.end()) {
                const mtmd::input_chunk_ptr & chunk = it->second;
                res.map_idx_to_media[res.n_tokens()-1] = mtmd::input_chunk_ptr(mtmd_input_chunk_copy(chunk.get()));
            }
        } else if (string_len <= results[pos].second) {
            continue;
        } else {
            res.tokens.push_back(tokens[n]);
            auto it = map_idx_to_media.find(n);
            if (it != map_idx_to_media.end()) {
                const mtmd::input_chunk_ptr & chunk = it->second;
                res.map_idx_to_media[res.n_tokens() - 1] = mtmd::input_chunk_ptr(mtmd_input_chunk_copy(chunk.get()));
            }
            if (pos + 1 < results.size()) {
                pos++;
            }
        }
    }
    return res;
}

common_prefix server_tokens::get_common_prefix(const llama_context* ctx, const server_tokens& b, bool exact) const {
    common_prefix token_prefix;

    size_t n = get_common_prefix_exact(b); // strict token match as a starting point
    token_prefix.first = n;
    token_prefix.second = n;

    if (!has_mtmd) {
        token_prefix = find_common_text_token_prefix(ctx, this->tokens, b.tokens, n, exact);
        token_prefix.first += n;
        token_prefix.second += n;
        return token_prefix;
    }
    size_t i = n;
    size_t j = n;
    llama_tokens a_list;
    llama_tokens b_list;
    while (i < size() && j < b.size()) {
        llama_token ai = tokens[i];
        llama_token bi = b.tokens[j];
        if (ai != LLAMA_TOKEN_NULL) {
            a_list.push_back(ai);
            ++i;
        }
        if (bi != LLAMA_TOKEN_NULL) {
            b_list.push_back(bi);
            ++j;
        }
        if (ai == LLAMA_TOKEN_NULL && bi == LLAMA_TOKEN_NULL) {
            common_prefix prefix = find_common_text_token_prefix(ctx, a_list, b_list, 0, exact);
            // text match or empty
            if (prefix.first == a_list.size() && prefix.second == b_list.size()) {
                a_list.clear();
                b_list.clear();
                const auto& a_chunk = find_chunk(i);
                const auto& b_chunk = b.find_chunk(j);

                GGML_ASSERT(a_chunk && b_chunk);

                const std::string id_ai = mtmd_input_chunk_get_id(a_chunk.get());
                const std::string id_bi = mtmd_input_chunk_get_id(b_chunk.get());

                const size_t n_tok_a = mtmd_input_chunk_get_n_tokens(a_chunk.get());
                const size_t n_tok_b = mtmd_input_chunk_get_n_tokens(b_chunk.get());

                // image match
                if (id_ai == id_bi && n_tok_a == n_tok_b) {
                    GGML_ASSERT(n_tok_a > 0 && "Invalid media chunk"); // should never happen
                    i += n_tok_a;
                    j += n_tok_a;
                    prefix.first += n_tok_a;
                    prefix.second += n_tok_a;
                    token_prefix = common_prefix_add(prefix, token_prefix);
                }
                else {
                    // do no include image token prefix
                    // only return text token prefix
                    token_prefix = common_prefix_add(prefix, token_prefix);
                    return token_prefix;
                }
            }
            else {
                // text not match
                token_prefix = common_prefix_add(prefix, token_prefix);
                return token_prefix;
            }
        }
    }
    common_prefix prefix = find_common_text_token_prefix(ctx, a_list, b_list, 0, exact);
    token_prefix = common_prefix_add(prefix, token_prefix);

    return token_prefix;

}

// take first n tokens of tokens list a
// find the common prefix between a and b
common_prefix server_tokens::get_common_prefix_first_n(const llama_context* ctx, const server_tokens& b, size_t n, bool exact) const {
    if (n > n_tokens()) {
        n = n_tokens();
    }
    server_tokens a = clone();
    a.keep_first(n);
    return a.get_common_prefix(ctx, b, exact);
}

// make sure all text tokens are within the vocab range
bool server_tokens::validate(const struct llama_context* ctx) const {
    const llama_model* model = llama_get_model(ctx);
    const llama_vocab* vocab = llama_model_get_vocab(model);
    const int32_t n_vocab = llama_vocab_n_tokens(vocab);

    for (size_t i = 0; i < tokens.size(); ++i) {
        auto& t = tokens[i];
        if (t == LLAMA_TOKEN_NULL) {
            try {
                const auto& chunk = find_chunk(i);
                size_t n_tokens = mtmd_input_chunk_get_n_tokens(chunk.get());
                i += n_tokens - 1; // will be +1 by the for loop
            }
            catch (const std::exception& e) {
                return false;
            }
        }
        else if (t < 0 || t >= n_vocab) {
            return false;
        }
    }
    return true;
}

// encode and decode the image chunk
int32_t server_tokens::process_chunk(
    llama_context* ctx,
    mtmd_context* mctx,
    size_t idx,
    llama_pos pos,
    int32_t seq_id,
    size_t& n_tokens_out,
    mtmd_helper_eval_batch_callback callback,
    void * callback_user_data) const {
    const auto& chunk = find_chunk(idx);
    const char* name = mtmd_input_chunk_get_type(chunk.get()) == MTMD_INPUT_CHUNK_TYPE_IMAGE
        ? "image" : "audio";
    LLAMA_LOG_INFO("processing %s...\n", name);
    int32_t n_batch = llama_n_batch(ctx);
    int64_t t0 = ggml_time_ms();
    llama_pos new_n_past; // unused for now
    int32_t result = mtmd_helper_eval_chunk_single_with_callback(mctx, ctx,
        chunk.get(),
        pos,
        seq_id,
        n_batch,
        true, // logits last
        &new_n_past,
        callback,
        callback_user_data);
    LLAMA_LOG_INFO("%s processed in %" PRId64 " ms\n", name, ggml_time_ms() - t0);
    if (result != 0) {
        LLAMA_LOG_ERROR("mtmd_helper_eval failed with status %d", result);
        n_tokens_out = 0;
        return result;
    }
    n_tokens_out = mtmd_input_chunk_get_n_tokens(chunk.get());
    return 0;
}

server_tokens server_tokens::clone() const {
    server_tokens res;
    res.has_mtmd = has_mtmd;
    res.tokens = tokens;
    for (auto it = map_idx_to_media.begin(); it != map_idx_to_media.end(); ++it) {
        size_t idx = it->first;
        const mtmd::input_chunk_ptr & chunk = it->second;
        res.map_idx_to_media[idx] = mtmd::input_chunk_ptr(mtmd_input_chunk_copy(chunk.get()));
    }
    return res;
}

json server_tokens::to_json() const
{
    json j;
    std::vector<nlohmann::json> media_array;
    for (auto & [idx, chunk_ptr] : map_idx_to_media) { // or direct access if friend
        if (chunk_ptr) {
            nlohmann::json obj;
            obj["index"] = idx;
            json j;
            mtmd_input_chunk_to_json(chunk_ptr.get(), j);
            obj["chunk"] = j;
            media_array.push_back(std::move(obj));
        }
    }
    j = nlohmann::json{
        {"has_mtmd", has_mtmd},
        {"map_idx_to_media", media_array},
        {"tokens", tokens}
    };
    return j;
}

void server_tokens::from_json(const json & j) {
    clear();
    map_idx_to_media.clear();
    has_mtmd = j.value("has_mtmd", has_mtmd);
    tokens = j.value("tokens", tokens);
    map_idx_to_media.clear();
    json media_array = j.at("map_idx_to_media");
    if (media_array.is_array()) {
        for (const auto & entry : media_array) {
            size_t idx = entry.at("index");
            json chunk_json = entry.at("chunk");
            mtmd_input_chunk * chunk = mtmd_input_chunk_from_json(chunk_json);
            map_idx_to_media[idx] = mtmd::input_chunk_ptr(chunk);
        }
    }

}


// Keep the first n_keep and remove n_discard tokens from tokens
void server_tokens::discard_n_tokens(int32_t n_keep, int32_t n_discard) {

    if (n_discard <= 0 || n_keep + n_discard >=n_tokens()) {
        return;
    }
    server_tokens res = clone();
    keep_first(n_keep);
    tokens.resize(res.n_tokens()-n_discard);
    for (size_t i = n_keep + n_discard; i < res.n_tokens(); i++) {
        tokens[i - n_discard] = res.tokens[i];
    }
    for (auto it = res.map_idx_to_media.begin(); it != res.map_idx_to_media.end(); ++it) {
        size_t idx = it->first;
        if (idx >= n_keep+ n_discard) {
            const mtmd::input_chunk_ptr & chunk = it->second;
            map_idx_to_media[idx - n_discard] = mtmd::input_chunk_ptr(mtmd_input_chunk_copy(chunk.get()));
        }
    }

}

// Similarity between prompt and cached
float server_tokens::get_tokens_similarity(const llama_context* ctx, const server_tokens& tokens, int n_keep, int n_discard) const {
    GGML_ASSERT(n_keep >= 0 && n_discard >= 0);
    float sim_cur = 0;
    if (n_keep == 0 && n_discard == 0) {
        auto lcp_len = get_common_prefix(ctx, tokens);
        sim_cur = get_slot_similarity(lcp_len.second, tokens.size(), size());
    }
    else {
        // remove tokens due to context shift and compare
        auto tokens_ctx_shift = tokens.clone(); // copy cache tokens
        tokens_ctx_shift.discard_n_tokens(n_keep, n_discard);
        auto lcp_len = get_common_prefix(ctx, tokens_ctx_shift);
        sim_cur = get_slot_similarity(lcp_len.second, tokens_ctx_shift.size(), size());
    }
    return sim_cur;
}

// Similarity between common part and cache
float server_tokens::get_cached_tokens_similarity(const llama_context* ctx, const server_tokens& tokens, int n_keep, int n_discard) const {
    GGML_ASSERT(n_keep >= 0 && n_discard >= 0);
    float sim_cur = 0;
    if (n_keep == 0 && n_discard == 0) {
        auto lcp_len = get_common_prefix(ctx, tokens);
        sim_cur = (float)lcp_len.first / size();
    }
    else {
        // remove tokens due to context shift and compare
        auto tokens_ctx_shift = tokens.clone(); // copy cache tokens
        tokens_ctx_shift.discard_n_tokens(n_keep, n_discard);
        auto lcp_len = get_common_prefix(ctx, tokens_ctx_shift);
        sim_cur = (float)lcp_len.first / size();
    }
    return sim_cur;
}


// Computes FNV-1a hash of the data
std::string fnv_hash(const uint8_t* data, size_t len) {
    const uint64_t fnv_prime = 0x100000001b3ULL;
    uint64_t hash = 0xcbf29ce484222325ULL;

    for (size_t i = 0; i < len; ++i) {
        hash ^= data[i];
        hash *= fnv_prime;
    }
    return std::to_string(hash);
}

server_tokens process_mtmd_prompt(mtmd_context* mctx, std::string prompt, std::vector<raw_buffer> files) {
    mtmd::bitmaps bitmaps;
    for (auto& file : files) {
        mtmd::bitmap bmp(mtmd_helper_bitmap_init_from_buf(mctx, file.data(), file.size()));
        if (!bmp.ptr) {
            throw std::runtime_error("Failed to load image or audio file");
        }
        // calculate bitmap hash (for KV caching)
        std::string hash = fnv_hash(bmp.data(), bmp.n_bytes());
        bmp.set_id(hash.c_str());
        bitmaps.entries.push_back(std::move(bmp));
    }
    // process prompt
    std::vector<server_tokens> inputs;
    // multimodal
    mtmd_input_text inp_txt = {
        prompt.c_str(),
        prompt.size(),
        /* add_special */   true,
        /* parse_special */ true,
    };
    mtmd::input_chunks chunks(mtmd_input_chunks_init());
    auto bitmaps_c_ptr = bitmaps.c_ptr();
    int32_t tokenized = mtmd_tokenize(mctx,
        chunks.ptr.get(),
        &inp_txt,
        bitmaps_c_ptr.data(),
        bitmaps_c_ptr.size());
    if (tokenized != 0) {
        throw std::runtime_error("Failed to tokenize prompt");
    }
    auto result = server_tokens(chunks, true);
    return result;
}

/**
 * break the input "prompt" object into multiple prompt if needed, then tokenize them
 * use tokenize_input_prompts() if the input could be an array.
 * this supports these cases:
 * - "prompt": "string"
 * - "prompt": [12, 34, 56]
 * - "prompt": [12, 34, "string", 56, 78]
 * - "prompt": { "prompt_string": "string", "multimodal_data": [ "base64" ] }
 */
server_tokens tokenize_input_subprompt(const llama_vocab* vocab, mtmd_context* mctx, const json& json_prompt, bool add_special, bool parse_special) {
    constexpr char JSON_STRING_PROMPT_KEY[] = "prompt_string";
    constexpr char JSON_MTMD_DATA_KEY[] = "multimodal_data";
    const bool has_mtmd = mctx != nullptr;
    if (json_prompt.is_string() || json_is_array_of_mixed_numbers_strings(json_prompt)) {
        // string or mixed
        std::vector<llama_token> tmp = tokenize_mixed(vocab, json_prompt, add_special, parse_special);
        return server_tokens(tmp, false);
    }
    else if (json_is_array_of_numbers(json_prompt)) {
        // array of tokens
        std::vector<llama_token> tmp = json_prompt.get<std::vector<llama_token>>();
        return server_tokens(tmp, false);
    }
    else if (json_prompt.contains(JSON_STRING_PROMPT_KEY)) {
        // JSON object with prompt key.
        if (json_prompt.contains(JSON_MTMD_DATA_KEY)) {
            if (!has_mtmd)
                throw std::runtime_error("Multimodal data provided, but model does not support multimodal requests.");

            // JSON object with prompt and multimodal key.
            std::vector<raw_buffer> files;
            for (const auto& entry : json_prompt.at(JSON_MTMD_DATA_KEY)) {
                files.push_back(base64_decode(entry));
            }
            return process_mtmd_prompt(mctx, json_prompt.at(JSON_STRING_PROMPT_KEY), files);
        }
        else {
            // Not multimodal, but contains a subobject.
            std::vector<llama_token> tmp = tokenize_mixed(vocab, json_prompt.at(JSON_STRING_PROMPT_KEY), add_special, parse_special);
            return server_tokens(tmp, false);
        }
    }
    else {
        throw std::runtime_error("\"prompt\" elements must be a string, a list of tokens, a JSON object containing a prompt string, or a list of mixed strings & tokens.");
    }
}

/**
 * break the input "prompt" object into multiple prompt if needed, then tokenize them
 * this supports these cases:
 * - "prompt": "string"
 * - "prompt": [12, 34, 56]
 * - "prompt": [12, 34, "string", 56, 78]
 * - "prompt": { "prompt_string": "string", "multimodal_data": [ "base64" ] }
 * and multiple prompts (multi-tasks):
 * - "prompt": ["string1", "string2"]
 * - "prompt": ["string1", [12, 34, 56]]
 * - "prompt": [[12, 34, 56], [78, 90, 12]]
 * - "prompt": [[12, 34, "string", 56, 78], [12, 34, 56], { "prompt_string": "string", "multimodal_data": [ "base64" ]}]
 */
std::vector<server_tokens> tokenize_input_prompts(const llama_vocab* vocab, mtmd_context* mctx, const json& json_prompt, bool add_special, bool parse_special) {
    std::vector<server_tokens> result;
    if (json_prompt.is_array() && !json_is_array_and_contains_numbers(json_prompt)) {
        result.reserve(json_prompt.size());
        for (const auto& p : json_prompt) {
            result.push_back(tokenize_input_subprompt(vocab, mctx, p, add_special, parse_special));
        }
    }
    else {
        result.push_back(tokenize_input_subprompt(vocab, mctx, json_prompt, add_special, parse_special));
    }
    if (result.empty()) {
        throw std::runtime_error("\"prompt\" must not be empty");
    }
    return result;
}
// Assuming raw_buffer has .data() and .size() members
void print_files_info(const std::vector<raw_buffer>& files) {
    for (size_t i = 0; i < files.size(); ++i) {
        const auto& file = files[i];
        std::cout << "File " << i << ": Size = " << file.size() << " bytes\n";

        // Print first 16 bytes in hex
        std::cout << "First 16 bytes: ";
        for (size_t j = 0; j < std::min<size_t>(file.size(), 16); ++j) {
            std::cout << std::hex << std::setw(2) << std::setfill('0')
                << static_cast<int>(file.data()[j]) << " ";
        }
        std::cout << std::dec << "\n\n"; // Reset to decimal
    }
}

bool prompt_cache_equal(llama_context* ctx, const server_tokens& cache_tokens,
    const server_tokens& prompt_tokens, size_t start, const common_prefix& prefix) {
    std::string common_cache = cache_tokens.detokenize(ctx, true, start, prefix.first);
    std::string common_prompt = prompt_tokens.detokenize(ctx, true, start, prefix.second);
    bool equal = common_cache == common_prompt;
    return equal;
}

std::string safe_json_to_str(const json& data) {
    return data.dump(-1, ' ', false, json::error_handler_t::replace);
}

FILE common/json-schema-to-grammar.cpp
#include "json-schema-to-grammar.h"
#include "common.h"

#include <nlohmann/json.hpp>

#include <algorithm>
#include <map>
#include <regex>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

using json = nlohmann::ordered_json;

static std::string build_repetition(const std::string & item_rule, int min_items, int max_items, const std::string & separator_rule = "") {
    auto has_max = max_items != std::numeric_limits<int>::max();

    if (max_items == 0) {
        return "";
    }
    if (min_items == 0 && max_items == 1) {
        return item_rule + "?";
    }

    if (separator_rule.empty()) {
        if (min_items == 1 && !has_max) {
            return item_rule + "+";
        }
        if (min_items == 0 && !has_max) {
            return item_rule + "*";
        }
        return item_rule + "{" + std::to_string(min_items) + "," + (has_max ? std::to_string(max_items) : "") + "}";
    }

    auto result = item_rule + " " + build_repetition("(" + separator_rule + " " + item_rule + ")", min_items == 0 ? 0 : min_items - 1, has_max ? max_items - 1 : max_items);
    if (min_items == 0) {
        result = "(" + result + ")?";
    }
    return result;
}

static void build_min_max_int(int64_t min_value, int64_t max_value, std::stringstream & out, int decimals_left = 16, bool top_level = true) {
    auto has_min = min_value != std::numeric_limits<int64_t>::min();
    auto has_max = max_value != std::numeric_limits<int64_t>::max();

    auto digit_range = [&](char from, char to) {
        out << "[";
        if (from == to) {
            out << from;
        } else {
            out << from << "-" << to;
        }
        out << "]";
    };
    auto more_digits = [&](int min_digits, int max_digits) {
        out << "[0-9]";
        if (min_digits == max_digits && min_digits == 1) {
            return;
        }
        out << "{";
        out << min_digits;
        if (max_digits != min_digits) {
            out << ",";
            if (max_digits != std::numeric_limits<int>::max()) {
                out << max_digits;
            }
        }
        out << "}";
    };
    std::function<void(const std::string_view &, const std::string_view &)> uniform_range =
        [&](const std::string_view & from, const std::string_view & to) {
            size_t i = 0;
            while (i < from.length() && i < to.length() && from[i] == to[i]) {
                i++;
            }
            if (i > 0) {
                out << "\"" << from.substr(0, i) << "\"";
            }
            if (i < from.length() && i < to.length()) {
                if (i > 0) {
                    out << " ";
                }
                auto sub_len = from.length() - i - 1;
                if (sub_len > 0) {
                    auto from_sub = from.substr(i + 1);
                    auto to_sub = to.substr(i + 1);
                    auto sub_zeros = string_repeat("0", sub_len);
                    auto sub_nines = string_repeat("9", sub_len);

                    auto to_reached = false;
                    out << "(";
                    if (from_sub == sub_zeros) {
                        digit_range(from[i], to[i] - 1);
                        out << " ";
                        more_digits(sub_len, sub_len);
                    } else {
                        out << "[" << from[i] << "] ";
                        out << "(";
                        uniform_range(from_sub, sub_nines);
                        out << ")";
                        if (from[i] < to[i] - 1) {
                            out << " | ";
                            if (to_sub == sub_nines) {
                                digit_range(from[i] + 1, to[i]);
                                to_reached = true;
                            } else {
                                digit_range(from[i] + 1, to[i] - 1);
                            }
                            out << " ";
                            more_digits(sub_len, sub_len);
                        }
                    }
                    if (!to_reached) {
                        out << " | ";
                        digit_range(to[i], to[i]);
                        out << " ";
                        uniform_range(sub_zeros, to_sub);
                    }
                    out << ")";
                } else {
                    out << "[" << from[i] << "-" << to[i] << "]";
                }
            }
        };

    if (has_min && has_max) {
        if (min_value < 0 && max_value < 0) {
            out << "\"-\" (";
            build_min_max_int(-max_value, -min_value, out, decimals_left, /* top_level= */ true);
            out << ")";
            return;
        }

        if (min_value < 0) {
            out << "\"-\" (";
            build_min_max_int(0, -min_value, out, decimals_left, /* top_level= */ true);
            out << ") | ";
            min_value = 0;
        }

        auto min_s = std::to_string(min_value);
        auto max_s = std::to_string(max_value);
        auto min_digits = min_s.length();
        auto max_digits = max_s.length();

        for (auto digits = min_digits; digits < max_digits; digits++) {
            uniform_range(min_s, string_repeat("9", digits));
            min_s = "1" + string_repeat("0", digits);
            out << " | ";
        }
        uniform_range(min_s, max_s);
        return;
    }

    auto less_decimals = std::max(decimals_left - 1, 1);

    if (has_min) {
        if (min_value < 0) {
            out << "\"-\" (";
            build_min_max_int(std::numeric_limits<int64_t>::min(), -min_value, out, decimals_left, /* top_level= */ false);
            out << ") | [0] | [1-9] ";
            more_digits(0, decimals_left - 1);
        } else if (min_value == 0) {
            if (top_level) {
                out << "[0] | [1-9] ";
                more_digits(0, less_decimals);
            } else {
                more_digits(1, decimals_left);
            }
        } else if (min_value <= 9) {
            char c = '0' + min_value;
            auto range_start = top_level ? '1' : '0';
            if (c > range_start) {
                digit_range(range_start, c - 1);
                out << " ";
                more_digits(1, less_decimals);
                out << " | ";
            }
            digit_range(c, '9');
            out << " ";
            more_digits(0, less_decimals);
        } else {
            auto min_s = std::to_string(min_value);
            auto len = min_s.length();
            auto c = min_s[0];

            if (c > '1') {
                digit_range(top_level ? '1' : '0', c - 1);
                out << " ";
                more_digits(len, less_decimals);
                out << " | ";
            }
            digit_range(c, c);
            out << " (";
            build_min_max_int(std::stoll(min_s.substr(1)), std::numeric_limits<int64_t>::max(), out, less_decimals, /* top_level= */ false);
            out << ")";
            if (c < '9') {
                out << " | ";
                digit_range(c + 1, '9');
                out << " ";
                more_digits(len - 1, less_decimals);
            }
        }
        return;
    }

    if (has_max) {
        if (max_value >= 0) {
            if (top_level) {
                out << "\"-\" [1-9] ";
                more_digits(0, less_decimals);
                out << " | ";
            }
            build_min_max_int(0, max_value, out, decimals_left, /* top_level= */ true);
        } else {
            out << "\"-\" (";
            build_min_max_int(-max_value, std::numeric_limits<int64_t>::max(), out, decimals_left, /* top_level= */ false);
            out << ")";
        }
        return;
    }

    throw std::runtime_error("At least one of min_value or max_value must be set");
}

const std::string SPACE_RULE = "| \" \" | \"\\n\"{1,2} [ \\t]{0,20}";

struct BuiltinRule {
    std::string content;
    std::vector<std::string> deps;
};

static std::unordered_map<std::string, BuiltinRule> PRIMITIVE_RULES = {
    {"boolean", {"(\"true\" | \"false\") space", {}}},
    {"decimal-part", {"[0-9]{1,16}", {}}},
    {"integral-part", {"[0] | [1-9] [0-9]{0,15}", {}}},
    {"number", {"(\"-\"? integral-part) (\".\" decimal-part)? ([eE] [-+]? integral-part)? space", {"integral-part", "decimal-part"}}},
    {"integer", {"(\"-\"? integral-part) space", {"integral-part"}}},
    {"value", {"object | array | string | number | boolean | null", {"object", "array", "string", "number", "boolean", "null"}}},
    {"object", {"\"{\" space ( string \":\" space value (\",\" space string \":\" space value)* )? \"}\" space", {"string", "value"}}},
    {"array", {"\"[\" space ( value (\",\" space value)* )? \"]\" space", {"value"}}},
    {"uuid", {"\"\\\"\" [0-9a-fA-F]{8} \"-\" [0-9a-fA-F]{4} \"-\" [0-9a-fA-F]{4} \"-\" [0-9a-fA-F]{4} \"-\" [0-9a-fA-F]{12} \"\\\"\" space", {}}},
    {"char",   {"[^\"\\\\\\x7F\\x00-\\x1F] | [\\\\] ([\"\\\\bfnrt] | \"u\" [0-9a-fA-F]{4})", {}}},
    {"string", {"\"\\\"\" char* \"\\\"\" space", {"char"}}},
    {"null", {"\"null\" space", {}}},
};

static std::unordered_map<std::string, BuiltinRule> STRING_FORMAT_RULES = {
    {"date", {"[0-9]{4} \"-\" ( \"0\" [1-9] | \"1\" [0-2] ) \"-\" ( \"0\" [1-9] | [1-2] [0-9] | \"3\" [0-1] )", {}}},
    {"time", {"([01] [0-9] | \"2\" [0-3]) \":\" [0-5] [0-9] \":\" [0-5] [0-9] ( \".\" [0-9]{3} )? ( \"Z\" | ( \"+\" | \"-\" ) ( [01] [0-9] | \"2\" [0-3] ) \":\" [0-5] [0-9] )", {}}},
    {"date-time", {"date \"T\" time", {"date", "time"}}},
    {"date-string", {"\"\\\"\" date \"\\\"\" space", {"date"}}},
    {"time-string", {"\"\\\"\" time \"\\\"\" space", {"time"}}},
    {"date-time-string", {"\"\\\"\" date-time \"\\\"\" space", {"date-time"}}}
};

static bool is_reserved_name(const std::string & name) {
    static const std::unordered_set<std::string> RESERVED_NAMES = [] {
        std::unordered_set<std::string> s;
        s.insert("root");
        for (const auto & p : PRIMITIVE_RULES) {
            s.insert(p.first);
        }
        for (const auto & p : STRING_FORMAT_RULES) {
            s.insert(p.first);
        }
        return s;
    }();
    return RESERVED_NAMES.find(name) != RESERVED_NAMES.end();
}

static std::regex INVALID_RULE_CHARS_RE("[^a-zA-Z0-9-]+");
static std::regex GRAMMAR_LITERAL_ESCAPE_RE("[\r\n\"\\\\]");
static std::regex GRAMMAR_RANGE_LITERAL_ESCAPE_RE("[\r\n\"\\]\\-\\\\]");
static std::unordered_map<char, std::string> GRAMMAR_LITERAL_ESCAPES = {
    {'\r', "\\r"}, {'\n', "\\n"}, {'"', "\\\""}, {'-', "\\-"}, {']', "\\]"}, {'\\', "\\\\"}
};

static std::unordered_set<char> NON_LITERAL_SET = {'|', '.', '(', ')', '[', ']', '{', '}', '*', '+', '?'};
static std::unordered_set<char> ESCAPED_IN_REGEXPS_BUT_NOT_IN_LITERALS = {'^', '$', '.', '[', ']', '(', ')', '|', '{', '}', '*', '+', '?'};

static std::string replacePattern(const std::string & input, const std::regex & regex, const std::function<std::string(const std::smatch  &)> & replacement) {
    std::smatch match;
    std::string result;

    std::string::const_iterator searchStart(input.cbegin());
    std::string::const_iterator searchEnd(input.cend());

    while (std::regex_search(searchStart, searchEnd, match, regex)) {
        result.append(searchStart, searchStart + match.position());
        result.append(replacement(match));
        searchStart = match.suffix().first;
    }

    result.append(searchStart, searchEnd);

    return result;
}

static std::string format_literal(const std::string & literal) {
    std::string escaped = replacePattern(literal, GRAMMAR_LITERAL_ESCAPE_RE, [&](const std::smatch & match) {
        char c = match.str()[0];
        return GRAMMAR_LITERAL_ESCAPES.at(c);
    });
    return "\"" + escaped + "\"";
}

std::string gbnf_format_literal(const std::string & literal) { return format_literal(literal); }

// True if `i` is escaped by an odd number of backslashes.
static bool is_escaped(const std::string & s, size_t i) {
    size_t backslashes = 0;
    while (i > backslashes && s[i - backslashes - 1] == '\\') {
        backslashes++;
    }
    return backslashes % 2 == 1;
}

// Splits a regex on top-level '|'.
static std::vector<std::string> split_top_level_alternatives(const std::string & pattern) {
    std::vector<std::string> alternatives;
    size_t start = 0;
    int depth = 0;
    bool in_class = false;
    for (size_t i = 0; i < pattern.size(); i++) {
        char c = pattern[i];
        if (c == '\\') {
            i++; // skip escaped char
        } else if (in_class) {
            if (c == ']') {
                in_class = false;
            }
        } else if (c == '[') {
            in_class = true;
        } else if (c == '(') {
            depth++;
        } else if (c == ')') {
            if (depth > 0) {
                depth--;
            }
        } else if (c == '|' && depth == 0) {
            alternatives.push_back(pattern.substr(start, i - start));
            start = i + 1;
        }
    }
    alternatives.push_back(pattern.substr(start));
    return alternatives;
}

// Detects '^' / '$' that are not at pattern boundaries.
static bool has_internal_anchor(const std::string & pattern) {
    bool in_class = false;
    for (size_t i = 0; i < pattern.size(); i++) {
        char c = pattern[i];
        if (c == '\\') {
            i++; // skip escaped char
        } else if (in_class) {
            if (c == ']') {
                in_class = false;
            }
        } else if (c == '[') {
            in_class = true;
        } else if (c == '^' || c == '$') {
            return true;
        }
    }
    return false;
}

class common_schema_converter {
private:
    friend class common_schema_info;
    friend std::string build_grammar(const std::function<void(const common_grammar_builder &)> & cb, const common_grammar_options & options);
    std::function<json(const std::string &)> _fetch_json;
    bool _dotall;
    std::map<std::string, std::string> _rules;
    std::unordered_map<std::string, json> _refs;
    std::unordered_set<std::string> _refs_being_resolved;
    std::vector<std::string> _errors;
    std::vector<std::string> _warnings;

    std::string _add_rule(const std::string & name, const std::string & rule) {
        std::string esc_name = regex_replace(name, INVALID_RULE_CHARS_RE, "-");
        if (_rules.find(esc_name) == _rules.end() || _rules[esc_name] == rule) {
            _rules[esc_name] = rule;
            return esc_name;
        }
        int i = 0;
        while (_rules.find(esc_name + std::to_string(i)) != _rules.end() && _rules[esc_name + std::to_string(i)] != rule) {
            i++;
        }
        std::string key = esc_name + std::to_string(i);
        _rules[key] = rule;
        return key;
    }

    std::string _generate_union_rule(const std::string & name, const std::vector<json> & alt_schemas) {
        std::vector<std::string> rules;
        rules.reserve(alt_schemas.size());
        for (size_t i = 0; i < alt_schemas.size(); i++) {
            rules.push_back(visit(alt_schemas[i], name + (name.empty() ? "alternative-" : "-") + std::to_string(i)));
        }
        return string_join(rules, " | ");
    }

    // Builds a rule for a regex body; missing anchors become `char*` prefix/suffix.
    std::string _pattern_rule(const std::string & body, const std::string & name, bool start_anchor, bool end_anchor) {
        // Empty unanchored body matches any string.
        if (body.empty() && !(start_anchor && end_anchor)) {
            return _add_primitive("string", PRIMITIVE_RULES.at("string"));
        }

        std::string char_rule;
        if (!start_anchor || !end_anchor) {
            char_rule = _add_primitive("char", PRIMITIVE_RULES.at("char"));
        }

        std::string rule = "\"\\\"\" ";
        if (!start_anchor) {
            rule += char_rule + "* ";
        }
        rule += "(" + _pattern_body_to_grammar(body, name) + ")";
        if (!end_anchor) {
            rule += " " + char_rule + "*";
        }
        rule += " \"\\\"\" space";
        return rule;
    }

    std::string _visit_pattern(const std::string & pattern, const std::string & name) {
        auto fallback = [&](const char * reason) {
            _warnings.push_back("Pattern " + pattern + " is not supported (" + reason + "), accepting any string");
            return _add_rule(name, _add_primitive("string", PRIMITIVE_RULES.at("string")));
        };

        // Each top-level alternative may have its own anchors.
        struct alternative {
            std::string body;
            bool start_anchor;
            bool end_anchor;
        };
        std::vector<alternative> alternatives;
        for (const auto & raw : split_top_level_alternatives(pattern)) {
            bool alt_start_anchor = !raw.empty() && raw.front() == '^';
            bool alt_end_anchor   = !raw.empty() && raw.back() == '$' && !is_escaped(raw, raw.size() - 1);

            std::string body = raw;
            if (alt_start_anchor) {
                body.erase(0, 1);
            }
            if (alt_end_anchor) {
                body.pop_back();
            }
            if (has_internal_anchor(body)) {
                return fallback("anchor inside the pattern");
            }
            alternatives.push_back({body, alt_start_anchor, alt_end_anchor});
        }

        std::vector<std::string> rules;
        for (const auto & alt : alternatives) {
            rules.push_back(_pattern_rule(alt.body, name, alt.start_anchor, alt.end_anchor));
        }
        return _add_rule(name, string_join(rules, " | "));
    }

    std::string _pattern_body_to_grammar(const std::string & sub_pattern, const std::string & name) {
        std::unordered_map<std::string, std::string> sub_rule_ids;

        size_t i = 0;
        size_t length = sub_pattern.length();

        using literal_or_rule = std::pair<std::string, bool>;
        auto to_rule = [&](const literal_or_rule & ls) {
            auto is_literal = ls.second;
            auto s = ls.first;
            return is_literal ? "\"" + s + "\"" : s;
        };
        std::function<literal_or_rule()> transform = [&]() -> literal_or_rule {
            size_t start = i;
            std::vector<literal_or_rule> seq;

            auto get_dot = [&]() {
                std::string rule;
                if (_dotall) {
                    rule = "[\\U00000000-\\U0010FFFF]";
                } else {
                    rule = "[^\\x0A\\x0D]";
                }
                return _add_rule("dot", rule);
            };

            // Joins the sequence, merging consecutive literals together.
            auto join_seq = [&]() {
                std::vector<literal_or_rule> ret;

                std::string literal;
                auto flush_literal = [&]() {
                    if (literal.empty()) {
                        return false;
                    }
                    ret.emplace_back(literal, true);
                    literal.clear();
                    return true;
                };

                for (const auto & item : seq) {
                    auto is_literal = item.second;
                    if (is_literal) {
                        literal += item.first;
                    } else {
                        flush_literal();
                        ret.push_back(item);
                    }
                }
                flush_literal();

                std::vector<std::string> results;
                results.reserve(ret.size());
                for (const auto & item : ret) {
                    results.push_back(to_rule(item));
                }
                return std::make_pair(string_join(results, " "), false);
            };

            while (i < length) {
                char c = sub_pattern[i];
                if (c == '.') {
                    seq.emplace_back(get_dot(), false);
                    i++;
                } else if (c == '(') {
                    i++;
                    if (i < length && sub_pattern[i] == '?') {
                        if (i + 1 < length && sub_pattern[i + 1] == ':') {
                            i += 2; // skip "?:" for non-capturing group, treat as regular group
                        } else {
                            // lookahead/lookbehind (?=, ?!, ?<=, ?<!) - not supported
                            _warnings.push_back("Unsupported pattern syntax");
                            // skip to matching ')' to avoid UB on empty seq
                            int depth = 1;
                            while (i < length && depth > 0) {
                                if (sub_pattern[i] == '\\' && i + 1 < length) {
                                    i += 2; // skip escaped character
                                } else {
                                    if (sub_pattern[i] == '(') depth++;
                                    else if (sub_pattern[i] == ')') depth--;
                                    i++;
                                }
                            }
                            continue;
                        }
                    }
                    seq.emplace_back("(" + to_rule(transform()) + ")", false);
                } else if (c == ')') {
                    i++;
                    if (start > 0 && sub_pattern[start - 1] != '(' && (start < 2 || sub_pattern[start - 2] != '?' || sub_pattern[start - 1] != ':')) {
                        _errors.push_back("Unbalanced parentheses");
                    }
                    return join_seq();
                } else if (c == '[') {
                    std::string square_brackets = std::string(1, c);
                    i++;
                    while (i < length && sub_pattern[i] != ']') {
                        if (sub_pattern[i] == '\\') {
                            square_brackets += sub_pattern.substr(i, 2);
                            i += 2;
                        } else {
                            square_brackets += sub_pattern[i];
                            i++;
                        }
                    }
                    if (i >= length) {
                        _errors.push_back("Unbalanced square brackets");
                    }
                    square_brackets += ']';
                    i++;
                    seq.emplace_back(square_brackets, false);
                } else if (c == '|') {
                    seq.emplace_back("|", false);
                    i++;
                } else if (c == '*' || c == '+' || c == '?') {
                    seq.back() = std::make_pair(to_rule(seq.back()) + c, false);
                    i++;
                } else if (c == '{') {
                    std::string curly_brackets = std::string(1, c);
                    i++;
                    while (i < length && sub_pattern[i] != '}') {
                        curly_brackets += sub_pattern[i];
                        i++;
                    }
                    if (i >= length) {
                        _errors.push_back("Unbalanced curly brackets");
                    }
                    curly_brackets += '}';
                    i++;
                    auto nums = string_split(curly_brackets.substr(1, curly_brackets.length() - 2), ",");
                    int min_times = 0;
                    int max_times = std::numeric_limits<int>::max();
                    try {
                        if (nums.size() == 1) {
                            min_times = max_times = std::stoi(nums[0]);
                        } else if (nums.size() != 2) {
                            _errors.push_back("Wrong number of values in curly brackets");
                        } else {
                            if (!nums[0].empty()) {
                                min_times = std::stoi(nums[0]);
                            }
                            if (!nums[1].empty()) {
                                max_times = std::stoi(nums[1]);
                            }
                        }
                    } catch (const std::invalid_argument & e) {
                        _errors.push_back("Invalid number in curly brackets");
                        return std::make_pair("", false);
                    }
                    auto &last = seq.back();
                    auto &sub = last.first;
                    auto sub_is_literal = last.second;

                    if (!sub_is_literal) {
                        std::string & sub_id = sub_rule_ids[sub];
                        if (sub_id.empty()) {
                            sub_id = _add_rule(name + "-" + std::to_string(sub_rule_ids.size()), sub);
                        }
                        sub = sub_id;
                    }
                    seq.back().first = build_repetition(
                        sub_is_literal ? "\"" + sub + "\"" : sub,
                        min_times,
                        max_times,
                        ""
                    );
                    seq.back().second = false;
                } else {
                    std::string literal;
                    auto is_non_literal = [&](char c) {
                        return NON_LITERAL_SET.find(c) != NON_LITERAL_SET.end();
                    };
                    while (i < length) {
                        if (sub_pattern[i] == '\\' && i < length - 1) {
                            char next = sub_pattern[i + 1];
                            if (ESCAPED_IN_REGEXPS_BUT_NOT_IN_LITERALS.find(next) != ESCAPED_IN_REGEXPS_BUT_NOT_IN_LITERALS.end()) {
                                i++;
                                literal += sub_pattern[i];
                                i++;
                            } else {
                                literal += sub_pattern.substr(i, 2);
                                i += 2;
                            }
                        } else if (sub_pattern[i] == '"') {
                            literal += "\\\"";
                            i++;
                        } else if (!is_non_literal(sub_pattern[i]) &&
                                (i == length - 1 || literal.empty() || sub_pattern[i + 1] == '.' || !is_non_literal(sub_pattern[i + 1]))) {
                            literal += sub_pattern[i];
                            i++;
                        } else {
                            break;
                        }
                    }
                    if (!literal.empty()) {
                        seq.emplace_back(literal, true);
                    }
                }
            }
            return join_seq();
        };
        return to_rule(transform());
    }

    /*
        Returns a rule that matches a JSON string that is none of the provided strings

        not_strings({"a"})
            -> ["] ( [a] char+ | [^"a] char* )? ["] space
        not_strings({"and", "also"})
            -> ["] ( [a] ([l] ([s] ([o] char+ | [^"o] char*) | [^"s] char*) | [n] ([d] char+ | [^"d] char*) | [^"ln] char*) | [^"a] char* )? ["] space
    */
    std::string _not_strings(const std::vector<std::string> & strings) {

        struct TrieNode {
            std::map<char, TrieNode> children;
            bool is_end_of_string;

            TrieNode() : is_end_of_string(false) {}

            void insert(const std::string & string) {
                auto *node = this;
                for (char c : string) {
                    node = &node->children[c];
                }
                node->is_end_of_string = true;
            }
        };

        TrieNode trie;
        for (const auto & s : strings) {
            trie.insert(s);
        }

        std::string char_rule = _add_primitive("char", PRIMITIVE_RULES.at("char"));
        std::ostringstream out;
        out << "[\"] ( ";
        std::function<void(const TrieNode &)> visit = [&](const TrieNode & node) {
            std::ostringstream rejects;
            auto first = true;
            for (const auto & kv : node.children) {
                rejects << kv.first;
                if (first) {
                    first = false;
                } else {
                    out << " | ";
                }
                out << "[" << kv.first << "]";
                if (!kv.second.children.empty()) {
                    out << " (";
                    visit(kv.second);
                    out << ")";
                } else if (kv.second.is_end_of_string) {
                    out << " " << char_rule << "+";
                }
            }
            if (!node.children.empty()) {
                if (!first) {
                    out << " | ";
                }
                out << "[^\"" << rejects.str() << "] " << char_rule << "*";
            }
        };
        visit(trie);

        out << " )";
        if (!trie.is_end_of_string) {
            out << "?";
        }
        out << " [\"] space";
        return out.str();
    }

    std::string _resolve_ref(const std::string & ref) {
        auto it = ref.find('#');
        std::string ref_fragment = it != std::string::npos ? ref.substr(it + 1) : ref;
        static const std::regex nonalphanumeric_regex(R"([^a-zA-Z0-9-]+)");
        std::string ref_name = "ref" + std::regex_replace(ref_fragment, nonalphanumeric_regex, "-");
        if (_rules.find(ref_name) == _rules.end() && _refs_being_resolved.find(ref) == _refs_being_resolved.end()) {
            _refs_being_resolved.insert(ref);
            json resolved = _refs[ref];
            ref_name = visit(resolved, ref_name);
            _refs_being_resolved.erase(ref);
        }
        return ref_name;
    }

    std::string _build_object_rule(
        const std::vector<std::pair<std::string, json>> & properties,
        const std::unordered_set<std::string> & required,
        const std::string & name,
        const json & additional_properties)
    {
        std::vector<std::string> required_props;
        std::vector<std::string> optional_props;
        std::unordered_map<std::string, std::string> prop_kv_rule_names;
        std::vector<std::string> prop_names;
        for (const auto & kv : properties) {
            const auto &prop_name = kv.first;
            const auto &prop_schema = kv.second;

            std::string prop_rule_name = visit(prop_schema, name + (name.empty() ? "" : "-") + prop_name);
            prop_kv_rule_names[prop_name] = _add_rule(
                name + (name.empty() ? "" : "-") + prop_name + "-kv",
                format_literal(json(prop_name).dump()) + " space \":\" space " + prop_rule_name
            );
            if (required.find(prop_name) != required.end()) {
                required_props.push_back(prop_name);
            } else {
                optional_props.push_back(prop_name);
            }
            prop_names.push_back(prop_name);
        }
        if ((additional_properties.is_boolean() && additional_properties.get<bool>()) || additional_properties.is_object()) {
            std::string sub_name = name + (name.empty() ? "" : "-") + "additional";
            std::string value_rule =
                additional_properties.is_object() ? visit(additional_properties, sub_name + "-value")
                : _add_primitive("value", PRIMITIVE_RULES.at("value"));

            auto key_rule =
                prop_names.empty() ? _add_primitive("string", PRIMITIVE_RULES.at("string"))
                : _add_rule(sub_name + "-k", _not_strings(prop_names));
            std::string kv_rule = _add_rule(sub_name + "-kv", key_rule + " \":\" space " + value_rule);
            prop_kv_rule_names["*"] = kv_rule;
            optional_props.push_back("*");
        }

        std::string rule = "\"{\" space ";
        for (size_t i = 0; i < required_props.size(); i++) {
            if (i > 0) {
                rule += " \",\" space ";
            }
            rule += prop_kv_rule_names[required_props[i]];
        }

        if (!optional_props.empty()) {
            rule += " (";
            if (!required_props.empty()) {
                rule += " \",\" space ( ";
            }

            std::function<std::string(const std::vector<std::string> &, bool)> get_recursive_refs = [&](const std::vector<std::string> & ks, bool first_is_optional) {
                std::string res;
                if (ks.empty()) {
                    return res;
                }
                const std::string& k = ks[0];
                std::string kv_rule_name = prop_kv_rule_names[k];
                std::string comma_ref = "( \",\" space " + kv_rule_name + " )";
                if (first_is_optional) {
                    res = comma_ref + (k == "*" ? "*" : "?");
                } else {
                    res = kv_rule_name + (k == "*" ? " " + comma_ref + "*" : "");
                }
                if (ks.size() > 1) {
                    res += " " + _add_rule(
                        name + (name.empty() ? "" : "-") + k + "-rest",
                        get_recursive_refs(std::vector<std::string>(ks.begin() + 1, ks.end()), true)
                    );
                }
                return res;
            };

            for (size_t i = 0; i < optional_props.size(); i++) {
                if (i > 0) {
                    rule += " | ";
                }
                rule += get_recursive_refs(std::vector<std::string>(optional_props.begin() + i, optional_props.end()), false);
            }
            if (!required_props.empty()) {
                rule += " )";
            }
            rule += " )?";
        }

        rule += " \"}\" space";

        return rule;
    }

    std::string _add_primitive(const std::string & name, const BuiltinRule & rule) {
        auto n = _add_rule(name, rule.content);
        for (const auto & dep : rule.deps) {
            BuiltinRule dep_rule;
            auto it = PRIMITIVE_RULES.find(dep);
            if (it == PRIMITIVE_RULES.end()) {
                it = STRING_FORMAT_RULES.find(dep);
                if (it == STRING_FORMAT_RULES.end()) {
                    _errors.push_back("Rule " + dep + " not known");
                    continue;
                }
            }
            if (_rules.find(dep) == _rules.end()) {
                _add_primitive(dep, it->second);
            }
        }
        return n;
    }

public:
    common_schema_converter(
        const std::function<json(const std::string &)> & fetch_json,
        bool dotall)
          : _fetch_json(fetch_json), _dotall(dotall)
    {
        _rules["space"] = SPACE_RULE;
    }

    void resolve_refs(json & schema, const std::string & url) {
        /*
        * Resolves all $ref fields in the given schema, fetching any remote schemas,
        * replacing each $ref with absolute reference URL and populates _refs with the
        * respective referenced (sub)schema dictionaries.
        */
        std::function<void(json &)> visit_refs = [&](json & n) {
            if (n.is_array()) {
                for (auto & x : n) {
                    visit_refs(x);
                }
            } else if (n.is_object()) {
                if (n.contains("$ref")) {
                    std::string ref = n["$ref"];
                    if (_refs.find(ref) == _refs.end()) {
                        json target;
                        if (ref.find("https://") == 0) {
                            std::string base_url = ref.substr(0, ref.find('#'));
                            auto it = _refs.find(base_url);
                            if (it != _refs.end()) {
                                target = it->second;
                            } else {
                                // Fetch the referenced schema and resolve its refs
                                auto referenced = _fetch_json(ref);
                                resolve_refs(referenced, base_url);
                                _refs[base_url] = referenced;
                            }
                            if (ref.find('#') == std::string::npos || ref.substr(ref.find('#') + 1).empty()) {
                                return;
                            }
                        } else if (ref.find("#/") == 0) {
                            target = schema;
                            n["$ref"] = url + ref;
                            ref = url + ref;
                        } else {
                            _errors.push_back("Unsupported ref: " + ref);
                            return;
                        }
                        std::string pointer = ref.substr(ref.find('#') + 1);
                        std::vector<std::string> tokens = string_split(pointer, "/");
                        for (size_t i = 1; i < tokens.size(); ++i) {
                            const std::string& sel = tokens[i];
                            if (target.is_object() && target.contains(sel)) {
                                target = target[sel];
                            } else if (target.is_array()) {
                                size_t sel_index;
                                try {
                                    sel_index = std::stoull(sel);
                                } catch (const std::invalid_argument & e) {
                                    sel_index = target.size();
                                }
                                if (sel_index >= target.size()) {
                                    _errors.push_back("Error resolving ref " + ref + ": " + sel + " not in " + target.dump());
                                    return;
                                }
                                target = target[sel_index];
                            } else {
                                _errors.push_back("Error resolving ref " + ref + ": " + sel + " not in " + target.dump());
                                return;
                            }
                        }
                        _refs[ref] = target;
                    }
                } else {
                    for (const auto & kv : n.items()) {
                        visit_refs(kv.value());
                    }
                }
            }
        };

        visit_refs(schema);
    }

    static std::string _generate_constant_rule(const json & value) {
        return format_literal(value.dump());
    }

    std::string visit(const json & schema, const std::string & name) {
        json schema_type = schema.contains("type") ? schema["type"] : json();
        std::string schema_format = schema.contains("format") ? schema["format"].get<std::string>() : "";
        std::string rule_name = is_reserved_name(name) ? name + "-" : name.empty() ? "root" : name;

        if (schema.contains("$ref")) {
            return _add_rule(rule_name, _resolve_ref(schema["$ref"]));
        }
        if (schema.contains("oneOf") || schema.contains("anyOf")) {
            std::vector<json> alt_schemas = schema.contains("oneOf") ? schema["oneOf"].get<std::vector<json>>() : schema["anyOf"].get<std::vector<json>>();
            return _add_rule(rule_name, _generate_union_rule(name, alt_schemas));
        }
        if (schema_type.is_array()) {
            std::vector<json> schema_types;
            for (const auto & t : schema_type) {
                json schema_copy(schema);
                schema_copy["type"] = t;
                schema_types.push_back(schema_copy);
            }
            return _add_rule(rule_name, _generate_union_rule(name, schema_types));
        }
        if (schema.contains("const")) {
            return _add_rule(rule_name, _generate_constant_rule(schema["const"]) + " space");
        }
        if (schema.contains("enum")) {
            std::vector<std::string> enum_values;
            for (const auto & v : schema["enum"]) {
                enum_values.push_back(_generate_constant_rule(v));
            }
            return _add_rule(rule_name, "(" + string_join(enum_values, " | ") + ") space");
        }
        if ((schema_type.is_null() || schema_type == "object")
                && (schema.contains("properties") ||
                    (schema.contains("additionalProperties") && schema["additionalProperties"] != true))) {
            std::unordered_set<std::string> required;
            if (schema.contains("required") && schema["required"].is_array()) {
                for (const auto & item : schema["required"]) {
                    if (item.is_string()) {
                        required.insert(item.get<std::string>());
                    }
                }
            }
            std::vector<std::pair<std::string, json>> properties;
            if (schema.contains("properties")) {
                for (const auto & prop : schema["properties"].items()) {
                    properties.emplace_back(prop.key(), prop.value());
                }
            }
            return _add_rule(rule_name,
                _build_object_rule(
                    properties, required, name,
                    schema.contains("additionalProperties") ? schema["additionalProperties"] : json()));
        }
        if ((schema_type.is_null() || schema_type == "object" || schema_type == "string") && schema.contains("allOf")) {
            std::unordered_set<std::string> required;
            std::vector<std::pair<std::string, json>> properties;
            std::map<std::string, size_t> enum_values;
            const std::string& hybrid_name = name;
            std::function<void(const json &, bool)> add_component = [&](const json & comp_schema, bool is_required) {
                if (comp_schema.contains("$ref")) {
                    add_component(_refs[comp_schema["$ref"]], is_required);
                } else if (comp_schema.contains("properties")) {
                    for (const auto & prop : comp_schema["properties"].items()) {
                        properties.emplace_back(prop.key(), prop.value());
                        if (is_required) {
                            required.insert(prop.key());
                        }
                    }
                } else if (comp_schema.contains("enum")) {
                    for (const auto & v : comp_schema["enum"]) {
                        const auto rule = _generate_constant_rule(v);
                        if (enum_values.find(rule) == enum_values.end()) {
                            enum_values[rule] = 0;
                        }
                        enum_values[rule] += 1;
                    }
                } else {
                  // todo warning
                }
            };
            for (const auto & t : schema["allOf"]) {
                if (t.contains("anyOf")) {
                    for (const auto & tt : t["anyOf"]) {
                        add_component(tt, false);
                    }
                } else {
                    add_component(t, true);
                }
            }
            if (!enum_values.empty()) {
                std::vector<std::string> enum_intersection;
                for (const auto & p : enum_values) {
                    if (p.second == schema["allOf"].size()) {
                        enum_intersection.push_back(p.first);
                    }
                }
                if (!enum_intersection.empty()) {
                    return _add_rule(rule_name, "(" + string_join(enum_intersection, " | ") + ") space");
                }
            }
            return _add_rule(rule_name, _build_object_rule(properties, required, hybrid_name, json()));
        }
        if ((schema_type.is_null() || schema_type == "array") && (schema.contains("items") || schema.contains("prefixItems"))) {
            json items = schema.contains("items") ? schema["items"] : schema["prefixItems"];
            if (items.is_array()) {
                std::string rule = "\"[\" space ";
                for (size_t i = 0; i < items.size(); i++) {
                    if (i > 0) {
                        rule += " \",\" space ";
                    }
                    rule += visit(items[i], name + (name.empty() ? "" : "-") + "tuple-" + std::to_string(i));
                }
                rule += " \"]\" space";
                return _add_rule(rule_name, rule);
            }
            std::string item_rule_name = visit(items, name + (name.empty() ? "" : "-") + "item");
            int min_items = schema.contains("minItems") ? schema["minItems"].get<int>() : 0;
            json max_items_json = schema.contains("maxItems") ? schema["maxItems"] : json();
            int max_items = max_items_json.is_number_integer() ? max_items_json.get<int>() : std::numeric_limits<int>::max();

            return _add_rule(rule_name, "\"[\" space " + build_repetition(item_rule_name, min_items, max_items, "\",\" space") + " \"]\" space");
        }
        if ((schema_type.is_null() || schema_type == "string") && schema.contains("pattern")) {
            return _visit_pattern(schema["pattern"], rule_name);
        }
        if ((schema_type.is_null() || schema_type == "string") && std::regex_match(schema_format, std::regex("^uuid[1-5]?$"))) {
            return _add_primitive(rule_name == "root" ? "root" : schema_format, PRIMITIVE_RULES.at("uuid"));
        }
        if ((schema_type.is_null() || schema_type == "string") && STRING_FORMAT_RULES.find(schema_format + "-string") != STRING_FORMAT_RULES.end()) {
            auto prim_name = schema_format + "-string";
            return _add_rule(rule_name, _add_primitive(prim_name, STRING_FORMAT_RULES.at(prim_name)));
        }
        if (schema_type == "string" && (schema.contains("minLength") || schema.contains("maxLength"))) {
            std::string char_rule = _add_primitive("char", PRIMITIVE_RULES.at("char"));
            int min_len = schema.contains("minLength") ? schema["minLength"].get<int>() : 0;
            int max_len = schema.contains("maxLength") ? schema["maxLength"].get<int>() : std::numeric_limits<int>::max();
            return _add_rule(rule_name, "\"\\\"\" " + build_repetition(char_rule, min_len, max_len) + " \"\\\"\" space");
        }
        if (schema_type == "integer" && (schema.contains("minimum") || schema.contains("exclusiveMinimum") || schema.contains("maximum") || schema.contains("exclusiveMaximum"))) {
            int64_t min_value = std::numeric_limits<int64_t>::min();
            int64_t max_value = std::numeric_limits<int64_t>::max();
            if (schema.contains("minimum")) {
                min_value = schema["minimum"].get<int64_t>();
            } else if (schema.contains("exclusiveMinimum")) {
                min_value = schema["exclusiveMinimum"].get<int64_t>() + 1;
            }
            if (schema.contains("maximum")) {
                max_value = schema["maximum"].get<int64_t>();
            } else if (schema.contains("exclusiveMaximum")) {
                max_value = schema["exclusiveMaximum"].get<int64_t>() - 1;
            }
            std::stringstream out;
            out << "(";
            build_min_max_int(min_value, max_value, out);
            out << ") space";
            return _add_rule(rule_name, out.str());
        }
        if (schema.empty() || schema_type == "object") {
            return _add_rule(rule_name, _add_primitive("object", PRIMITIVE_RULES.at("object")));
        }
        if (schema_type.is_null() && schema.is_object()) {
            // No type constraint and no recognized structural keywords (e.g. {"description": "..."}).
            // Per JSON Schema semantics this is equivalent to {} and accepts any value.
            return _add_rule(rule_name, _add_primitive("value", PRIMITIVE_RULES.at("value")));
        }
        if (!schema_type.is_string() || PRIMITIVE_RULES.find(schema_type.get<std::string>()) == PRIMITIVE_RULES.end()) {
            _errors.push_back("Unrecognized schema: " + schema.dump());
            return "";
        }
        // TODO: support minimum, maximum, exclusiveMinimum, exclusiveMaximum at least for zero
        return _add_primitive(rule_name == "root" ? "root" : schema_type.get<std::string>(), PRIMITIVE_RULES.at(schema_type.get<std::string>()));
    }

    void check_errors() {
        if (!_errors.empty()) {
            throw std::invalid_argument("JSON schema conversion failed:\n" + string_join(_errors, "\n"));
        }
        if (!_warnings.empty()) {
            fprintf(stderr, "WARNING: JSON schema conversion was incomplete: %s\n", string_join(_warnings, "; ").c_str());
        }
    }

    std::string format_grammar() {
        std::stringstream ss;
        for (const auto & kv : _rules) {
            ss << kv.first << " ::= " << kv.second << '\n';
        }
        return ss.str();
    }
};

// common_schema_info implementation (pimpl)

common_schema_info::common_schema_info()
    : impl_(std::make_unique<common_schema_converter>(
        [](const std::string &) { return json(); },
        false)) {}

common_schema_info::~common_schema_info() = default;

common_schema_info::common_schema_info(common_schema_info &&) noexcept = default;
common_schema_info & common_schema_info::operator=(common_schema_info &&) noexcept = default;

void common_schema_info::resolve_refs(nlohmann::ordered_json & schema) {
    impl_->resolve_refs(schema, "");
}

// Determines if a JSON schema can resolve to a string type through any path.
// Some models emit raw string values rather than JSON-encoded strings for string parameters.
// If any branch of the schema (via oneOf, anyOf, $ref, etc.) permits a string, this returns
// true, allowing callers to handle the value as a raw string for simplicity.
bool common_schema_info::resolves_to_string(const nlohmann::ordered_json & schema) {
    std::unordered_set<std::string> visited_refs;

    std::function<bool(const json &)> check = [&](const json & s) -> bool {
        if (!s.is_object()) {
            return false;
        }

        // Handle $ref
        if (s.contains("$ref")) {
            const std::string & ref = s["$ref"];
            if (visited_refs.find(ref) != visited_refs.end()) {
                // Circular reference, assume not a string to be safe
                return false;
            }
            visited_refs.insert(ref);
            auto it = impl_->_refs.find(ref);
            if (it != impl_->_refs.end()) {
                return check(it->second);
            }
            return false;
        }

        // Check type field
        if (s.contains("type")) {
            const json & schema_type = s["type"];
            if (schema_type.is_string()) {
                if (schema_type == "string") {
                    return true;
                }
            } else if (schema_type.is_array()) {
                // Type can be an array like ["string", "null"]
                for (const auto & t : schema_type) {
                    if (t == "string") {
                        return true;
                    }
                }
            }
        }

        // Check oneOf/anyOf - if any alternative can be a string
        if (s.contains("oneOf")) {
            for (const auto & alt : s["oneOf"]) {
                if (check(alt)) {
                    return true;
                }
            }
        }
        if (s.contains("anyOf")) {
            for (const auto & alt : s["anyOf"]) {
                if (check(alt)) {
                    return true;
                }
            }
        }

        // Check allOf - all components must be compatible with string type
        if (s.contains("allOf")) {
            bool all_string = true;
            for (const auto & component : s["allOf"]) {
                if (!check(component)) {
                    all_string = false;
                    break;
                }
            }
            if (all_string) {
                return true;
            }
        }

        // Check const - if the constant value is a string
        if (s.contains("const")) {
            if (s["const"].is_string()) {
                return true;
            }
        }

        // Check enum - if any enum value is a string
        if (s.contains("enum")) {
            for (const auto & val : s["enum"]) {
                if (val.is_string()) {
                    return true;
                }
            }
        }

        // String-specific keywords imply string type
        if (s.contains("pattern") || s.contains("minLength") || s.contains("maxLength")) {
            return true;
        }

        // Check format - many formats imply string
        if (s.contains("format")) {
            const std::string & fmt = s["format"];
            if (fmt == "date" || fmt == "time" || fmt == "date-time" ||
                fmt == "uri" || fmt == "email" || fmt == "hostname" ||
                fmt == "ipv4" || fmt == "ipv6" || fmt == "uuid" ||
                fmt.find("uuid") == 0) {
                return true;
            }
        }

        return false;
    };

    return check(schema);
}

std::string json_schema_to_grammar(const json & schema, bool force_gbnf) {
#ifdef LLAMA_USE_LLGUIDANCE
    if (!force_gbnf) {
        return "%llguidance {}\nstart: %json " + schema.dump();
    }
#else
    (void)force_gbnf;
#endif // LLAMA_USE_LLGUIDANCE
    return build_grammar([&](const common_grammar_builder & callbacks) {
        auto copy = schema;
        callbacks.resolve_refs(copy);
        callbacks.add_schema("", copy);
    });
}

std::string build_grammar(const std::function<void(const common_grammar_builder &)> & cb, const common_grammar_options & options) {
    common_schema_converter converter([&](const std::string &) { return json(); }, options.dotall);
    common_grammar_builder builder {
        /* .add_rule = */ [&](const std::string & name, const std::string & rule) {
            return converter._add_rule(name, rule);
        },
        /* .add_schema = */ [&](const std::string & name, const nlohmann::ordered_json & schema) {
            return converter.visit(schema, name == "root" ? "" : name);
        },
        /* .resolve_refs = */ [&](nlohmann::ordered_json & schema) {
            converter.resolve_refs(schema, "");
        }
    };
    cb(builder);
    converter.check_errors();
    return converter.format_grammar();
}


FILE examples/server/server-context.cpp (excerpt)
#include "server-context.h"
#include "server-chat.h"
#include "server-common.h"
#include "server-task.h"
#include "server-queue.h"

#include "common.h"
#include "llama.h"
#include "llama-spec-features.h"
#include "log.h"
#include "sampling.h"
#include "speculative.h"
#include "mtmd.h"
#include "mtmd-helper.h"

#include <fstream>
#include <iostream>
#include <regex>
#include <exception>
#include <unordered_map>

// scratch buffer for the text history without media positions (the main loop is single-threaded)
static std::vector<llama_token> spec_text_scratch;

// DFlash/DSpark (draft model family) and MTP stages work with multimodal
static bool server_speculative_multimodal_supported(const common_params_speculative & params) {
    const auto stages = params.get_resolved_stages();
    if (stages.empty()) {
        return true;
    }
    for (const auto & stage : stages) {
        // self-speculation (ngram-*/suffix) only works on text tokens -> allowed with mtmd,
        // the history is passed without media positions (server_tokens::get_text_tokens_for_spec)
        if (stage.type != COMMON_SPECULATIVE_TYPE_MTP &&
                !common_speculative_type_is_dflash_family(stage.type) &&
                stage.type != COMMON_SPECULATIVE_TYPE_NGRAM_SIMPLE &&
                stage.type != COMMON_SPECULATIVE_TYPE_NGRAM_MAP_K &&
                stage.type != COMMON_SPECULATIVE_TYPE_NGRAM_MAP_K4V &&
                stage.type != COMMON_SPECULATIVE_TYPE_NGRAM_MOD &&
                stage.type != COMMON_SPECULATIVE_TYPE_NGRAM_CACHE &&
                stage.type != COMMON_SPECULATIVE_TYPE_SUFFIX) {
            return false;
        }
    }
    return true;
}

// ---- context-checkpoint disk spill (NVMe offload for checkpoint RAM) ----
// A spilled entry keeps positions + spill_path with empty data; restore
// reloads from disk (slot-checkpoint file format), failures fall back to
// full reprocessing (status quo). Spill victims are picked by the same
// variance-eviction rule create_checkpoint uses for cap eviction.
#include <cstdio>
#include <filesystem>

static std::list<server_prompt_checkpoint>::iterator drop_checkpoint_entry(
        std::list<server_prompt_checkpoint> & ckpts,
        std::list<server_prompt_checkpoint>::iterator it) {
    if (!it->spill_path.empty()) {
        remove(it->spill_path.c_str());
    }
    return ckpts.erase(it);
}

static void clear_checkpoints_and_spill(std::list<server_prompt_checkpoint> & ckpts) {
    for (auto & c : ckpts) {
        if (!c.spill_path.empty()) {
            remove(c.spill_path.c_str());
        }
    }
    ckpts.clear();
}

static void server_prompt_checkpoint_update(server_prompt_checkpoint & ckpt, llama_context * ctx, int id, int64_t n_tokens, llama_pos pos_min, llama_pos pos_max) {
    ckpt.pos_min = pos_min;
    ckpt.pos_max = pos_max;
    ckpt.n_tokens = n_tokens;

    const size_t checkpoint_size = llama_state_seq_get_size(ctx, id, LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY);
    ckpt.data.resize(checkpoint_size);

    const size_t n = llama_state_seq_get_data(ctx, ckpt.data.data(), ckpt.data.size(), id, LLAMA_STATE_SEQ_FLAGS_PARTIAL_ONLY);
    if (n != checkpoint_size) {
        GGML_ABORT("checkpoint size mismatch: expected %zu, got %zu\n", checkpoint_size, n);
    }
}

static void log_text(const gpt_params & params_base, const std::string & text) {
    if (params_base.minilog) {
        LOG_TEE("%s\n", text.c_str());
    }
}

static bool server_slot_prompt_batch_overlaps(
        const server_slot & slot,
        int32_t batch_i0,
        int32_t batch_i1) {
    if (slot.prompt_batch_i0 < 0 || slot.prompt_batch_i1 <= slot.prompt_batch_i0) {
        return false;
    }

    return slot.prompt_batch_i0 < batch_i1 && batch_i0 < slot.prompt_batch_i1;
}
struct server_mtp_warmup {
    llama_context * ctx_tgt;
    server_slot   * slot;
};

static int32_t server_mtp_media_warmup_callback(void * user_data, const llama_batch * batch) {
    auto * data = static_cast<server_mtp_warmup *>(user_data);
    if (data == nullptr || data->slot == nullptr) {
        return 0;
    }

    return batch != nullptr
        ? common_speculative_on_target_seq_batch(data->slot->spec, data->ctx_tgt, *batch, data->slot->id, true)
        : 0;
}

static bool server_response_needs_chat_parse(oaicompat_type oaicompat) {
    return oaicompat == OAICOMPAT_TYPE_CHAT ||
        oaicompat == OAICOMPAT_TYPE_ANTHROPIC ||
        oaicompat == OAICOMPAT_TYPE_RESP;
}

static bool server_speculative_uses_target_features(const common_params_speculative & spec) {
    return spec.uses_target_features();
}

static bool server_speculative_requires_single_slot(const common_params_speculative & spec) {
    return spec.has_stage_chain();
}

static bool server_speculative_same_stage_types(
        const common_params_speculative & lhs,
        const common_params_speculative & rhs) {
    const auto lhs_stages = lhs.get_resolved_stages();
    const auto rhs_stages = rhs.get_resolved_stages();

    if (lhs_stages.size() != rhs_stages.size()) {
        return false;
    }

    for (size_t i = 0; i < lhs_stages.size(); ++i) {
        if (lhs_stages[i].type != rhs_stages[i].type) {
            return false;
        }
    }

    return true;
}

static void server_reject_dead_speculative_request_overrides(const json & data) {
    if (json_value_ptr(data, "speculative.type") != nullptr) {
        throw std::runtime_error("Error: speculative.type request override is not supported; keep the startup stage types and use speculative.stages or speculative.n_max/n_min/p_min");
    }

    if (json_value_ptr(data, "speculative.ngram_size_n") != nullptr ||
        json_value_ptr(data, "speculative.ngram_size_m") != nullptr ||
        json_value_ptr(data, "speculative.ngram_min_hits") != nullptr ||
        json_value_ptr(data, "speculative.suffix_min_match_len") != nullptr ||
        json_value_ptr(data, "speculative.suffix_max_depth") != nullptr ||
        json_value_ptr(data, "speculative.suffix_corpus") != nullptr) {
        throw std::runtime_error("Error: structural speculative overrides are startup-only; per-request overrides only support speculative.n_max, speculative.n_min, speculative.p_min, and speculative.stages");
    }
}

static common_speculative_stage_params server_parse_speculative_stage_json(const json & stage_json) {
    if (!stage_json.is_object()) {
        throw std::runtime_error("Error: speculative.stages entries must be objects");
    }
    if (!stage_json.contains("type") || !stage_json["type"].is_string()) {
        throw std::runtime_error("Error: speculative.stages entries must include a string 'type'");
    }

    common_speculative_stage_params stage;
    stage.type = common_speculative_type_from_name(stage_json["type"].get<std::string>());
    if (stage.type == COMMON_SPECULATIVE_TYPE_COUNT) {
        throw std::runtime_error("Error: unknown speculative stage type in speculative.stages");
    }

    for (const auto & item : stage_json.items()) {
        if (item.key() == "type") {
            continue;
        }

        if (item.key() == "n_max") {
            stage.n_max = item.value().get<int32_t>();
            if (stage.n_max < 0) {
                throw std::runtime_error("Error: speculative.stages[].n_max must be >= 0");
            }
            continue;
        }

        if (item.key() == "n_min") {
            stage.n_min = item.value().get<int32_t>();
            if (stage.n_min < 0) {
                throw std::runtime_error("Error: speculative.stages[].n_min must be >= 0");
            }
            continue;
        }

        if (item.key() == "p_min") {
            stage.p_min = item.value().get<float>();
            if (stage.p_min < 0.0f) {
                throw std::runtime_error("Error: speculative.stages[].p_min must be >= 0");
            }
            continue;
        }

        if (item.key() == "heads" || item.key() == "mtp_heads") {
            stage.mtp_heads = item.value().get<int32_t>();
            if (stage.mtp_heads < 0) {
                throw std::runtime_error("Error: speculative.stages[].heads must be >= 0");
            }
            continue;
        }

        throw std::runtime_error("Error: per-request speculative.stages only support type, n_max, n_min, p_min, and heads; structural stage overrides are startup-only");
    }

    return stage;
}

server_context::~server_context() {
    // Speculative state may reference the live target context during teardown.
    for (server_slot& slot : slots) {
        if (slot.ctx_sampling != nullptr) {
            common_sampler_free(slot.ctx_sampling);
        }
        common_speculative_free(slot.spec);
        slot.spec = nullptr;
    }

    if (ctx) {
        llama_free(ctx);
        ctx = nullptr;
    }

    if (model) {
        llama_free_model(model);
        model = nullptr;
    }
    // Free multimodal
    mtmd_free(mctx);
    params_base.speculative.clear_dft();
    llama_batch_free(batch);
}

bool server_context::load_model(const gpt_params& params_) {
    params_base = params_;

    llama_init_result llama_init = llama_init_from_gpt_params(params_base);

    model = llama_init.model;
    ctx = llama_init.context;
    lora_adapters = llama_init.lora_adapters;

    if (model == nullptr) {
        LOG_ERROR("unable to load model", { {"model", params_base.model} });
        return false;
    }

    try {
        decision.init(model);
    } catch (const std::exception & e) {
        SRV_ERR("failed to init decision model: %s\n", e.what());
        return false;
    }

    n_ctx = llama_n_ctx(ctx);

    add_bos_token = llama_should_add_bos_token(model);
    has_eos_token = llama_add_eos_token(model) != 1;

    if (!common_speculative_prepare_startup(params_base, false)) {
        return false;
    }

    if (server_speculative_requires_single_slot(params_base.speculative) && params_base.n_parallel > 1) {
        LOG_ERROR("Speculative decoding is currently limited to a single server slot: restart with -np 1, or drop the --spec-type stage(s) to keep parallel slots.\n", {
            {"n_parallel", params_base.n_parallel},
            {"stage_chain", common_speculative_stage_chain_to_str(params_base.speculative)},
        });
        return false;
    }
    const bool has_draft_model = params_base.speculative.has_dft();
    std::string & mmproj_path = params_base.mmproj.path;
    if (!mmproj_path.empty()) {
        mtmd_context_params mparams = mtmd_context_params_default();
        mparams.use_gpu = params_base.mmproj_use_gpu;
        mparams.print_timings = false;
        mparams.n_threads = params_base.n_threads_mtmd != -1 ? params_base.n_threads_mtmd
                             : params_base.n_threads_batch != -1 ? params_base.n_threads_batch
                                                                 : params_base.n_threads;
        mparams.flash_attn_type = params_base.flash_attn ? LLAMA_FLASH_ATTN_TYPE_ENABLED : LLAMA_FLASH_ATTN_TYPE_DISABLED;
        mparams.verbosity = params_base.verbosity > 0 ? GGML_LOG_LEVEL_DEBUG : GGML_LOG_LEVEL_INFO;
        mparams.image_min_tokens = params_base.image_min_tokens;
        mparams.image_max_tokens = params_base.image_max_tokens;
        mparams.media_marker = get_media_marker();
        mctx = mtmd_init_from_file(mmproj_path.c_str(), model, mparams);
        if (mctx == nullptr) {
            LOG_ERROR("failed to load multimodal model, %s\n", mmproj_path.c_str());
            return false;
        }

        // non-causal: whole image must fit in one ubatch
        if (mtmd_decode_use_non_causal(mctx) && mtmd_get_image_max_tokens(mctx) > params_base.n_ubatch) {
            SRV_WRN("%s\n", "capping image tokens to n_ubatch for non-causal projector");
            mtmd_set_image_max_tokens(mctx, params_base.n_ubatch);
        }
        LOG_INFO("loaded multimodal model, %s\n", mmproj_path.c_str());

        //if (params.n_cache_reuse) {
        //    params_base.n_cache_reuse = 0;
        //    SRV_WRN("%s\n", "cache_reuse is not supported by multimodal, it will be disabled");
        //}

        if (has_draft_model) {
            SRV_WRN("%s\n", "draft-model speculative decode requested with multimodal; validated below");
        }

        if (!server_speculative_multimodal_supported(params_base.speculative)) {
            params_base.speculative.type = COMMON_SPECULATIVE_TYPE_NONE;
            params_base.speculative.stages.clear();
            params_base.has_mtp = false;
            SRV_WRN("%s\n", "speculative decoding is not supported by multimodal, it will be disabled");
        }
    }

    if (!common_speculative_finalize_startup(params_base, model)) {
        return false;
    }

    return true;
}

void server_context::init() {
    const int32_t n_ctx_slot = n_ctx / params_base.n_parallel;

    const char * model_arch = llama_model_arch_string(model);
    if (!params_base.use_jinja && model_arch != nullptr &&
            (std::string(model_arch) == "lfm2" || std::string(model_arch) == "lfm2moe")) {
        params_base.use_jinja = true;
        SRV_WRN("%s\n", "LFM2 model detected: enabling Jinja chat templates automatically");
    }

    if (!system_prompt.empty() &&
        (llama_model_is_deepseek4(model) || llama_model_is_openpangu(model))) {
        throw std::runtime_error("server system prompts are unsupported for openPangu and DeepSeek4 because seq_cp does not copy private cache state");
    }

    LOG_INFO("initializing slots", { {"n_slots", params_base.n_parallel} });

    if (params_base.has_mtp) {
        SRV_INF("%s\n", "MTP needs embeddings on decode, enabling");
        llama_set_embeddings(ctx, true);
    }

    const bool requested_spec = params_base.speculative.has_stage_chain();
    bool can_spec = true;
    if (!params_base.dry_run) {
        can_spec = common_speculative_is_compat(ctx);
    }
    if (!can_spec && requested_spec) {
        SRV_WRN("%s", "speculative decoding not supported by this context\n");
    }

    for (int i = 0; i < params_base.n_parallel; i++) {
        server_slot slot;

        slot.id = i;
        slot.ctx = ctx;
        slot.n_ctx = n_ctx_slot;
        slot.n_predict = params_base.n_predict;
        slot.mctx = mctx;
        slot.cache_tokens.has_mtmd = mctx != nullptr;
        slot.params.think_tokens = params_base.think_tokens;
        if (params_base.think_tokens.exclude) {
            SRV_WRN("Exclude reasoning tokens when selecting slot based on similarity: start: %s, end: %s\nuse `--reasoning-tokens none` to disable.\n", params_base.think_tokens.begin.c_str(), params_base.think_tokens.end.c_str() );
        }
        else {
            SRV_WRN("%s", "Include reasoning tokens when selecting slot based on similarity\nuse `--reasoning-tokens auto` to exclude reasoning tokens.\n");
        }
        LOG_INFO("new slot", {
            {"id_slot",    slot.id},
            {"n_ctx_slot", slot.n_ctx}
            });

        int ga_n = params_base.grp_attn_n;
        int ga_w = params_base.grp_attn_w;

        if (ga_n != 1 && !llama_supports_ctx_shift(slot.ctx)) {
            // self-extend re-positions cached rows, which a compacted layer cannot represent
            LOG_WARNING("%s\n", "self-extend is not supported by this context's KV cache, it will be disabled");
            ga_n = 1;
            ga_w = 512;
        }

        if (ga_n != 1) {
            GGML_ASSERT(ga_n > 0 && "ga_n must be positive");                       // NOLINT
            GGML_ASSERT(ga_w % ga_n == 0 && "ga_w must be a multiple of ga_n");             // NOLINT
            //GGML_ASSERT(n_ctx_train % ga_w == 0     && "n_ctx_train must be a multiple of ga_w");    // NOLINT
            //GGML_ASSERT(n_ctx >= n_ctx_train * ga_n && "n_ctx must be at least n_ctx_train * ga_n"); // NOLINT

            LOG_INFO("slot self-extend", {
                {"id_slot", slot.id},
                {"ga_n",    ga_n},
                {"ga_w",    ga_w}
                });
        }

        slot.ga_i = 0;
        slot.ga_n = ga_n;
        slot.ga_w = ga_w;

        slot.params.speculative = params_base.speculative;
        slot.sparams = params_base.sparams;
        // try speculative decoding
        if (can_spec && requested_spec) {
            switch (common_speculative_try_init(params_base.speculative, slot.ctx, &slot.spec)) {
            case COMMON_SPECULATIVE_INIT_READY:
                if (mctx && !server_speculative_multimodal_supported(slot.params.speculative)) {
                    SRV_ERR("%s\n", "speculative decoding is not supported with multimodal");
                    return;
                }
                SLT_INF(slot, "%s", "speculative decoding context initialized\n");
                break;
            case COMMON_SPECULATIVE_INIT_ERR_RECURRENT:
                SRV_ERR("%s", "failed to initialize recurrent speculative context\n");
                throw std::runtime_error("recurrent speculative context initialization failed");
            case COMMON_SPECULATIVE_INIT_ERR_MTP:
                SRV_ERR("%s", "failed to initialize MTP speculative context\n");
                throw std::runtime_error("MTP speculative context initialization failed");
            case COMMON_SPECULATIVE_INIT_ERR_GENERIC:
                SRV_ERR("%s", "failed to initialize speculative decoding context\n");
                throw std::runtime_error("speculative decoding context initialization failed");
            case COMMON_SPECULATIVE_INIT_SKIPPED:
                break;
            }
        }

        slot.reset();

        slots.push_back(std::move(slot));
    }

    default_generation_settings_for_props = get_formatted_generation(slots.front());
    default_generation_settings_for_props["seed"] = -1;

    // the update_slots() logic will always submit a maximum of n_batch or n_parallel tokens
    // note that n_batch can be > n_ctx (e.g. for non-causal attention models such as BERT where the KV cache is not used)
    {
        const int32_t n_batch = llama_n_batch(ctx);

        // only a single seq_id per token is needed
        batch = llama_batch_init(std::max(n_batch, params_base.n_parallel), 0, 1);
    }

    metrics.init();

    bool reuse_forced_off = false;
    if (llama_model_is_openpangu(model) && params_base.has_mtp &&
        (params_base.ctx_checkpoints_n > 0 || params_base.cache_ram_mib != 0)) {
        LLAMA_LOG_WARN("context checkpoints and prompt cache are disabled for openPangu while MTP is enabled: the MTP companion keeps its own conv slot, which no saved target state carries\n");
        params_base.ctx_checkpoints_n = 0;
        params_base.cache_ram_mib    = 0;
        reuse_forced_off = true;
    }

    if (params_base.cache_ram_mib != 0 && llama_model_supports_partial_kv_reuse(model)) {
        if (params_base.cache_ram_mib < 0) {
            LLAMA_LOG_INFO("prompt cache is enabled, size limit: %s\n", "no limit");
        }
        else {
            LLAMA_LOG_INFO("prompt cache is enabled, size limit: %d MiB\n", params_base.cache_ram_mib);
        }
        LLAMA_LOG_INFO("%s", "use `--cache-ram 0` to disable the prompt cache\n");
        // only apply ram size limit. No token limit for now.
        prompt_cache = std::make_unique<server_prompt_cache>(ctx, params_base.cache_ram_mib, 0);
    }
    else {
        if (params_base.cache_ram_mib != 0) {
            LLAMA_LOG_WARN("prompt cache is disabled because this model has private state outside the generic KV cache\n");
        } else if (!reuse_forced_off) {
            LLAMA_LOG_INFO("%s", "prompt cache is disabled - use `--cache-ram N` to enable it\n");
        }
    }

    if (!params_base.ctx_checkpoint_spill_dir.empty()) {
        // checkpoint spill: fresh session owns the dir; drop stale files
        // from crashed runs so orphans can never accumulate
        fs_create_directory_with_parents(params_base.ctx_checkpoint_spill_dir);
        int wiped = 0;
        for (const auto & entry : std::filesystem::directory_iterator(params_base.ctx_checkpoint_spill_dir)) {
            if (entry.path().filename().string().rfind("ckpt-s", 0) == 0 && std::filesystem::remove(entry.path())) {
                wiped++;
            }
        }
        LLAMA_LOG_INFO("checkpoint spill dir %s ready (%d stale files wiped)\n",
            params_base.ctx_checkpoint_spill_dir.c_str(), wiped);
    }

    // populate chat template params
    {
        common_chat_templates_ptr chat_templates;

        try {
            chat_templates = common_chat_templates_init(model, params_base.chat_template);

            LOG_INF("%s: chat template, example_format: '%s'\n", __func__,
                common_chat_format_example(chat_templates.get(), params_base.use_jinja, params_base.default_template_kwargs).c_str());

        }
        catch (const std::exception & e) {
            SRV_ERR("%s: chat template parsing error: %s\n", __func__, e.what());
            SRV_ERR("%s: please consider enabling jinja via --jinja, or use a custom chat template via --chat-template\n", __func__);
            SRV_ERR("%s: for example:  --chat-template chatml\n", __func__);
        }

        // thinking is enabled if:
            // 1. It's not explicitly disabled via --reasoning off
            // 2. The chat template supports it
        const bool template_supports_thinking = params_base.use_jinja && common_chat_templates_support_enable_thinking(chat_templates.get());
        const bool enable_thinking = params_base.enable_reasoning != 0 && template_supports_thinking;

        chat_params = {
            /* use_jinja             */ params_base.use_jinja,
            /* prefill_assistant     */ params_base.prefill_assistant,
            /* reasoning_format      */ params_base.reasoning_format,
            /* chat_template_kwargs  */ params_base.default_template_kwargs,
            /* tmpls                 */ std::move(chat_templates),
            /* allow_image           */ mctx ? mtmd_support_vision(mctx) : false,
            /* allow_audio           */ mctx ? mtmd_support_audio(mctx) : false,
            /* enable_thinking       */ enable_thinking,
            /* parallel_tool_calls  */ params_base.parallel_tool_calls,
            /* reasoning_budget      */ params_base.reasoning_budget,
            /* reasoning_budget_msg  */ params_base.reasoning_budget_message,
            /* force_pure_content    */ params_base.force_pure_content_parser
           // /* media_path            */ params_base.media_path,
        };
    }

}


void server_slot::prompt_save(server_prompt_cache& prompt_cache) const {
    assert(server_cached_prompt.data.size() == 0);

    const size_t cur_size = llama_state_seq_get_size(ctx, id, 0);

    LLAMA_LOG_INFO(" - saving prompt with length %d, total state size = %.3f MiB\n",
        (int)server_cached_prompt.tokens.size(), cur_size / (1024.0 * 1024.0));

    auto* cur = prompt_cache.alloc(server_cached_prompt, cur_size);
    if (cur == nullptr) {
        return;
    }

    llama_state_seq_get_data(ctx, cur->data.data(), cur_size, id, 0);
}

void server_slot::prompt_load(server_prompt_cache& prompt_cache, const server_tokens& tokens, float min_reusable_fraction) {
    bool res = prompt_cache.load(server_cached_prompt, tokens, ctx, id, min_reusable_fraction);
    if (!res) {
        LLAMA_LOG_INFO("failed to load prompt from cache\n");
    }
}

void server_slot::reset() {
    n_prompt_tokens = 0;
    last_gentxt_len = 0;
    generated_text = "";
    truncated = false;
    stopped_eos = false;
    stopped_word = false;
    stopped_limit = false;
    stopping_word = "";
    n_past = 0;
    n_past_prompt = 0;
    n_discarded_prompt = 0;
    n_kept_prompt = 0;
    prompt_batch_i0 = -1;
    prompt_batch_i1 = -1;
    n_sent_text = 0;
    drafted.clear();
    draft_proposal_dists.clear();
    spec_target_only = false;
    i_batch_dft.clear();
    spec_prompt_warmup_failed = false;
    n_sent_token_probs = 0;
    infill = false;
    ga_i = 0;
    n_past_se = 0;
    chat_format = COMMON_CHAT_FORMAT_CONTENT_ONLY;
    llama_rewind_ckpt_release(ctx, {LLAMA_CHECKPOINT_REWIND, -1, -1}, id);
    logit_bias.clear();
    token_buffer.clear();
    rewind_count = 0;
    n_buffer = 0;
    rewind_status = false;

    generated_token_probs.clear();
    checkpoint_pos = -1;
    image_just_processed = false;
    do_checkpoint = false;
    do_rewind_chekpoint = false;
    if (spec != nullptr) {
        common_speculative_clear_sequence(spec, id);
    }
    positional_bans.clear();
    ban_phrases.clear();
    ban_regex.clear();
    ban_regex_ci.clear();

    allow_rules.clear();
    allow_pieces.clear();
    allow_kws.clear();
    allow_kw_delay = 0;
    allow_idx = 0;

    // Reset speculative decoding stats
    n_draft_total = 0;
    n_draft_accepted = 0;
    n_draft_by_depth.clear();
    n_draft_accepted_by_depth.clear();
    chat_msg = {};
    json_schema = json();
    generated_tool_call_ids.clear();

    anthropic_thinking_block_started = false;
    anthropic_text_block_started = false;

    oai_resp_thinking_block_started = false;
    oai_resp_text_block_started = false;
    oai_resp_id.clear();
    oai_resp_reasoning_id.clear();
    oai_resp_message_id.clear();
    oai_resp_fc_id.clear();

    task.reset();
}

bool server_slot::need_embd() const {
    // stateless MTP assistants only need the last prompt hidden row
    return embedding || (uses_mtp() && common_speculative_needs_all_target_hidden(spec));
}

bool server_slot::uses_mtp() const {
    return params.speculative.has_stage_type(COMMON_SPECULATIVE_TYPE_MTP);
}

bool server_slot::has_budget(gpt_params& global_params) {
    n_remaining = -1;
    if (params.n_predict == -1 && global_params.n_predict == -1) {
        return true; // limitless
    }

    if (params.n_predict != -1) {
        n_remaining = params.n_predict - n_decoded;
    }
    else if (global_params.n_predict != -1) {
        n_remaining = global_params.n_predict - n_decoded;
    }

    return n_remaining > 0; // no budget
}

bool server_slot::available() const {
    return state == SLOT_STATE_IDLE && command == SLOT_COMMAND_NONE;
}

bool server_slot::is_processing() const {
    return (state == SLOT_STATE_IDLE && command == SLOT_COMMAND_LOAD_PROMPT) || state == SLOT_STATE_PROCESSING;
}

void server_slot::add_token_string(const completion_token_output& token) {
    if (command == SLOT_COMMAND_RELEASE) {
        return;
    }
    generated_token_probs.push_back(token);
}

bool server_slot::can_speculate() const {
    return !spec_prompt_warmup_failed && (!!spec || uses_mtp());
}

int server_slot::get_n_draft_max() const {
    if (!can_speculate()) {
        return 0;
    }

    // determine the max draft that fits the current slot state
    int n_draft_max = params.speculative.get_max_stage_n_max();
    const int configured_dflash_n_max = common_speculative_get_configured_n_max(spec);
    if (configured_dflash_n_max > 0) {
        n_draft_max = configured_dflash_n_max;
    }

    // note: slot.prompt is not yet expanded with the `id` token sampled above
    //       also, need to leave space for 1 extra token to allow context shifts
    n_draft_max = std::min(n_draft_max, n_ctx - n_past - 2);

    if (n_remaining > 0) {
        n_draft_max = std::min(n_draft_max, n_remaining - 1);
    }

    SLT_DBG(*this, "max possible draft: %d\n", n_draft_max);

    const int min_usable_draft = params.speculative.get_min_usable_stage_n_min();
    if (n_draft_max < min_usable_draft) {
        SLT_DBG(*this, "the max possible draft is too small: %d < %d - skipping speculative decoding\n", n_draft_max, min_usable_draft);
        n_draft_max = 0;
    }
    return n_draft_max;
}

void server_slot::release() {
    // Also release slots with a pending prompt (IDLE + LOAD_PROMPT), e.g. after
    // a rejected request, so they cannot keep the slot busy until the KV is full.
    if (is_processing()) {
        if (state == SLOT_STATE_PROCESSING) {
            t_token_generation = (ggml_time_us() - t_start_generation) / 1e3;
        }
        command = SLOT_COMMAND_RELEASE;
        state = SLOT_STATE_IDLE;
        task.reset();
    }
    spec_target_only = false;
    llama_decode_reset();
}


json server_slot::get_formatted_timings() const {
    json timings = json{
        {"prompt_n",               n_prompt_tokens_processed},
        {"prompt_ms",              t_prompt_processing},
        {"prompt_per_token_ms",    t_prompt_processing / n_prompt_tokens_processed},
        {"prompt_per_second",      1e3 / t_prompt_processing * n_prompt_tokens_processed},

        {"predicted_n",            n_decoded},
        {"predicted_ms",           t_token_generation},
        {"predicted_per_token_ms", t_token_generation / n_decoded},
        {"predicted_per_second",   1e3 / t_token_generation * n_decoded},

        {"n_ctx",           n_ctx},
        {"n_past",           n_past},
    };
    if (n_draft_total > 0) {
        timings["draft_n"]          = n_draft_total;
        timings["draft_n_accepted"] = n_draft_accepted;
        json by_depth = json::array();
        for (size_t i = 0; i < n_draft_by_depth.size(); ++i) {
            if (n_draft_by_depth[i] <= 0) {
                continue;
            }
            const int32_t accepted = i < n_draft_accepted_by_depth.size()
                ? n_draft_accepted_by_depth[i] : 0;
            by_depth.push_back({
                {"depth",            (int32_t) i + 1},
                {"draft_n",          n_draft_by_depth[i]},
                {"draft_n_accepted", accepted},
            });
        }
        if (!by_depth.empty()) {
            timings["draft_by_depth"] = by_depth;
        }
    }
    return timings;
}

result_timings server_slot::get_timings() const {
    result_timings timings;
    timings.prompt_n = n_prompt_tokens_processed;
    timings.prompt_ms = t_prompt_processing;
    timings.prompt_per_token_ms = t_prompt_processing / n_prompt_tokens_processed;
    timings.prompt_per_second = 1e3 / t_prompt_processing * n_prompt_tokens_processed;

    timings.predicted_n = n_decoded;
    timings.predicted_ms = t_token_generation;
    timings.predicted_per_token_ms = t_token_generation / n_decoded;
    timings.predicted_per_second = 1e3 / t_token_generation * n_decoded;

    timings.n_ctx = n_ctx;
    timings.n_past = n_past;


    // Add speculative metrics
    if (n_draft_total > 0) {
        timings.draft_n = n_draft_total;
        timings.draft_n_accepted = n_draft_accepted;
        timings.draft_n_by_depth = n_draft_by_depth;
        timings.draft_n_accepted_by_depth = n_draft_accepted_by_depth;
    }

    return timings;
}



static void promote_json_tool_call_fallback(common_chat_msg & msg, const common_chat_parser_params & params) {
    // parse_tool_calls is true only when the request actually carried tools
    // (set in oaicompat_chat_params_parse). That is our gate — NOT the format:
    // models like Qwen2.5-Coder whose bundled template lacks a tool section get
    // format=CONTENT_ONLY yet still emit a tool call via injected instructions.
    if (!params.parse_tool_calls) return;
    if (!msg.tool_calls.empty() || msg.content.empty()) return;

    auto trim = [](std::string & x) {
        size_t i = x.find_first_not_of(" \t\r\n");
        size_t j = x.find_last_not_of(" \t\r\n");
        x = (i == std::string::npos) ? std::string() : x.substr(i, j - i + 1);
    };

    std::string s = msg.content;
    trim(s);
    // Strip a single ```json ... ``` (or ``` ... ```) fence if present.
    if (s.rfind("```", 0) == 0) {
        size_t nl = s.find('\n');
        if (nl != std::string::npos) s = s.substr(nl + 1);
        size_t close = s.rfind("```");
        if (close != std::string::npos) s = s.substr(0, close);
        trim(s);
    }
    if (s.empty() || (s.front() != '{' && s.front() != '[')) return;

    nlohmann::ordered_json parsed;
    try {
        parsed = nlohmann::ordered_json::parse(s);
    } catch (const std::exception &) {
        return;
    }

    auto add_one = [&](const nlohmann::ordered_json & o) -> bool {
        if (!o.is_object() || !o.contains("name") || !o.at("name").is_string()) return false;
        std::string name = o.at("name").get<std::string>();
        if (name.empty()) return false;
        std::string args = "{}";
        if (o.contains("arguments")) {
            const auto & a = o.at("arguments");
            args = a.is_string() ? a.get<std::string>() : a.dump();
        }
        common_chat_tool_call tc;
        tc.name = name;
        tc.arguments = args;
        msg.tool_calls.push_back(tc);
        return true;
    };

    bool any = false;
    if (parsed.is_array()) {
        for (const auto & o : parsed) any = add_one(o) || any;
    } else {
        any = add_one(parsed);
    }
    if (any) {
        msg.content.clear();
    }
}

const common_chat_msg& server_slot::update_chat_msg(bool is_partial, std::vector<common_chat_msg_diff>& diffs,
    bool filter_tool_calls) {
    auto msg_prv_copy = chat_msg;
    common_chat_msg new_msg;
    try {
        // text held back as a possible stop string is parsed only after the stop check releases it
        new_msg = common_chat_parse(
            is_partial ? generated_text.substr(0, n_sent_text) : generated_text,
            /* is_partial= */ is_partial,
            params.chat_parser_params);
        if (!is_partial) {
            promote_json_tool_call_fallback(new_msg, params.chat_parser_params);
        }
    } catch (const std::exception & e) {
        // An output the chat parser rejects must not kill the server. Surface it as content so
        // the request still completes with what the model generated.
        LOG_ERROR("chat parse failed, returning raw text", {
            {"id_slot", id},
            {"error",   e.what()},
        });
        new_msg.role    = "assistant";
        new_msg.content = generated_text;
    }
    if (!is_partial) {
        promote_json_tool_call_fallback(new_msg, params.chat_parser_params);
    }
    if (!new_msg.empty()) {
        //new_msg.ensure_tool_call_ids_set(generated_tool_call_ids, gen_tool_call_id);
        new_msg.set_tool_call_ids(generated_tool_call_ids, gen_tool_call_id);
        chat_msg = new_msg;
        std::vector<common_chat_msg_diff> all_diffs;
        try {
            all_diffs = common_chat_msg_diff::compute_diffs(msg_prv_copy, chat_msg);
        } catch (const std::exception & e) {
            // compute_diffs() rejects non-append-only messages; don't terminate the server.
            LOG_WRN("%s: failed to compute chat message diffs: %s\n", __func__, e.what());
        }

        if (!filter_tool_calls) {
            diffs = std::move(all_diffs);
        } else {
            for (auto & d : all_diffs) {
                // If this is a new type of delta, flush all currently pending tool call names
                for (size_t i = 0; i < chat_msg.tool_calls.size(); ++i) {
                    if (sent_tool_call_names.count(i) || chat_msg.tool_calls[i].name.empty()) {
                        continue;
                    }
                    if (d.tool_call_index != i || !d.tool_call_delta.arguments.empty()) {
                        common_chat_msg_diff header;
                        header.tool_call_index = i;
                        header.tool_call_delta.id = chat_msg.tool_calls[i].id;
                        header.tool_call_delta.name = chat_msg.tool_calls[i].name;
                        diffs.push_back(std::move(header));
                        sent_tool_call_names.insert(i);
                    }
                }

                if (d.tool_call_index == std::string::npos) {
                    diffs.push_back(std::move(d));
                } else {
                    size_t i = d.tool_call_index;
                    if (sent_tool_call_names.count(i)) {
                        if (!d.tool_call_delta.arguments.empty()) {
                            d.tool_call_delta.name = "";
                            d.tool_call_delta.id = "";
                            diffs.push_back(std::move(d));
                        }
                    } else {
                        // Not sent yet.
                        if (!d.tool_call_delta.arguments.empty() || !is_partial) {
                            d.tool_call_delta.name = chat_msg.tool_calls[i].name;
                            d.tool_call_delta.id = chat_msg.tool_calls[i].id;
                            diffs.push_back(std::move(d));
                            sent_tool_call_names.insert(i);
                        } else {
                            // Suppress
                        }
                    }
                }
            }
            // Final check at EOF
            if (!is_partial) {
                for (size_t i = 0; i < chat_msg.tool_calls.size(); ++i) {
                    if (!sent_tool_call_names.count(i) && !chat_msg.tool_calls[i].name.empty()) {
                        common_chat_msg_diff header;
                        header.tool_call_index = i;
                        header.tool_call_delta.id = chat_msg.tool_calls[i].id;
                        header.tool_call_delta.name = chat_msg.tool_calls[i].name;
                        diffs.push_back(std::move(header));
                        sent_tool_call_names.insert(i);
                    }
                }
            }
        }
    }
    return chat_msg;
}


size_t server_slot::find_stopping_strings(const std::string& text, const size_t last_token_size, bool is_full_stop) {
    size_t stop_pos = std::string::npos;

    for (const std::string& word : params.antiprompt) {
        size_t pos;

        if (is_full_stop) {
            const size_t tmp = word.size() + last_token_size;
            const size_t from_pos = text.size() > tmp ? text.size() - tmp : 0;

            pos = text.find(word, from_pos);
        }
        else {
            pos = string_find_partial_stop(text, word);
        }

        if (pos != std::string::npos && (stop_pos == std::string::npos || pos < stop_pos)) {
            if (is_full_stop) {
                stopped_word = true;
                stopping_word = word;
                has_next_token = false;
            }
            stop_pos = pos;
        }
    }

    return stop_pos;
}

void server_slot::print_timings() const {
    char buffer[512];
    double t_prompt = t_prompt_processing / n_prompt_tokens_processed;
    double n_prompt_second = 1e3 / t_prompt_processing * n_prompt_tokens_processed;

    double t_gen = t_token_generation / n_decoded;
    double n_gen_second = 1e3 / t_token_generation * n_decoded;

    SLT_INF(*this,
        "\n"
        "prompt eval time = %10.2f ms / %5d tokens (%8.2f ms per token, %8.2f tokens per second)\n"
        "       eval time = %10.2f ms / %5d tokens (%8.2f ms per token, %8.2f tokens per second)\n"
        "      total time = %10.2f ms / %5d tokens\n",
        t_prompt_processing, n_prompt_tokens_processed, t_prompt, n_prompt_second,
        t_token_generation, n_decoded, t_gen, n_gen_second,
        t_prompt_processing + t_token_generation, n_prompt_tokens_processed + n_decoded);

    if (n_draft_total > 0) {
        const float draft_ratio = (float)n_draft_accepted / n_draft_total;
        SLT_CNT(*this,
            "draft acceptance rate = %0.5f (%5d accepted / %5d generated)\n",
            draft_ratio, n_draft_accepted, n_draft_total
        );
    }
    common_speculative_print_stats(spec, n_gen_second, n_decoded, n_past,
        const_cast<common_params_speculative *>(&params.speculative));
}

void server_metrics::init() {
    t_start = ggml_time_us();
}

void server_metrics::on_prompt_eval(const server_slot& slot) {
    n_prompt_tokens_processed_total += slot.n_prompt_tokens_processed;
    n_prompt_tokens_processed += slot.n_prompt_tokens_processed;
    t_prompt_processing += slot.t_prompt_processing;
    t_prompt_processing_total += slot.t_prompt_processing;
}

void server_metrics::on_prediction(const server_slot& slot) {
    n_tokens_predicted_total += slot.n_decoded;
    n_tokens_predicted += slot.n_decoded;
    t_tokens_generation += slot.t_token_generation;
    t_tokens_generation_total += slot.t_token_generation;
}

void server_metrics::reset_bucket() {
    n_prompt_tokens_processed = 0;
    t_prompt_processing = 0;
    n_tokens_predicted = 0;
    t_tokens_generation = 0;
}

std::vector<llama_token> server_context::tokenize(const json& json_prompt, bool add_special) const {
    // TODO: currently, we tokenize using special tokens by default
    //       this is not always correct (see https://github.com/ggerganov/llama.cpp/pull/4160#issuecomment-1824826216)
    //       but it's better compared to completely ignoring ChatML and other chat templates
    const bool TMP_FORCE_SPECIAL = true;

    // If `add_bos` is true, we only add BOS, when json_prompt is a string,
    // or the first element of the json_prompt array is a string.
    std::vector<llama_token> prompt_tokens;

    if (json_prompt.is_array()) {
        bool first = true;
        for (const auto& p : json_prompt) {
            if (p.is_string()) {
                auto s = p.template get<std::string>();

                std::vector<llama_token> p;
                if (first) {
                    p = ::common_tokenize(ctx, s, add_special, TMP_FORCE_SPECIAL);
                    first = false;
                }
                else {
                    p = ::common_tokenize(ctx, s, false, TMP_FORCE_SPECIAL);
                }

                prompt_tokens.insert(prompt_tokens.end(), p.begin(), p.end());
            }
            else {
                if (first) {
                    first = false;
                }

                prompt_tokens.push_back(p.template get<llama_token>());
            }
        }
    }
    else {
        auto s = json_prompt.template get<std::string>();
        prompt_tokens = ::common_tokenize(ctx, s, add_special, TMP_FORCE_SPECIAL);
    }

    return prompt_tokens;
}

server_slot* server_context::get_slot_by_id(int id) {
    for (server_slot& slot : slots) {
        if (slot.id == id) {
            return &slot;
        }
    }

    return nullptr;
}

float server_context::calculate_slot_f_keep(const server_slot & slot, llama_context * ctx,const server_tokens & a, const server_tokens & b) {
    float f_keep = 0.0f;
    if (!a.empty()) {
        if (slot.ga_n == 1 && slot.n_discarded_prompt > 0 && b.size() >= slot.n_ctx) {
            f_keep = a.get_cached_tokens_similarity(slot.ctx, b, slot.params.n_keep + add_bos_token, slot.n_discarded_prompt);
        }
        else {
            f_keep = a.get_cached_tokens_similarity(slot.ctx, b, 0, 0);
        }
    }
    return f_keep;
}

std::pair<common_prefix, float> server_context::calculate_slot_similarity(const server_slot& slot, llama_context* ctx, const server_tokens& a, const server_tokens& b) {
    std::pair<common_prefix, float> sim;
    // length of the Longest Common Prefix between the current slot's prompt and the input prompt
    common_prefix lcp_len = a.get_common_prefix(slot.ctx, b);
    // fraction of the Longest Common Prefix length with respect to the input prompt and cached prompt length
    float sim_cur = a.get_tokens
FILE examples/server/server.cpp (excerpt)
#pragma warning(disable : 4996)
#include "server-context.h"
#include "server-common.h"
#include "server-chat.h"
#include "server-cors-proxy.h"
#include "chat.h"

#include "common.h"
#include "speculative.h"
#include "mtmd.h"
#include "sampling.h"
#include "llama.h"
#include "llama-vocab.h"
#include <fstream>
       

// mime type for sending response
#define MIMETYPE_JSON "application/json; charset=utf-8"

// Tee llama/ggml log output to --log-file (when set) and stderr. Gated on
// log_target_changed() so it's a no-op unless --log-file was passed (LOG_TARGET
// is non-null by default). The stdout/stderr guard mirrors LOG_TEE_IMPL and
// avoids doubled output when fopen() falls back to stderr.
static void llama_log_tee_callback(enum ggml_log_level level, const char * text, void * /*user_data*/) {
    if (text == nullptr) {
        return;
    }
    if (log_target_changed()) {
        FILE * tgt = LOG_TARGET;
        if (tgt != nullptr && tgt != stdout && tgt != stderr) {
            fprintf(tgt, "%s", text);
            fflush(tgt);
        }
    }
    fputs(text, stderr);
    fflush(stderr);
}


#ifndef NDEBUG
// crash the server in debug mode, otherwise send an http 500 error
#define CPPHTTPLIB_NO_EXCEPTIONS 1
#endif

#include <nlohmann/json.hpp>
#include "index.html.gz.hpp"
#include "index_llamacpp.html.gz.hpp"
#include "loading.html.hpp"

#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstddef>
#include <set>
#include <mutex>
#include <thread>
#include <signal.h>
#include <memory>
#include <random>
#include <algorithm>
#include <src/llama-impl.h>
#ifdef SQLITE3_MODERN_CPP_SUPPORT
#include <sqlite_modern_cpp.h>

struct DatabaseHandle {
    sqlite::database db;

    DatabaseHandle(const std::string& path) : db(path) {
        db << "CREATE TABLE IF NOT EXISTS sessions (key TEXT PRIMARY KEY, data TEXT)";
        db << "CREATE TABLE IF NOT EXISTS templates (key TEXT PRIMARY KEY, data TEXT)";
        db << "CREATE TABLE IF NOT EXISTS names (key TEXT PRIMARY KEY, data TEXT)";
    }
};
#endif

using json = nlohmann::ordered_json;
namespace fs = std::filesystem;
constexpr int HTTP_POLLING_SECONDS = 1;

bool server_verbose = false;
bool server_log_json = true;


enum server_state {
    SERVER_STATE_LOADING_MODEL,  // Server is starting up, model not fully loaded yet
    SERVER_STATE_READY,          // Server is ready and model is loaded
    SERVER_STATE_ERROR           // An error occurred, load_model failed
};


static inline std::string stop_type_to_str(stop_type type) {
    switch (type) {
    case STOP_TYPE_EOS:   return "eos";
    case STOP_TYPE_WORD:  return "word";
    case STOP_TYPE_LIMIT: return "limit";
    default:              return "none";
    }
}


inline std::string get_model_name(std::string path)
{
    std::string filename = path.substr(path.find_last_of("/\\") + 1);
    return filename;
};


static json format_final_response_oaicompat(const json& request, json result, const std::string& completion_id, bool streaming = false) {
    bool stopped_word = result.count("stopped_word") != 0;
    bool stopped_eos = json_value(result, "stopped_eos", false);
    int num_tokens_predicted = json_value(result, "tokens_predicted", 0);
    int num_prompt_tokens = json_value(result, "tokens_evaluated", 0);
    std::string content = json_value(result, "content", std::string(""));

    std::string finish_reason = "length";
    if (stopped_word || stopped_eos) {
        finish_reason = "stop";
    }

    json choices =
        streaming ? json::array({ json{{"finish_reason", finish_reason},
                                        {"index", 0},
                                        {"delta", json::object()}} })
        : json::array({ json{{"finish_reason", finish_reason},
                              {"index", 0},
                              {"message", json{{"content", content},
                                               {"role", "assistant"}}}} });

    std::time_t t = std::time(0);

    json res = json{
        {"choices", choices},
        {"created", t},
        {"model",
            json_value(request, "model", std::string(DEFAULT_OAICOMPAT_MODEL))},
        {"object", streaming ? "chat.completion.chunk" : "chat.completion"},
        {"usage", json {
            {"completion_tokens", num_tokens_predicted},
            {"prompt_tokens",     num_prompt_tokens},
            {"total_tokens",      num_tokens_predicted + num_prompt_tokens}
        }},
        {"id", completion_id}
    };

    if (server_verbose) {
        res["__verbose"] = result;
    }

    if (result.contains("completion_probabilities")) {
        res["completion_probabilities"] = json_value(result, "completion_probabilities", json::array());
    }

    return res;
}

// return value is vector as there is one case where we might need to generate two responses
static std::vector<json> format_partial_response_oaicompat(server_task_result task_result, const std::string& completion_id) {
    json result = task_result.data;
    std::cout << result.dump(4) << std::endl;
    if (!result.contains("model") || !result.contains("oaicompat_token_ctr")) {
        return std::vector<json>({ result });
    }

    bool first = json_value(result, "oaicompat_token_ctr", 0) == 0;
    std::string modelname = json_value(result, "model", std::string(DEFAULT_OAICOMPAT_MODEL));

    bool stopped_word = json_value(result, "stopped_word", false);
    bool stopped_eos = json_value(result, "stopped_eos", false);
    bool stopped_limit = json_value(result, "stopped_limit", false);
    std::string content = json_value(result, "content", std::string(""));

    std::string finish_reason;
    if (stopped_word || stopped_eos) {
        finish_reason = "stop";
    }
    if (stopped_limit) {
        finish_reason = "length";
    }

    std::time_t t = std::time(0);

    json choices;

    if (!finish_reason.empty()) {
        choices = json::array({ json{{"finish_reason", finish_reason},
                                    {"index", 0},
                                    {"delta", json::object()}} });
    }
    else {
        if (first) {
            if (content.empty()) {
                choices = json::array({ json{{"finish_reason", nullptr},
                                            {"index", 0},
                                            {"delta", json{{"role", "assistant"}}}} });
            }
            else {
                // We have to send this as two updates to conform to openai behavior
                json initial_ret = json{ {"choices", json::array({json{
                                        {"finish_reason", nullptr},
                                        {"index", 0},
                                        {"delta", json{
                                            {"role", "assistant"}
                                        }}}})},
                            {"created", t},
                            {"id", completion_id},
                            {"model", modelname},
                            {"object", "chat.completion.chunk"} };

                json second_ret = json{
                            {"choices", json::array({json{{"finish_reason", nullptr},
                                                            {"index", 0},
                                                            {"delta", json{
                                                            {"content", content}}}
                                                            }})},
                            {"created", t},
                            {"id", completion_id},
                            {"model", modelname},
                            {"object", "chat.completion.chunk"} };

                return std::vector<json>({ initial_ret, second_ret });
            }
        }
        else {
            // Some idiosyncrasy in task processing logic makes several trailing calls
            // with empty content, we ignore these at the calee site.
            if (content.empty()) {
                return std::vector<json>({ json::object() });
            }

            choices = json::array({ json{
                {"finish_reason", nullptr},
                {"index", 0},
                {"delta",
                json{
                    {"content", content},
                }},
            } });
        }
    }

    json ret = json{
        {"choices", choices},
        {"created", t},
        {"id",      completion_id},
        {"model",   modelname},
        {"object",  "chat.completion.chunk"}
    };

    if (task_result.timings.prompt_n != -1) {
        ret.push_back({ "timings", task_result.timings.to_json() });
    }

    //
    if (!finish_reason.empty()) {
        int num_tokens_predicted = json_value(result, "tokens_predicted", 0);
        int num_prompt_tokens = json_value(result, "tokens_evaluated", 0);
        ret.push_back({ "usage", json {
            {"completion_tokens", num_tokens_predicted},
            {"prompt_tokens",     num_prompt_tokens},
            {"total_tokens",      num_tokens_predicted + num_prompt_tokens}
        } });
    }

    return std::vector<json>({ ret });
}


static json format_embeddings_response_oaicompat(const json& request, const json& embeddings, bool use_base64 = false) {
    json data = json::array();
    int32_t n_tokens = 0;
    int i = 0;
    for (const auto& elem : embeddings) {
        json embedding_obj;

        if (use_base64) {
            const auto& vec = json_value(elem, "embedding", json::array()).get<std::vector<float>>();
            const char* data_ptr = reinterpret_cast<const char*>(vec.data());
            size_t data_size = vec.size() * sizeof(float);
            embedding_obj = {
                {"embedding", base64::encode(data_ptr, data_size)},
                {"index", i++},
                {"object", "embedding"},
                {"encoding_format", "base64"}
            };
        }
        else {
            embedding_obj = {
                {"embedding", json_value(elem, "embedding", json::array())},
                {"index", i++},
                {"object", "embedding"}
            };
        }
        data.push_back(embedding_obj);
        n_tokens += json_value(elem, "tokens_evaluated", 0);
    }
    json res = json{
        {"model", json_value(request, "model", std::string(DEFAULT_OAICOMPAT_MODEL))},
        {"object", "list"},
        {"usage", json {
            {"prompt_tokens", n_tokens},
            {"total_tokens", n_tokens}
        }},
        {"data", data}
    };

    return res;
}

static void log_server_request(const httplib::Request & req, const httplib::Response & res) {
    // skip GH copilot requests when using default port
    if (req.path == "/v1/health" || req.path == "/v1/completions") {
        return;
    }

    LOG_INFO("request", {
        {"remote_addr", req.remote_addr},
        {"remote_port", req.remote_port},
        {"status",      res.status},
        {"method",      req.method},
        {"path",        req.path},
        {"params",      req.params},
    });

    LOG_VERBOSE("request", {
        {"request",  req.body},
        {"response", res.body},
    });
}

// generator-like API for server responses, support pooling connection state and aggregating results
struct server_response_reader {
    std::unordered_set<int> id_tasks;
    server_context& ctx_server;
    size_t received_count = 0;
    bool cancelled = false;

    server_response_reader(server_context& ctx_server) : ctx_server(ctx_server) {}
    ~server_response_reader() {
        stop();
    }

    void post_tasks(std::vector<server_task>&& tasks) {       
        id_tasks = server_task::get_list_id(tasks);
        ctx_server.queue_results.add_waiting_tasks(tasks);
        ctx_server.queue_tasks.post(std::move(tasks));
    }
    
    bool has_next() {
        return !cancelled && received_count < id_tasks.size();
    }

    // cancel-cascade fix: true only if one of THIS reader's tasks is on a
    // slot (the active decode). Used to gate llama_decode_stop() so a queued/
    // deferred task's disconnect cannot abort another task's active decode via
    // the process-global stop_internal_decode flag. Best-effort cross-thread
    // read (slots are not resized at runtime; same race class as the global).
    bool any_task_on_slot() const {
        for (const auto & slot : ctx_server.slots) {
            if (slot.is_processing() && id_tasks.count(slot.id_task)) return true;
        }
        return false;
    }

    // return nullptr if should_stop() is true before receiving a result
    // note: if one error is received, it will stop further processing and return error result
    server_task_result_ptr next(const std::function<bool()>& should_stop) {
        while (true) {
            server_task_result_ptr result = ctx_server.queue_results.recv_with_timeout(id_tasks, HTTP_POLLING_SECONDS);
            if (result == nullptr) {
                // timeout, check stop condition
                if (should_stop()) {
                    SRV_DBG("%s", "stopping wait for next result due to should_stop condition\n");
                    return nullptr;
                }
            }
            else {
                if (result->is_error()) {
                    stop(); // cancel remaining tasks
                    SRV_DBG("%s", "received error result, stopping further processing\n");
                    return result;
                }
                if (result->is_stop()) {
                    received_count++;
                }
                return result;
            }
        }

        // should not reach here
    }

    struct batch_response {
        bool is_terminated = false; // if true, indicates that processing was stopped before all results were received
        std::vector<server_task_result_ptr> results;
        server_task_result_ptr error; // nullptr if no error
    };

    batch_response wait_for_all(const std::function<bool()>& should_stop) {
        batch_response batch_res;
        batch_res.results.resize(id_tasks.size());
        while (has_next()) {
            auto res = next(should_stop);
            if (res == nullptr) {
                batch_res.is_terminated = true;
                return batch_res;
            }
            if (res->error) {
                batch_res.error = std::move(res);
                return batch_res;
            }
            const size_t idx = res->get_index();
            GGML_ASSERT(idx < batch_res.results.size() && "index out of range");
            GGML_ASSERT(batch_res.results[idx] == nullptr && "duplicate result received");
            batch_res.results[idx] = std::move(res);
        }
        return batch_res;
    }

    void stop() {
        ctx_server.queue_results.remove_waiting_task_ids(id_tasks);
        if (has_next() && !cancelled) {
            // if tasks is not finished yet, cancel them
            cancelled = true;
            std::vector<server_task> cancel_tasks;
            cancel_tasks.reserve(id_tasks.size());
            for (const auto& id_task : id_tasks) {
                SRV_WRN("cancel task, id_task = %d\n", id_task);
                server_task task(SERVER_TASK_TYPE_CANCEL);
                task.id_target = id_task;
                ctx_server.queue_results.remove_waiting_task_id(id_task);
                cancel_tasks.push_back(std::move(task));
            }
            // push to beginning of the queue, so it has highest priority
            ctx_server.queue_tasks.post(std::move(cancel_tasks), true);
        }
        else {
            SRV_DBG("%s", "all tasks already finished, no need to cancel\n");
        }
    }
};

auto res_err = [](httplib::Response& res, json error_data) {
    json final_response{ {"error", error_data} };
    res.set_content(safe_json_to_str(final_response), MIMETYPE_JSON);
    res.status = json_value(error_data, "code", 500);
};

auto res_ok = [](httplib::Response& res, const json& data) {
    res.set_content(safe_json_to_str(data), "application/json; charset=utf-8");
    res.status = 200;
};

std::function<void(int)> shutdown_handler;
std::atomic_flag is_terminating = ATOMIC_FLAG_INIT;

inline void signal_handler(int signal) {
    if (is_terminating.test_and_set()) {
        // in case it hangs, we can force terminate the server by hitting Ctrl+C twice
        // this is for better developer experience, we can remove when the server is stable enough
        fprintf(stderr, "Received second interrupt, terminating immediately.\n");
        exit(1);
    }

    shutdown_handler(signal);
}

static void log_prompt(const gpt_params & params_base, const json & body) {
    if (params_base.minilog) {
        LOG_TEE("Prompt:\n%s\n", body.dump(4).c_str());
    }
}

static std::string render_memory_metrics(const json & memory_data) {
    static const char * keys[] = { "model", "context", "compute", "mmproj", "total", "free" };
    static const char * helps[] = {
        "Memory allocated for the model weights, in bytes.",
        "Memory allocated for the KV cache, in bytes.",
        "Memory allocated for compute buffers, in bytes.",
        "Memory allocated for the multimodal projector, in bytes.",
        "Total memory of the device, in bytes.",
        "Free memory of the device, in bytes.",
    };

    std::stringstream prometheus;
    for (int k = 0; k < 6; ++k) {
        const std::string name = std::string("memory_") + keys[k] + "_bytes";
        bool described = false;
        for (size_t i = 0; i < memory_data.size(); ++i) {
            const json & entry = memory_data[i];
            if (!entry.contains(keys[k])) {
                continue;
            }
            if (!described) {
                prometheus << "# HELP llamacpp:" << name << " " << helps[k] << "\n"
                           << "# TYPE llamacpp:" << name << " gauge\n";
                described = true;
            }
            std::string device = entry.at("name").get<std::string>();
            string_replace_all(device, "\\", "\\\\");
            string_replace_all(device, "\"", "\\\"");
            string_replace_all(device, "\n", "\\n");
            prometheus << "llamacpp:" << name << "{device=\"" << device << "\"} " << entry.at(keys[k]).dump() << "\n";
        }
    }
    return prometheus.str();
}

int main(int argc, char ** argv) {
#if SERVER_VERBOSE != 1
    log_disable();
#endif
    // own arguments required by this example
    gpt_params params;

    if (!gpt_params_parse(argc, argv, params)) {
        gpt_params_print_usage(argc, argv, params);
        return 1;
    }

    // parse arguments from environment variables
    gpt_params_parse_from_env(params);

    // Tee llama/ggml logs to --log-file; installed before model load so that
    // load-time logs are captured too.
    llama_log_set(llama_log_tee_callback, nullptr);

    // Route common_log (SLT_*/SRV_*/QUE_*/RES_*/bare LOG_* slot+queue output) to
    // --log-file via its native file sink. The worker tees to stderr and file
    // (common/log.cpp), so this captures every common_log line in one call
    // instead of mirroring each macro. Share LOG_TARGET's already-opened FILE*
    // so there's a single handle on the file (a second fopen would truncate and
    // the two handles' writes would corrupt each other).
    if (log_target_changed()) {
        FILE * tgt = LOG_TARGET;
        if (tgt != nullptr && tgt != stdout && tgt != stderr) {
            common_log_set_file_ptr(common_log_main(), tgt);
        }
    }

    // TODO: not great to use extern vars
    server_log_json = params.log_json;
    server_verbose = params.verbosity > 0;


    // struct that contains llama context and inference
    server_context ctx_server;

    if (!params.system_prompt.empty()) {
        ctx_server.system_prompt_set(params.system_prompt);
    }

    if (params.model_alias == "unknown") {
        params.model_alias = params.model;
    }

    llama_backend_init();
    llama_numa_init(params.numa);

    LOG_INFO("build info", {
        {"build",  LLAMA_BUILD_NUMBER},
        {"commit", LLAMA_COMMIT}
    });

    LOG_INFO("system info", {
        {"n_threads",       params.n_threads},
        {"n_threads_batch", params.n_threads_batch},
        {"total_threads",   std::thread::hardware_concurrency()},
        {"system_info",     llama_print_system_info()},
    });

    std::unique_ptr<httplib::Server> svr;
#ifdef CPPHTTPLIB_OPENSSL_SUPPORT
    if (params.ssl_file_key != "" && params.ssl_file_cert != "") {
        LOG_INFO("Running with SSL", {{"key", params.ssl_file_key}, {"cert", params.ssl_file_cert}});
        svr.reset(
            new httplib::SSLServer(params.ssl_file_cert.c_str(), params.ssl_file_key.c_str())
        );
    } else {
        LOG_INFO("Running without SSL", {});
        svr.reset(new httplib::Server());
    }
#else
    svr.reset(new httplib::Server());
#endif

    std::atomic<server_state> state{SERVER_STATE_LOADING_MODEL};

    svr->set_default_headers({{"Server", "ik_llama.cpp"}});

    svr->set_logger(log_server_request);



    svr->set_exception_handler([](const httplib::Request &, httplib::Response & res, std::exception_ptr ep) {
        std::string message;
        try {
            std::rethrow_exception(std::move(ep));
        } catch (std::exception & e) {
            message = e.what();
        } catch (...) {
            message = "Unknown Exception";
        }

        json formatted_error = format_error_response(message, ERROR_TYPE_SERVER);
        LOG_ERROR("Got exception", formatted_error);
        res_err(res, formatted_error);
    });

    svr->set_error_handler([](const httplib::Request &, httplib::Response & res) {
        if (res.status == 404) {
            res_err(res, format_error_response("File Not Found", ERROR_TYPE_NOT_FOUND));
        }
        // for other error codes, we skip processing here because it's already done by res_err()
    });

    // set timeouts and change hostname and port
    svr->set_read_timeout (params.timeout_read);
    svr->set_write_timeout(params.timeout_write);

    if (!svr->bind_to_port(params.hostname, params.port)) {
        fprintf(stderr, "\ncouldn't bind to server socket: hostname=%s port=%d\n\n", params.hostname.c_str(), params.port);
        return 1;
    }

    std::unordered_map<std::string, std::string> log_data;

    log_data["hostname"] = params.hostname;
    log_data["port"]     = std::to_string(params.port);

    if (params.api_keys.size() == 1) {
        auto key = params.api_keys[0];
        log_data["api_key"] = "api_key: ****" + key.substr(std::max((int)(key.length() - 4), 0));
    } else if (params.api_keys.size() > 1) {
        log_data["api_key"] = "api_key: " + std::to_string(params.api_keys.size()) + " keys loaded";
    }

    // Necessary similarity of prompt for slot selection
    ctx_server.slot_prompt_similarity = params.slot_prompt_similarity;
    ctx_server.cache_ram_n_min = params.cache_ram_n_min;
    ctx_server.cache_ram_similarity = params.cache_ram_similarity;
#ifdef SQLITE3_MODERN_CPP_SUPPORT
    auto db_handle = std::make_shared<DatabaseHandle>(params.sql_save_file);
    bool sqlite_extension_loaded = false;
    if (!params.sqlite_zstd_ext_file.empty()) {
        auto* conn = db_handle->db.connection().get();
        sqlite3_enable_load_extension(conn, 1);
        char* errmsg = nullptr;
        const int rc = sqlite3_load_extension(
            conn,
            params.sqlite_zstd_ext_file.c_str(),
            nullptr,
            &errmsg
        );
        if(rc != SQLITE_OK) {
            const std::string err = errmsg ? errmsg : "Unknown extension error";
            sqlite3_free(errmsg);
            LOG_WARNING("Failed to load extension", {{"err", err}});
        }
        else {
            sqlite_extension_loaded = true;
        }
        sqlite3_enable_load_extension(conn, 0);
    }
#else
    auto db_handle = false;
#endif
    // load the model
    if (!ctx_server.load_model(params)) {
        state.store(SERVER_STATE_ERROR);
        return 1;
    } else {
        try {
            ctx_server.init();
        } catch (const std::exception & e) {
            LOG_ERROR("server init failed", {{"error", e.what()}});
            state.store(SERVER_STATE_ERROR);
            return 1;
        }
        state.store(SERVER_STATE_READY);
    }

    LOG_INFO("model loaded", {});

    const auto model_meta = ctx_server.model_meta();

    // print sample chat example to make it clear which template is used

    //    LOG_INFO("chat template", {
    //    {"chat_template", common_chat_templates_source(ctx_server.chat_templates.get())},
    //});

    //LOG_INFO("chat template", {
    //    {"chat_example", common_chat_format_example(ctx_server.chat_templates.get(), ctx_server.params_base.use_jinja, {}).c_str()
    //    },
    //        {"built_in",     params.chat_template.empty()},
    //    });
    //
    // Middlewares
    //

    auto middleware_validate_api_key = [&params](const httplib::Request & req, httplib::Response & res) {
        static const std::unordered_set<std::string> public_endpoints = {
            "/health",
            "/v1/health",
            "/models",
            "/v1/models",
            "/api/tags"
        };

        // If API key is not set, skip validation
        if (params.api_keys.empty()) {
            return true;
        }

        // If path is public or is static file, skip validation
        if (public_endpoints.find(req.path) != public_endpoints.end() || req.path == "/") {
            return true;
        }

        // Check for API key in the header
        auto auth_header = req.get_header_value("Authorization");

        std::string prefix = "Bearer ";
        if (auth_header.substr(0, prefix.size()) == prefix) {
            std::string received_api_key = auth_header.substr(prefix.size());
            if (std::find(params.api_keys.begin(), params.api_keys.end(), received_api_key) != params.api_keys.end()) {
                return true; // API key is valid
            }
        }

        auth_header = req.get_header_value("X-Api-Key");

        if (std::find(params.api_keys.begin(), params.api_keys.end(), auth_header) != params.api_keys.end()) {
            return true; // API key is valid
        }

        // API key is invalid or not provided
        res.status = 401;
        res.set_content(
            (json {
                {"error", {
                    {"message", "Invalid API Key"},
                    {"type", "authentication_error"},
                    {"code", 401}
                }}
            }).dump(-1, ' ', false, json::error_handler_t::replace),
            "application/json; charset=utf-8"
        );
        LOG_WARNING("Unauthorized: Invalid API Key\n", {});
        return false;
    };

    auto middleware_server_state = [&state](const httplib::Request& req, httplib::Response& res) {
        server_state current_state = state.load();
        if (current_state == SERVER_STATE_LOADING_MODEL) {
            auto tmp = string_split<std::string>(req.path, '.');
            if (req.path == "/" || tmp.back() == "html") {
                res.set_content(reinterpret_cast<const char*>(loading_html), loading_html_len, "text/html; charset=utf-8");
                res.status = 503;
            }
            else if (req.path == "/models" || req.path == "/v1/models" || req.path == "/api/tags") {
                // allow the models endpoint to be accessed during loading
                return true;
            }
            else {
                res_err(res, format_error_response("Loading model", ERROR_TYPE_UNAVAILABLE));
            }
            return false;
        }
        return true;
    };

    // register server middlewares
    svr->set_pre_routing_handler([&middleware_validate_api_key, &middleware_server_state](const httplib::Request& req, httplib::Response& res) {
        res.set_header("Access-Control-Allow-Origin", req.get_header_value("Origin"));
        // If this is OPTIONS request, skip validation because browsers don't include Authorization header
        if (req.method == "OPTIONS") {
            res.set_header("Access-Control-Allow-Credentials", "true");
            res.set_header("Access-Control-Allow-Methods", "GET, POST");
            res.set_header("Access-Control-Allow-Headers", "*");
            res.set_content("", "text/html"); // blank response, no data
            return httplib::Server::HandlerResponse::Handled; // skip further processing
        }
        if (!middleware_server_state(req, res)) {
            return httplib::Server::HandlerResponse::Handled;
        }
        if (!middleware_validate_api_key(req, res)) {
            return httplib::Server::HandlerResponse::Handled;
        }
        return httplib::Server::HandlerResponse::Unhandled;
        });

    //
    // Route handlers (or controllers)
    //

    const auto handle_health = [&](const httplib::Request & req, httplib::Response & res) {
        server_state current_state = state.load();
        switch (current_state) {
            case SERVER_STATE_READY:
                {
                    // request slots data using task queue
                    server_task task;
                    task.id   = ctx_server.queue_tasks.get_new_id();
                    task.type = SERVER_TASK_TYPE_METRICS;
                    task.id_target = -1;

                    ctx_server.queue_results.add_waiting_task_id(task.id);
                    ctx_server.queue_tasks.post(std::move(task));

                    // get the result
                    server_task_result result = ctx_server.queue_results.recv(task.id);
                    ctx_server.queue_results.remove_waiting_task_id(task.id);

                    const int n_idle_slots       = result.data.at("idle");
                    const int n_processing_slots = result.data.at("processing");

                    json health = {
                        {"status",           "ok"},
                        {"slots_idle",       n_idle_slots},
                        {"slots_processing", n_processing_slots}
                    };

                    res.status = 200; // HTTP OK
                    if (params.endpoint_slots && req.has_param("include_slots")) {
                        health["slots"] = result.data.at("slots");
                    }

                    if (n_idle_slots == 0) {
                        health["status"] = "no slot available";
                        if (req.has_param("fail_on_no_slot")) {
                            res.status = 503; // HTTP Service Unavailable
                        }
                    }

                    res.set_content(health.dump(), "application/json");

                    const char * hotswap_env = std::getenv("LLAMA_HOTSWAP_ENABLED");
                    if (hotswap_env) {
                        // WARNING: llama_reload_changed_tensors is NOT thread-safe with active inference.
                        // Best effort: only attempt the reload when no slot is processing (a request
                        // arriving between the metrics snapshot and the reload can still race it).
                        if (n_processing_slots > 0) {
                            LOG_INFO("hotswap: skipping tensor reload, slots are processing", {{"processing", n_processing_slots}});
                        } else if (llama_reload_changed_tensors(ctx_server.ctx)) {
                            // KV cache entries and cached prompts were computed with the
                            // previous weights; drop them so they cannot be reused.
                            ctx_server.kv_cache_clear();
                            for (auto & slot : ctx_server.slots) {
                                slot.cache_tokens.clear();
                            }
                            LOG_INFO("hotswap: tensors reloaded; KV cache and cached prompts cleared", {});
                        }
                    }

                    break;
                }
            case SERVER_STATE_LOADING_MODEL:
                {
                    res_err(res, format_error_response("Loading model", ERROR_TYPE_UNAVAILABLE));
                } break;
            case SERVER_STATE_ERROR:
                {
                    res_err(res, format_error_response("Model failed to load", ERROR_TYPE_SERVER));
                } break;
        }
    };

    const auto handle_slots = [&](const httplib::Request &, httplib::Response & res) {
        if (!params.endpoint_slots) {
            res_err(res, format_error_response("This server does not support slots endpoint.", ERROR_TYPE_NOT_SUPPORTED));
            return;
        }

        // request slots data using task queue
        server_task task;
        task.id = ctx_server.queue_tasks.get_new_id();
        task.id_multi  = -1;
        task.id_target = -1;
        task.type = SERVER_TASK_TYPE_METRICS;

        ctx_server.queue_results.add_waiting_task_id(task.id);
        ctx_server.queue_tasks.post(std::move(task));

        // get the result
        server_task_result result = ctx_server.queue_results.recv(task.id);
        ctx_server.queue_results.remove_waiting_task_id(task.id);

        res.set_content(result.data.at("slots").dump(), "application/json");
        res.status = 200; // HTTP OK
    };

    const auto handle_metrics = [&](const httplib::Request &, httplib::Response & res) {
        if (!params.endpoint_metrics) {
            res_err(res, format_error_response("This server does not support metrics endpoint.", ERROR_TYPE_NOT_SUPPORTED));
            return;
        }

        // request slots data using task queue
        server_task task;
        task.id = ctx_server.queue_tasks.get_new_id();
        task.id_multi  = -1;
        task.id_target = -1;
        task.type = SERVER_TASK_TYPE_METRICS;
        task.metrics_memory = true;
        task.data.push_back({{"reset_bucket", true}});

        ctx_server.queue_results.add_waiting_task_id(task.id);
        ctx_server.queue_tasks.post(std::move(task));

        // get the result
        server_task_result result = ctx_server.queue_results.recv(task.id);
        ctx_server.queue_results.remove_waiting_task_id(task.id);

        json data = result.data;

        const uint64_t n_prompt_tokens_processed = data.at("n_prompt_tokens_processed");
        const uint64_t t_prompt_processing       = data.at("t_prompt_processing");

        const uint64_t n_tokens_predicted  = data.at("n_tokens_predicted");
        const uint64_t t_tokens_generation = data.at("t_tokens_generation");

        const int32_t kv_cache_used_cells = data.at("kv_cache_used_cells");

        // metrics definition: https://prometheus.io/docs/practices/naming/#metric-names
        json all_metrics_def = json {
            {"counter", {{
                    {"name",  "prompt_tokens_total"},
                    {"help",  "Number of prompt tokens processed."},
                    {"value",  (uint64_t) data.at("n_prompt_tokens_processed_total")}
            }, {
                    {"name",  "prompt_seconds_total"},
                    {"help",  "Prompt process time"},
                    {"value",  (uint64_t) data.at("t_prompt_processing_total") / 1.e3}
            }, {
                    {"name",  "tokens_predicted_total"},
                    {"help",  "Number of generation tokens processed."},
                    {"value",  (uint64_t) data.at("n_tokens_predicted_total")}
            }, {
                    {"name",  "tokens_predicted_seconds_total"},
                    {"help",  "Predict process time"},
                    {"value",  (uint64_t) data.at("t_tokens_generation_total") / 1.e3}
            }}},
            {"gauge", {{
                    {"name",  "prompt_tokens_seconds"},
                    {"help",  "Average prompt throughput in tokens/s."},
                    {"value",  n_prompt_tokens_processed ? 1.e3 / t_prompt_processing * n_prompt_tokens_processed : 0.}
            },{
                    {"name",  "predicted_tokens_seconds"},
                    {"help",  "Average generation throughput in tokens/s."},
                    {"value",  n_tokens_predicted ? 1.e3 / t_tokens_generation * n_tokens_predicted : 0.}
            },{
                    {"name",  "kv_cache_usage_ratio"},
                    {"help",  "KV-cache usage. 1 means 100 percent usage."},
                    {"value",  1. * kv_cache_used_cells / params.n_ctx}
            },{
                    {"name",  "kv_cache_tokens"},
                    {"help",  "KV-cache tokens."},
                    {"value",  (uint64_t) data.at("kv_cache_tokens_count")}
            },{
                    {"name",  "requests_processing"},
                    {"help",  "Number of request processing."},
                    {"value",  (uint64_t) data.at("processing")}
            },{
                    {"name",  "requests_deferred"},
                    {"help",  "Number of request deferred."},
                    {"value",  (uint64_t) data.at("deferred")}
            }}}
        };

        std::stringstream prometheus;

        for (const auto & el : all_metrics_def.items()) {
            const auto & type        = el.key();
            const auto & metrics_def = el.value();

            for (const auto & metric_def : metrics_def) {
                const std::string name = metric_def.at("name");
                const std::string help = metric_def.at("help");

                auto value = json_value(metric_def, "value", 0.);
                prometheus << "# HELP llamacpp:" << name << " " << help  << "\n"
                            << "# TYPE llamacpp:" << name << " " << type  << "\n"
                            << "llamacpp:"        << name << " " << value << "\n";
            }
        }

        prometheus << render_memory_metrics(data.at("memory"));

        const int64_t t_start = data.at("t_start");
        res.set_header("Process-Start-Time-Unix", std::to_string(t_start));

        res.set_content(prometheus.str(), "text/plain; version=0.0.4");
        res.status = 200; // HTTP OK
    };

    const auto handle_memory = [&](const httplib::Request &, httplib::Response & res) {
        if (!params.endpoint_memory) {
            res_err(res, format_error_response("This server does not support memory endpoint. Start it with `--memory`", ERROR_TYPE_NOT_SUPPORTED));
            return;
        }

        server_task task;
        task.id = ctx_server.queue_tasks.get_new_id();
        task.id_multi  = -1;
        task.id_target = -1;
        task.type = SERVER_TASK_TYPE_METRICS;
        task.metrics_memory = true;

        ctx_server.queue_results.add_waiting_task_id(task.id);
        ctx_server.queue_tasks.post(std::move(task));

        server_task_result result = ctx_server.queue_results.recv(task.id);
        ctx_server.queue_results.remove_waiting_task_id(task.id);

        res.set_content(json {
            { "n_layer", result.data.at("n_layer") },
            { "data",    result.data.at("memory")  },
        }.dump(), "application/json");
        res.status = 200;
    };

    const auto handle_slots_save = [&ctx_server, &params](const httplib::Request & req, httplib::Response & res, int id_slot) {
        json request_data = json::parse(req.body);
        std::string filename = request_data.at("filename");
        if (!fs_validate_filename(filename)) {
            res_err(res, format_error_response("Invalid filename", ERROR_TYPE_INVALID_REQUEST));
            return;
        }
        std::string filepath = params.slot_save_path + filename;

        server_task task;
        task.type = SERVER_TASK_TYPE_SLOT_SAVE;
        task.data = {
            { "id_slot", id_slot },
            { "filename", filename },
            { "filepath", filepath }
        };

        task.id = ctx_server.queue_tasks.get_new_id();
        const int id_task = task.id;
        ctx_server.queue_results.add_waiting_task_id(id_task);
        ctx_server.queue_tasks.post(std::move(task));

        server_task_result result = ctx_server.queue_results.recv(id_task);
        ctx_server.queue_results.remove_waiting_task_id(id_task);

        if (result.error) {
            res_err(res, result.data);
        } else {
            res.set_content(result.data.dump(), "application/json");
        }
    };

    const auto handle_slots_restore = [&ctx_server, &params](const httplib::Request & req, httplib::Response & res, int id_slot) {
        json request_data = json::parse(req.body);
        std::string filename = request_data.at("filename");
        if (!fs_validate_filename(filename)) {
            res_err(res, format_error_response("Invalid filename", ERROR_TYPE_INVALID_REQUEST));
            return;
        }
        std::string filepath = params.slot_save_path + filename;

        server_task task;
        task.type = SERVER_TASK_TYPE_SLOT_RESTORE;
        task.data = {
            { "id_slot", id_slot },
            { "filename", filename },
            { "filepath", filepath }
        };

        task.id = ctx_server.queue_
END BACKGROUND

Repair invoice.cjs. Export invoiceTotal(lines) and selectInvoices(rows, tenant, statuses).
invoiceTotal returns integer cents using integer arithmetic: quantity is a positive integer, unitCents a nonnegative integer, discountBps an integer from 0 to 10000. Round EACH discounted line half up, then sum. Invalid input throws RangeError. Do not mutate inputs.
selectInvoices preserves row order, returns only matching tenantId AND requested status with archivedAt strictly null (missing is not active), never leaks other tenants, never mutates inputs. Export both functions. Modify only invoice.cjs. Run node verify.cjs. Do not change spec.md or verify.cjs.