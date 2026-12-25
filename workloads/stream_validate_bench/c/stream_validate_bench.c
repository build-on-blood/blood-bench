#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>

/* stream_validate_bench: straightforward C11 port of the Python reference.
   Not hand-tuned. */

#define MASK 0xFFFFFFFFFFFFFFFFULL
#define SEED 0x2545F4914F6CDD1DULL
#define FNV_OFFSET 14695981039346656037ULL
#define FNV_PRIME 1099511628211ULL

static uint64_t lcg_next(uint64_t x) {
    return x * 6364136223846793005ULL + 1442695040888963407ULL;
}
static uint64_t fnv_step(uint64_t h, uint8_t b) {
    return (h ^ (uint64_t)b) * FNV_PRIME;
}
static uint64_t sink_step(uint64_t s, uint64_t v) {
    return (s ^ v) * FNV_PRIME;
}

typedef struct { uint64_t x; } Gen;

static uint8_t gen_next(Gen *g) {
    g->x = lcg_next(g->x);
    return (uint8_t)((g->x >> 33) & 0xFF);
}

typedef struct {
    uint8_t *data;
    size_t len;
    size_t cap;
} Buf;

static void buf_reserve(Buf *b, size_t extra) {
    if (b->len + extra <= b->cap) return;
    size_t cap = b->cap ? b->cap : 4096;
    while (cap < b->len + extra) cap *= 2;
    uint8_t *p = realloc(b->data, cap);
    if (!p) { fprintf(stderr, "oom\n"); exit(1); }
    b->data = p;
    b->cap = cap;
}
static void buf_putc(Buf *b, uint8_t c) {
    buf_reserve(b, 1);
    b->data[b->len++] = c;
}
static void buf_puts(Buf *b, const char *s) {
    size_t n = strlen(s);
    buf_reserve(b, n);
    memcpy(b->data + b->len, s, n);
    b->len += n;
}
static void buf_u64(Buf *b, uint64_t v) {
    char tmp[32];
    int n = snprintf(tmp, sizeof tmp, "%llu", (unsigned long long)v);
    buf_reserve(b, (size_t)n);
    memcpy(b->data + b->len, tmp, (size_t)n);
    b->len += (size_t)n;
}
static void letters(Buf *b, Gen *g, int n) {
    for (int i = 0; i < n; i++) buf_putc(b, (uint8_t)('a' + (gen_next(g) % 26)));
}

static void make_line(Buf *b, Gen *g) {
    uint8_t kind = gen_next(g) % 8;
    uint64_t id = gen_next(g) % 1000;
    int wlen = 3 + (gen_next(g) % 6);
    char word[16];
    for (int i = 0; i < wlen; i++) word[i] = (char)('a' + (gen_next(g) % 26));
    word[wlen] = 0;
    if (kind <= 2) {
        uint8_t a = gen_next(g);
        uint8_t c = gen_next(g);
        buf_puts(b, "{\"id\":");
        buf_u64(b, id);
        buf_puts(b, ",\"tag\":\"");
        buf_puts(b, word);
        buf_puts(b, "\",\"vals\":[");
        buf_u64(b, a);
        buf_putc(b, ',');
        buf_u64(b, c);
        buf_puts(b, "],\"ok\":true}");
    } else if (kind == 3) {
        uint8_t bad = gen_next(g) % 5;
        if (bad == 0) {
            buf_puts(b, "{\"id\":");
            buf_u64(b, id);
            buf_puts(b, ",\"tag\":\"");
            buf_puts(b, word);
            buf_putc(b, '}');
        } else if (bad == 1) {
            buf_puts(b, "{\"id\":");
            buf_u64(b, id);
            buf_puts(b, ",\"tag\":\"");
            buf_puts(b, word);
            buf_puts(b, "\\q\"}");
        } else if (bad == 2) {
            uint8_t a = gen_next(g);
            uint8_t c = gen_next(g);
            buf_puts(b, "{\"id\":");
            buf_u64(b, id);
            buf_puts(b, ",\"vals\":[");
            buf_u64(b, a);
            buf_putc(b, ',');
            buf_u64(b, c);
            buf_putc(b, '}');
        } else if (bad == 3) {
            buf_puts(b, "{\"id\":");
            buf_u64(b, id);
            buf_puts(b, ",}");
        } else {
            buf_puts(b, "{\"id\":");
            buf_u64(b, id);
            buf_puts(b, ",\"ok\":tru}");
        }
    } else if (kind <= 5) {
        if (gen_next(g) % 2 == 0) {
            buf_puts(b, word);
            buf_putc(b, ',');
            buf_u64(b, id);
            buf_putc(b, ',');
            letters(b, g, 4);
            buf_puts(b, ",ok");
        } else {
            buf_putc(b, '"');
            buf_puts(b, word);
            buf_putc(b, ',');
            buf_u64(b, id);
            buf_puts(b, "\",");
            letters(b, g, 3);
            buf_putc(b, ',');
            buf_u64(b, gen_next(g));
            buf_puts(b, ",ok");
        }
    } else if (kind == 6) {
        uint8_t bad = gen_next(g) % 4;
        if (bad == 0) {
            buf_puts(b, word); buf_putc(b, ','); buf_u64(b, id); buf_puts(b, ",ok");
        } else if (bad == 1) {
            buf_puts(b, word); buf_putc(b, ','); buf_u64(b, id); buf_puts(b, ",a,b,extra");
        } else if (bad == 2) {
            buf_putc(b, '"'); buf_puts(b, word); buf_putc(b, ','); buf_u64(b, id); buf_puts(b, ",a,b");
        } else {
            buf_puts(b, word); buf_puts(b, "\"x,"); buf_u64(b, id); buf_puts(b, ",a,b");
        }
    } else {
        buf_puts(b, "{\"id\":");
        buf_u64(b, id);
        buf_puts(b, ",\"tag\":\"");
        buf_puts(b, word);
        buf_puts(b, "\\\"");
        letters(b, g, 2);
        buf_puts(b, "\",\"ok\":false}");
    }
    buf_putc(b, '\n');
}

static int skip_ws(const uint8_t *d, size_t n, int i) {
    while (i < (int)n && (d[i] == 32 || d[i] == 9 || d[i] == 10 || d[i] == 13)) i++;
    return i;
}
static int is_hex(uint8_t b) {
    return (b >= '0' && b <= '9') || (b >= 'a' && b <= 'f') || (b >= 'A' && b <= 'F');
}
static int parse_string(const uint8_t *d, size_t n, int i) {
    if (i >= (int)n || d[i] != '"') return -1;
    i++;
    while (i < (int)n) {
        uint8_t b = d[i];
        if (b == '"') return i + 1;
        if (b < 32) return -1;
        if (b == '\\') {
            if (i + 1 >= (int)n) return -1;
            uint8_t e = d[i + 1];
            if (e == '"' || e == '\\' || e == '/' || e == 'b' || e == 'f' || e == 'n' || e == 'r' || e == 't') { i += 2; continue; }
            if (e == 'u') {
                if (i + 5 >= (int)n) return -1;
                for (int k = 2; k <= 5; k++) if (!is_hex(d[i + k])) return -1;
                i += 6;
                continue;
            }
            return -1;
        }
        i++;
    }
    return -1;
}
static int parse_number(const uint8_t *d, size_t n, int i) {
    if (i < (int)n && d[i] == '-') i++;
    if (i >= (int)n || d[i] < '0' || d[i] > '9') return -1;
    if (d[i] == '0') {
        i++;
        if (i < (int)n && d[i] >= '0' && d[i] <= '9') return -1;
    } else {
        while (i < (int)n && d[i] >= '0' && d[i] <= '9') i++;
    }
    if (i < (int)n && d[i] == '.') {
        i++;
        if (i >= (int)n || d[i] < '0' || d[i] > '9') return -1;
        while (i < (int)n && d[i] >= '0' && d[i] <= '9') i++;
    }
    if (i < (int)n && (d[i] == 'e' || d[i] == 'E')) {
        i++;
        if (i < (int)n && (d[i] == '+' || d[i] == '-')) i++;
        if (i >= (int)n || d[i] < '0' || d[i] > '9') return -1;
        while (i < (int)n && d[i] >= '0' && d[i] <= '9') i++;
    }
    return i;
}
static int parse_value(const uint8_t *d, size_t n, int i, int depth);

static int parse_value(const uint8_t *d, size_t n, int i, int depth) {
    i = skip_ws(d, n, i);
    if (i >= (int)n) return -1;
    uint8_t b = d[i];
    if (b == '{') {
        if (depth + 1 > 64) return -1;
        i = skip_ws(d, n, i + 1);
        if (i < (int)n && d[i] == '}') return i + 1;
        for (;;) {
            i = skip_ws(d, n, i);
            i = parse_string(d, n, i);
            if (i < 0) return -1;
            i = skip_ws(d, n, i);
            if (i >= (int)n || d[i] != ':') return -1;
            i = parse_value(d, n, i + 1, depth + 1);
            if (i < 0) return -1;
            i = skip_ws(d, n, i);
            if (i < (int)n && d[i] == ',') { i++; continue; }
            if (i < (int)n && d[i] == '}') return i + 1;
            return -1;
        }
    }
    if (b == '[') {
        if (depth + 1 > 64) return -1;
        i = skip_ws(d, n, i + 1);
        if (i < (int)n && d[i] == ']') return i + 1;
        for (;;) {
            i = parse_value(d, n, i, depth + 1);
            if (i < 0) return -1;
            i = skip_ws(d, n, i);
            if (i < (int)n && d[i] == ',') { i++; continue; }
            if (i < (int)n && d[i] == ']') return i + 1;
            return -1;
        }
    }
    if (b == '"') return parse_string(d, n, i);
    if (i + 4 <= (int)n && memcmp(d + i, "true", 4) == 0) return i + 4;
    if (i + 5 <= (int)n && memcmp(d + i, "false", 5) == 0) return i + 5;
    if (i + 4 <= (int)n && memcmp(d + i, "null", 4) == 0) return i + 4;
    if (b == '-' || (b >= '0' && b <= '9')) return parse_number(d, n, i);
    return -1;
}

static int valid_json(const uint8_t *d, size_t n) {
    int end = parse_value(d, n, 0, 0);
    if (end < 0) return 0;
    end = skip_ws(d, n, end);
    return end == (int)n;
}

static int valid_csv(const uint8_t *line, size_t n) {
    int cols = 1;
    size_t i = 0;
    int in_quotes = 0, after_quote = 0, field_start = 1;
    while (i < n) {
        uint8_t b = line[i];
        if (in_quotes) {
            if (b == '"') {
                if (i + 1 < n && line[i + 1] == '"') { i += 2; continue; }
                in_quotes = 0;
                after_quote = 1;
            } else if (b < 32 && b != 9) return 0;
            i++;
            continue;
        }
        if (after_quote) {
            if (b == ',') {
                cols++;
                after_quote = 0;
                field_start = 1;
                i++;
                continue;
            }
            return 0;
        }
        if (b == '"') {
            if (!field_start) return 0;
            in_quotes = 1;
            field_start = 0;
            i++;
            continue;
        }
        if (b == ',') {
            cols++;
            field_start = 1;
            i++;
            continue;
        }
        if (b < 32 && b != 9) return 0;
        field_start = 0;
        i++;
    }
    if (in_quotes) return 0;
    return cols == 4;
}

static int classify(const uint8_t *line, size_t n) {
    size_t i = 0;
    while (i < n && (line[i] == 32 || line[i] == 9)) i++;
    if (i < n && (line[i] == '{' || line[i] == '[')) return valid_json(line, n) ? 1 : 2;
    return valid_csv(line, n) ? 3 : 4;
}

static uint64_t fnv1a(const uint8_t *d, size_t n) {
    uint64_t h = FNV_OFFSET;
    for (size_t i = 0; i < n; i++) h = fnv_step(h, d[i]);
    return h;
}

int main(int argc, char **argv) {
    uint64_t target = 4194304;
    uint64_t rounds = 4;
    if (argc > 1) target = strtoull(argv[1], NULL, 10);
    if (argc > 2) rounds = strtoull(argv[2], NULL, 10);
    if (rounds == 0) rounds = 1;
    Buf buf = {0};
    Gen g = {SEED};
    if (target > 0) {
        while (buf.len < target) make_line(&buf, &g);
    }
    uint64_t digest = fnv1a(buf.data, buf.len);
    uint64_t sink = 0;
    uint64_t records = 0, vj = 0, bj = 0, vc = 0, bc = 0;
    for (uint64_t r = 0; r < rounds; r++) {
        records = vj = bj = vc = bc = 0;
        size_t start = 0;
        size_t i = 0;
        while (i <= buf.len) {
            if (i == buf.len || buf.data[i] == '\n') {
                if (i > start) {
                    size_t end = i;
                    if (end > start && buf.data[end - 1] == '\r') end--;
                    if (end > start) {
                        int code = classify(buf.data + start, end - start);
                        records++;
                        if (code == 1) vj++;
                        else if (code == 2) bj++;
                        else if (code == 3) vc++;
                        else bc++;
                        sink = sink_step(sink, (uint64_t)code);
                        sink = sink_step(sink, (uint64_t)(end - start));
                    }
                }
                start = i + 1;
            }
            i++;
        }
        sink = sink_step(sink, digest);
    }
    printf("stream_validate records=%llu valid_json=%llu bad_json=%llu valid_csv=%llu bad_csv=%llu bytes=%llu digest=%llu sink=%llu\n",
           (unsigned long long)records, (unsigned long long)vj, (unsigned long long)bj,
           (unsigned long long)vc, (unsigned long long)bc, (unsigned long long)buf.len,
           (unsigned long long)digest, (unsigned long long)sink);
    free(buf.data);
    return 0;
}
